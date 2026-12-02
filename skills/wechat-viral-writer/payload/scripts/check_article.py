# -*- coding: utf-8 -*-
"""
check_article.py — 100 分发布闸门 + 七项一票否决

用法：
    python scripts/check_article.py <article.md> [--strict] [--length 2000] [--title "标题"] [--json]

退出码：0 通过（或默认模式仅出报告）/ 1 未达标或被否决 / 2 输入错误
依赖：纯标准库 + scripts/common.py
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import common
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import common

# v1 的 hook/ 三个文件从未被 import（死代码）；v2 由本闸门实际调用。
if str(common.ROOT) not in sys.path:
    sys.path.insert(0, str(common.ROOT))
try:
    import hook
except ImportError:
    hook = None  # 单独复制 scripts/ 目录时降级，不阻断质检


PLACEHOLDER_PENALTY = 2


def detail_density(text: str, n_chars: int) -> float:
    """每千字可核验细节数：数字、引语、书名/栏目名、时间锚点。"""
    hits = 0
    hits += len(re.findall(r"\d+(?:\.\d+)?", text))
    hits += len(re.findall(r"「[^」]{2,40}」|“[^”]{2,40}”", text))
    hits += len(re.findall(r"《[^》]+》|【[^】]+】", text))
    hits += len(re.findall(r"20\d{2}年|\d{1,2}月|\d{1,2}日|周一|上周|去年|昨天|今天早上", text))
    return hits / max(n_chars, 1) * 1000


def cliche_sentence_ratio(text: str, ai_terms: dict) -> float:
    sentences = common.split_sentences(text)
    if not sentences:
        return 0.0
    cliche = set(ai_terms.get("cliche", []) + ai_terms.get("ai", []))
    dirty = sum(1 for s in sentences if any(t in s for t in cliche))
    return dirty / len(sentences)


def repeated_8grams(text: str) -> int:
    """返回重复 >=3 次的 8 字片段种类数。

    两次的呼应（摘要↔小标题、前后引用同一句话）是正常写作，不判模板拼接；
    只有成片复制 / 模板套用才会让同一片段出现 3 次以上。
    v1 那种四段模板拼正文，靠本项 + 完全重复句一起识别。
    """
    from collections import Counter
    clean = re.sub(r"\s+", "", text)
    grams = [clean[i:i + 8] for i in range(max(0, len(clean) - 7))]
    return sum(1 for n in Counter(grams).values() if n >= 3)


def score(text: str, cfg: dict, th: dict, ai_terms: dict, banned: dict) -> dict:
    n_chars = common.char_count(text)
    paragraphs = common.split_paragraphs(text)
    sentences = common.split_sentences(text)
    sent_lens = [len(s) for s in sentences] or [0]
    notes: list[dict] = []
    total = 0

    # ---- A 结构 20 ----
    a = 0
    head = re.sub(r"\s+", "", text)[:150]
    has_hook = bool(re.search(r"\d|「|《|【|[？?]|具体|上周|那天|第一次", head))
    a += 6 if has_hook else 2
    if not has_hook:
        notes.append({"mod": "A 结构", "loss": 4, "why": "前 150 字没有具体物（数字 / 引语 / 时间 / 问句）",
                      "fix": "开头换成一个具体场景或可核验的数字，别用「你有没有发现」"})
    pcount = len(paragraphs)
    a += 4 if pcount >= 5 else (2 if pcount >= 3 else 0)
    if pcount < 5:
        notes.append({"mod": "A 结构", "loss": 4 - (2 if pcount >= 3 else 0),
                      "why": f"段落仅 {pcount} 段", "fix": "拆到至少 5 段，每段一个意思"})
    has_subhead = any(re.match(r"^#{1,4}\s", ln.strip()) for ln in text.splitlines())
    a += 4 if has_subhead else 1
    if not has_subhead:
        notes.append({"mod": "A 结构", "loss": 3, "why": "没有小标题", "fix": "加 2–4 个小标题，方便手机端跳读"})
    tail = re.sub(r"\s+", "", text)[-220:]
    has_end = bool(re.search(r"如果|可以|试一试|写到这|最后|小结|下一步|关注|检查表", tail))
    a += 4 if has_end else 1
    if not has_end:
        notes.append({"mod": "A 结构", "loss": 3, "why": "结尾没有收束或行动指引",
                      "fix": "补一段可执行的下一步，别停在情绪口号"})
    pcv = common.cv([float(len(p)) for p in paragraphs])
    a += 2 if pcv <= 0.9 else (1 if pcv <= 1.3 else 0)
    total += a

    # ---- B 内容 30 ----
    b = 0
    length = int(cfg.get("length", 2000))
    tol = float(th.get("length_tolerance", 0.15))
    ratio = n_chars / max(length, 1)
    if 1 - tol <= ratio <= 1 + tol:
        b += 8
    elif 1 - 2 * tol <= ratio <= 1 + 2 * tol:
        b += 4
        notes.append({"mod": "B 内容", "loss": 4, "why": f"去空白字符 {n_chars}，目标 {length}（偏差 {abs(1-ratio):.0%}）",
                      "fix": "补内容或删水词，收进 ±15% 区间"})
    else:
        notes.append({"mod": "B 内容", "loss": 8, "why": f"去空白字符 {n_chars}，目标 {length}（偏差 {abs(1-ratio):.0%}）",
                      "fix": "字数严重偏离，重写或调整 length 参数"})
    density = detail_density(text, n_chars)
    dmin = float(th.get("detail_density_min", 3.0))
    if density >= dmin:
        b += 8
    elif density >= dmin / 2:
        b += 4
        notes.append({"mod": "B 内容", "loss": 4, "why": f"细节密度 {density:.1f}/千字，低于 {dmin}",
                      "fix": "补具体时间、数量、引语；抽象判断换成可核验的描述"})
    else:
        notes.append({"mod": "B 内容", "loss": 8, "why": f"细节密度仅 {density:.1f}/千字",
                      "fix": "全文几乎全是抽象句，需要真实素材支撑"})
    hollow_n = len(banned["hollow"])
    b += 6 if hollow_n == 0 else (3 if hollow_n == 1 else 0)
    if hollow_n:
        notes.append({"mod": "B 内容", "loss": 6 if hollow_n > 1 else 3,
                      "why": f"悬空引用 {hollow_n} 处（「研究表明」类但没给来源）",
                      "fix": "补上报告名 / 年份 / 链接，或删掉这句"})
    ph = banned["placeholder"]
    b += max(0, 4 - PLACEHOLDER_PENALTY * len(ph))
    if ph:
        notes.append({"mod": "B 内容", "loss": min(4, PLACEHOLDER_PENALTY * len(ph)),
                      "why": f"残留占位符 {len(ph)} 处", "fix": "交付前清掉「待补充 / 自动生成 / TODO」"})
    cr = cliche_sentence_ratio(text, ai_terms)
    b += 4 if cr <= 0.30 else (2 if cr <= 0.50 else 0)
    if cr > 0.30:
        notes.append({"mod": "B 内容", "loss": 4 if cr > 0.50 else 2,
                      "why": f"套话句占比 {cr:.0%}", "fix": "把套话句换成具体观察"})
    total += b

    # ---- C 表达 25 ----
    c = 0
    all_terms = [t for group in ai_terms.values() for t in group]
    hits = common.count_hits(text, all_terms)
    hit_total = sum(hits.values())
    per_1k = hit_total / max(n_chars, 1) * 1000
    amax = float(th.get("ai_term_per_1k_max", 4.0))
    if per_1k <= amax:
        c += 8
    elif per_1k <= amax * 2:
        c += 4
        notes.append({"mod": "C 表达", "loss": 4, "why": f"AI 味词 {per_1k:.1f}/千字（阈值 {amax}）",
                      "fix": "跑 deai_scan.py 按三轮法砍套话"})
    else:
        notes.append({"mod": "C 表达", "loss": 8, "why": f"AI 味词 {per_1k:.1f}/千字，明显超标",
                      "fix": "重做去 AI 味三轮法，别只删词"})
    scv = common.cv([float(x) for x in sent_lens])
    cmin = float(th.get("deai", {}).get("cv_min", 0.38))
    if scv >= cmin:
        c += 5
    elif scv >= cmin * 0.65:
        c += 3
        notes.append({"mod": "C 表达", "loss": 2, "why": f"句长变异系数 {scv:.2f}，句子太齐",
                      "fix": "长短句穿插，插 2–3 个 8 字以内的短句"})
    else:
        notes.append({"mod": "C 表达", "loss": 5, "why": f"句长变异系数 {scv:.2f}，节奏平板",
                      "fix": "重写节奏：短句断、长句铺，别全是 20 字句"})
    oral = len(re.findall(r"你|我|咱们|咱", text)) / max(n_chars, 1) * 1000
    short_ratio = sum(1 for x in sent_lens if 0 < x <= 15) / max(len(sent_lens), 1)
    if oral >= 3 and short_ratio >= 0.20:
        c += 6
    elif oral >= 1.5 or short_ratio >= 0.12:
        c += 3
        notes.append({"mod": "C 表达", "loss": 3, "why": f"口语度 {oral:.1f}/千字、短句占比 {short_ratio:.0%}",
                      "fix": "多用「你 / 我」，加短句，别写成说明文"})
    else:
        notes.append({"mod": "C 表达", "loss": 6, "why": f"口语度 {oral:.1f}/千字、短句占比 {short_ratio:.0%}",
                      "fix": "改成对一个人说话的语气"})
    seq = sum(hits.get(t, 0) for t in ai_terms.get("sequence", []))
    smax = int(th.get("sequence_word_max", 4))
    c += 3 if seq <= smax else (1 if seq <= smax * 2 else 0)
    if seq > smax:
        notes.append({"mod": "C 表达", "loss": 3 if seq > smax * 2 else 2,
                      "why": f"序列词 {seq} 处（首先/其次/综上所述）",
                      "fix": "用内容本身的顺序替代序号词"})
    dup8 = repeated_8grams(text)
    dup_sent = len(sentences) - len(set(sentences))
    c += 3 if (dup8 == 0 and dup_sent == 0) else 0
    if dup8 or dup_sent:
        notes.append({"mod": "C 表达", "loss": 3,
                      "why": f"模板拼接痕迹：重复 >=3 次的 8 字片段 {dup8} 类、完全重复句 {dup_sent} 句",
                      "fix": "删掉成片复制的段落；也顺带排查抄袭风险"})
    total += c

    # ---- D 合规 15 ----
    d = 0
    red_n = banned["redline_count"]
    if red_n == 0:
        d += 10
    else:
        notes.append({"mod": "D 合规", "loss": 10,
                      "why": f"命中 {red_n} 项红线（一票否决）", "fix": "按下方红线清单逐条改，改完复检一次"})
    soft_n = banned["soft_count"]
    d += max(0, 3 - soft_n)
    if soft_n:
        notes.append({"mod": "D 合规", "loss": min(3, soft_n),
                      "why": f"焦虑 / 诱导类话术 {soft_n} 处", "fix": "换成具体代价描述，别用情绪施压"})
    cta_issues = hook.check_cta(text) if hook else []
    cta_ok = not cta_issues
    d += 2 if cta_ok else 0
    if not cta_ok:
        notes.append({"mod": "D 合规", "loss": 2,
                      "why": "CTA 不合规：" + "；".join(cta_issues[:3]),
                      "fix": "改成「可以试试 / 附检查表」这类不承诺结果、不诱导分享的表述"})
    total += d

    # ---- E 平台 10 ----
    e = 0
    title = common.extract_title(text) or ""
    tmax = int(th.get("title", {}).get("max_len", 30))
    if title:
        e += 3 if len(title) <= tmax else 1
        if len(title) > tmax:
            notes.append({"mod": "E 平台", "loss": 2, "why": f"标题 {len(title)} 字，超过 {tmax}",
                          "fix": "公众号列表页会截断，压到 30 字内"})
        title_issues = hook.check_title(title, tmax) if hook else []
        if title_issues:
            e = max(0, e - 2)
            notes.append({"mod": "E 平台", "loss": 2,
                          "why": "标题问题：" + "；".join(title_issues[:3]),
                          "fix": "去掉标题党前缀 / 极限词 / 无来源比例，压到 30 字内"})
    else:
        e += 1
        notes.append({"mod": "E 平台", "loss": 2, "why": "没检出标题行",
                      "fix": "正文首行用 `# 标题` 或补 title: 行"})
    first = "\n".join(text.splitlines()[:6])
    e += 2 if ("摘要" in first or "导语" in first or len(first) > 60) else 0
    avg_p = statistics_mean([len(p) for p in paragraphs]) if paragraphs else 0
    e += 3 if avg_p <= 160 else 1
    if avg_p > 160:
        notes.append({"mod": "E 平台", "loss": 2, "why": f"平均段长 {avg_p:.0f} 字，手机端偏长",
                      "fix": "长段拆成 2–3 段"})
    bad_link = bool(re.search(r"二维码|扫码|http[s]?://|加微|私信领取", text))
    e += 2 if not bad_link else 0
    if bad_link:
        notes.append({"mod": "E 平台", "loss": 2, "why": "正文含外链 / 二维码 / 诱导私域文本",
                      "fix": "按平台规则移到合规位置或删除"})
    total += e

    return {
        "chars": n_chars, "paragraphs": pcount, "sentences": len(sentences),
        "detail_density": round(density, 2), "sentence_cv": round(scv, 3),
        "ai_term_per_1k": round(per_1k, 2), "redline_count": red_n,
        "scores": {"A 结构": [a, 20], "B 内容": [b, 30], "C 表达": [c, 25],
                   "D 合规": [d, 15], "E 平台": [e, 10]},
        "total": total, "notes": notes, "banned": banned,
        "emotion": hook.emotion_density(text) if hook else None,
    }


def statistics_mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def render(result: dict, th: dict) -> str:
    lines: list[str] = []
    r = result
    pass_line = int(th.get("pass_score", 85))
    red = r["redline_count"]
    if red > 0:
        conclusion = "需重写"
    elif r["total"] >= pass_line:
        conclusion = "可发布"
    elif r["total"] >= 60:
        conclusion = "待修"
    else:
        conclusion = "需重写"
    lines.append("=" * 56)
    lines.append(f"发布闸门报告  总分 {r['total']}/100  结论：{conclusion}")
    lines.append(f"去空白字符 {r['chars']} ｜ 段落 {r['paragraphs']} ｜ 句子 {r['sentences']}")
    lines.append(f"细节密度 {r['detail_density']}/千字 ｜ 句长CV {r['sentence_cv']} ｜ AI味 {r['ai_term_per_1k']}/千字")
    if r.get("emotion"):
        lines.append(f"焦虑话术 {r['emotion']['per_1k']}/千字：{r['emotion']['verdict']}")
    lines.append("=" * 56)
    for mod, (got, full) in r["scores"].items():
        bar = "█" * int(got / full * 10) + "·" * (10 - int(got / full * 10))
        lines.append(f"  {mod:<8} {got:>2}/{full:<2}  {bar}")
    lines.append("")
    if r["notes"]:
        lines.append("扣分点与改法：")
        for i, n in enumerate(r["notes"], 1):
            lines.append(f"  {i:>2}. [{n['mod']}] -{n['loss']}  {n['why']}")
            lines.append(f"      改法：{n['fix']}")
    else:
        lines.append("扣分点：无")
    lines.append("")
    lines.append(f"红线命中 {red} 项（阈值 0）：")
    if red:
        for h in r["banned"]["redline"][:20]:
            lines.append(f"  L{h['line']} [{h['category']}] 「{h['term']}」 …{h['snippet']}…")
    else:
        lines.append("  无")
    soft = r["banned"]["soft"]
    if soft:
        lines.append(f"扣分话术 {len(soft)} 处：")
        for h in soft[:10]:
            lines.append(f"  L{h['line']} [{h['category']}] 「{h['term']}」")
    hollow = r["banned"]["hollow"]
    if hollow:
        lines.append(f"悬空引用 {len(hollow)} 处：")
        for h in hollow[:8]:
            lines.append(f"  L{h['line']} 「{h['term']}」 …{h['snippet']}…")
    if r["banned"]["absolute_soft"]:
        lines.append(f"软性绝对化提示（不判红线）：{', '.join(h['term'] for h in r['banned']['absolute_soft'])}")
    lines.append("")
    lines.append(f"三档：可发布 ≥{pass_line} 且红线 0 ｜ 待修 60–{pass_line-1} ｜ 需重写 <60 或命中红线")
    lines.append("复检仅一次；不要靠改措辞刷分，按扣分点补内容。")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(description="公众号文章 100 分发布闸门")
    ap.add_argument("file", help="待检 markdown / 文本文件")
    ap.add_argument("--strict", action="store_true", help="CI 模式：未达通过线返回退出码 1")
    ap.add_argument("--length", type=int, default=None, help="覆盖目标字数")
    ap.add_argument("--title", default=None, help="覆盖标题（默认从正文首行取）")
    ap.add_argument("--json", action="store_true", help="输出 JSON 而非文本报告")
    args = ap.parse_args(argv)

    try:
        text = common.read_text(args.file)
    except (FileNotFoundError, UnicodeDecodeError) as exc:
        print(f"[输入错误] {exc}", file=sys.stderr)
        return 2
    try:
        cfg = common.load_mini_yaml(common.ROOT / "config.yaml")
        problems = common.validate_config(cfg)
        if problems:
            print("[配置错误] " + "; ".join(problems), file=sys.stderr)
            return 2
        if args.length:
            cfg["length"] = args.length
        th = common.load_json("thresholds.json")
        ai_terms = common.load_ai_terms()
        banned = common.scan_banned(text)
    except (OSError, ValueError, KeyError) as exc:
        print(f"[配置错误] {exc}", file=sys.stderr)
        return 2

    result = score(text, cfg, th, ai_terms, banned)
    if args.title:
        result["title_override"] = args.title
    if args.json:
        payload = {k: v for k, v in result.items() if k != "banned"}
        payload["redline"] = result["banned"]["redline"]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render(result, th))

    passed = result["redline_count"] == 0 and result["total"] >= int(th["pass_score"])
    if args.strict and not passed:
        return 1
    if result["redline_count"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
