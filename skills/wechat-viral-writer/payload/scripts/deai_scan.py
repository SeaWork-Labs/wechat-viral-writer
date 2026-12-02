# -*- coding: utf-8 -*-
"""
deai_scan.py — 去 AI 味四维扫描（只读）

四维：套话词密度 / 句长节奏 / 序列词 / 空泛修饰。
对应 references/06-deai-three-pass.md 的三轮法（砍 / 换 / 调）。

用法：python scripts/deai_scan.py <article.md> [--json]
退出码：0 四维全过 / 1 有维度未过 / 2 输入错误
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


def analyze(text: str, th: dict, terms: dict) -> dict:
    n = common.char_count(text)
    per1k = lambda hits: hits / max(n, 1) * 1000  # noqa: E731
    d = th.get("deai", {})

    cliche_hits = common.count_hits(text, terms.get("cliche", []))
    cliche = sum(cliche_hits.values())
    cliche_v = per1k(cliche)
    cliche_max = float(d.get("cliche_per_1k_max", 3.0))

    sent_lens = [len(s) for s in common.split_sentences(text)]
    scv = common.cv([float(x) for x in sent_lens])
    cv_min = float(d.get("cv_min", 0.38))

    seq_hits = common.count_hits(text, terms.get("sequence", []))
    seq = sum(seq_hits.values())
    seq_max = int(d.get("sequence_max", 3))

    vague_hits = common.count_hits(text, terms.get("vague", []))
    vague = sum(vague_hits.values())
    vague_v = per1k(vague)
    vague_max = float(d.get("vague_adj_per_1k_max", 5.0))

    dims = [
        {"name": "套话词密度", "value": round(cliche_v, 2), "threshold": f"≤{cliche_max}/千字",
         "passed": cliche_v <= cliche_max, "hits": cliche_hits,
         "fix": "第一轮「砍」：删掉「随着…的发展」「众所周知」「综上所述」这类开场与收尾套话"},
        {"name": "句长节奏(CV)", "value": round(scv, 3), "threshold": f"≥{cv_min}",
         "passed": scv >= cv_min, "hits": {"sentences": len(sent_lens)},
         "fix": "第三轮「调」：插 2–3 个 8 字以内短句，别让句子长度整齐划一"},
        {"name": "序列词", "value": seq, "threshold": f"≤{seq_max}",
         "passed": seq <= seq_max, "hits": seq_hits,
         "fix": "第二轮「换」：用内容顺序替代「首先 / 其次 / 综上所述」"},
        {"name": "空泛修饰", "value": round(vague_v, 2), "threshold": f"≤{vague_max}/千字",
         "passed": vague_v <= vague_max, "hits": vague_hits,
         "fix": "把「非常 / 显著 / 全方位」换成具体数值或可核验的描述"},
    ]
    bad = [x for x in dims if not x["passed"]]
    return {"chars": n, "dims": dims, "passed": not bad,
            "failed": [x["name"] for x in bad],
            "verdict": "四维通过" if not bad else "未通过，按三轮法重做（最多两轮）"}


def render(result: dict) -> str:
    lines = ["=" * 56, f"去 AI 味四维扫描  {result['verdict']}", "=" * 56]
    lines.append(f"去空白字符 {result['chars']}")
    lines.append("")
    for d in result["dims"]:
        flag = "PASS" if d["passed"] else "FAIL"
        lines.append(f"  [{flag}] {d['name']:<14} {d['value']:>8}  阈值 {d['threshold']}")
        if not d["passed"]:
            top = sorted(d["hits"].items(), key=lambda kv: -kv[1])[:5] if isinstance(d["hits"], dict) else []
            if top:
                lines.append(f"         命中：{'、'.join(f'{k}×{v}' for k, v in top)}")
            lines.append(f"         改法：{d['fix']}")
    lines.append("")
    lines.append("三轮法：① 砍套话 → ② 换句式与序列词 → ③ 调节奏与短句。")
    lines.append("注意：统计特征检测不能替代人工语感审校；两轮仍不过就标「需人工润色」，不要假称合格。")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(description="去 AI 味四维扫描")
    ap.add_argument("file")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        text = common.read_text(args.file)
        th = common.load_json("thresholds.json")
        terms = common.load_ai_terms()
    except (FileNotFoundError, UnicodeDecodeError, OSError, ValueError) as exc:
        print(f"[输入错误] {exc}", file=sys.stderr)
        return 2
    result = analyze(text, th, terms)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
