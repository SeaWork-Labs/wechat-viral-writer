# -*- coding: utf-8 -*-
"""
title_dedupe.py — 标题矩阵去重与句式碰撞检测

修 v1 的 bug：v1 从 8 个模板里 random.choice 抽 20 次，必然重复，
还给每个标题硬套「【必看】（90%的人不知道）」。

用法：
    python scripts/title_dedupe.py <title_matrix.md> [--json]

输入格式：一行一个标题，允许「- 」「1. 」前缀；表头 / 说明行会被跳过。
退出码：0 通过 / 1 未通过 / 2 输入错误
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

SKIP_PREFIX = ("|", ">", "#", "---", "===", "标题", "类别", "说明", "句式", "备注")
CLASS_HINTS = [
    ("C1", r"\d+\s*个|\d+\s*条|\d+\s*步|\d+\s*种|\d+\s*款", "数字清单"),
    ("C6", r"[？?]$|到底|该从|吗[？?]?$", "提问"),
    ("C5", r"和|与|vs|VS|对比|差在哪|同样是", "对比"),
    ("C3", r"坑|成本|代价|忽略|踩|错", "代价警示"),
    ("C4", r"给|如果你|人群|职场|新手|入门", "身份代入"),
    ("C2", r"原来|以为|反了|并不是|可能反|其实", "反常识"),
    ("C7", r"周一|那天|一次|早上|之后|现场|那天", "场景切片"),
    ("C8", r"流程|清单|步骤|检查表|照着做|拆成", "方法承诺"),
]


def parse_titles(text: str) -> list[str]:
    out = []
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith(SKIP_PREFIX):
            continue
        s = re.sub(r"^[-*+]\s+", "", s)
        s = re.sub(r"^\d+[.、)]\s*", "", s)
        s = re.sub(r"^\[C\d\]\s*", "", s)   # 兼容 templates/title_matrix.md 的类别标签
        s = s.split("｜")[0].strip()          # 去掉「｜ 选用理由」，只比标题本体
        s = s.strip().strip("*").strip()
        if len(s) < 6 or len(s) > 80:
            continue
        out.append(s)
    return out


def classify(title: str) -> str:
    for cid, pattern, _ in CLASS_HINTS:
        if re.search(pattern, title):
            return cid
    return "C0"


def check(titles: list[str], th: dict, patterns: dict) -> dict:
    tcfg = th.get("title", {})
    min_count = int(tcfg.get("min_count", 12))
    min_classes = int(tcfg.get("min_classes", 6))
    sim_max = float(tcfg.get("similarity_max", 0.80))
    max_len = int(tcfg.get("max_len", 30))
    per_class_max = 2

    banned_prefix = patterns.get("banned_prefix", [])
    prefix_hits = [
        {"title": t, "prefix": p} for t in titles for p in banned_prefix if t.startswith(p)
    ]
    too_long = [{"title": t, "len": len(t)} for t in titles if len(t) > max_len]

    collisions = []
    for i in range(len(titles)):
        for j in range(i + 1, len(titles)):
            r = common.similarity(titles[i], titles[j])
            if r >= sim_max:
                collisions.append({"a": titles[i], "b": titles[j], "ratio": round(r, 3)})

    classes: dict[str, int] = {}
    for t in titles:
        cid = classify(t)
        classes[cid] = classes.get(cid, 0) + 1
    over_class = [{"class": k, "count": v} for k, v in classes.items()
                  if k != "C0" and v > per_class_max]
    real_classes = len([k for k in classes if k.startswith("C") and k != "C0"])

    problems = []
    if len(titles) < min_count:
        problems.append(f"标题仅 {len(titles)} 条，要求 ≥{min_count}")
    if real_classes < min_classes:
        problems.append(f"句式类别仅 {real_classes} 类，要求 ≥{min_classes}")
    if prefix_hits:
        problems.append(f"禁用前缀 {len(prefix_hits)} 处（v1 的「【必看】」）")
    if too_long:
        problems.append(f"超长标题 {len(too_long)} 条（>{max_len} 字）")
    if collisions:
        problems.append(f"相似撞车 {len(collisions)} 对（≥{sim_max}）")
    if over_class:
        problems.append(f"单类超量 {len(over_class)} 类（每类 ≤{per_class_max}）")

    return {
        "count": len(titles), "classes": classes, "real_classes": real_classes,
        "prefix_hits": prefix_hits, "too_long": too_long, "collisions": collisions,
        "over_class": over_class, "problems": problems, "passed": not problems,
    }


def render(result: dict) -> str:
    lines = ["=" * 56, "标题矩阵去重报告", "=" * 56]
    lines.append(f"标题 {result['count']} 条 ｜ 句式 {result['real_classes']} 类 ｜ 结论：{'通过' if result['passed'] else '未通过'}")
    lines.append(f"分类分布：{result['classes']}")
    lines.append("")
    if result["problems"]:
        lines.append("问题：")
        for i, p in enumerate(result["problems"], 1):
            lines.append(f"  {i}. {p}")
    else:
        lines.append("问题：无")
    if result["prefix_hits"]:
        lines.append("")
        lines.append("禁用前缀：")
        for h in result["prefix_hits"]:
            lines.append(f"  「{h['prefix']}」 {h['title']}")
    if result["collisions"]:
        lines.append("")
        lines.append("相似撞车（前 10 对）：")
        for h in result["collisions"][:10]:
            lines.append(f"  {h['ratio']}  {h['a']}  ⟷  {h['b']}")
    if result["too_long"]:
        lines.append("")
        lines.append("超长标题：")
        for h in result["too_long"]:
            lines.append(f"  {h['len']} 字  {h['title']}")
    lines.append("")
    lines.append("分类为启发式判定（按关键词），仅用于统计句式覆盖度，不替代人工选题。")
    lines.append("撞车处理：换一个句式类别重出，最多两轮；仍不足则减量交付并写明原因，不要凑数。")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(description="标题矩阵去重与句式碰撞检测")
    ap.add_argument("file")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        text = common.read_text(args.file)
        th = common.load_json("thresholds.json")
        patterns = common.load_json("title_patterns.json")
    except (FileNotFoundError, UnicodeDecodeError, OSError, ValueError) as exc:
        print(f"[输入错误] {exc}", file=sys.stderr)
        return 2
    titles = parse_titles(text)
    if not titles:
        print("[输入错误] 没解析到任何标题行（一行一条，≥6 字）", file=sys.stderr)
        return 2
    result = check(titles, th, patterns)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
