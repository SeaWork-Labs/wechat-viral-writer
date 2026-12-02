# -*- coding: utf-8 -*-
"""
compliance_scan.py — 广告法 / 平台红线扫描（只读）

用法：
    python scripts/compliance_scan.py <article.md> [--json]

退出码：0 无红线 / 1 命中红线 / 2 输入错误
说明：本扫描是词表 + 规则，不替代法务审查（见 SKILL.md 已知限制 4）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    import common
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import common

CATEGORY_LABEL = {
    "absolute": "广告法极限词",
    "claim": "功效 / 收益承诺",
    "plagiarism": "洗稿 / 规避原创检测",
    "induce": "诱导分享",
    "anxiety": "焦虑话术（扣分）",
    "induce_soft": "标题党 / 诱导（扣分）",
    "absolute_soft": "软性绝对化（仅提示）",
    "hollow_citation": "悬空引用（扣分）",
    "placeholder": "占位残留（扣分）",
}


def scan(path: str | Path) -> dict:
    text = common.read_text(path)
    result = common.scan_banned(text)
    result["chars"] = common.char_count(text)
    return result


def render(result: dict) -> str:
    lines = ["=" * 56, "合规扫描报告", "=" * 56]
    red = result["redline"]
    lines.append(f"红线命中：{len(red)} 项（阈值 0）")
    if red:
        for h in red:
            label = CATEGORY_LABEL.get(h["category"], h["category"])
            lines.append(f"  L{h['line']:<4} [{label}] 「{h['term']}」")
            lines.append(f"        …{h['snippet']}…")
        lines.append("")
        lines.append("结论：需重写。命中任一红线即一票否决，不看总分。")
        lines.append("改法：极限词删掉；功效承诺改为「可自行验证的做法」；")
        lines.append("      洗稿类表述改为 references/07-rewrite-protocol.md 的四步；")
        lines.append("      诱导分享改为正常的关注引导。")
    else:
        lines.append("  无。可进入 100 分闸门评分。")

    soft = result["soft"]
    lines.append("")
    lines.append(f"扣分话术：{len(soft)} 处")
    for h in soft[:15]:
        label = CATEGORY_LABEL.get(h["category"], h["category"])
        lines.append(f"  L{h['line']:<4} [{label}] 「{h['term']}」")

    hollow = result["hollow"]
    lines.append("")
    lines.append(f"悬空引用：{len(hollow)} 处（「研究表明」类但没给来源）")
    for h in hollow[:10]:
        lines.append(f"  L{h['line']:<4} 「{h['term']}」 …{h['snippet']}…")

    ph = result["placeholder"]
    lines.append("")
    lines.append(f"占位残留：{len(ph)} 处")
    for h in ph[:10]:
        lines.append(f"  L{h['line']:<4} 「{h['term']}」")

    if result["absolute_soft"]:
        lines.append("")
        lines.append("软性绝对化（只提示，不判红线）：" +
                     "、".join(sorted({h["term"] for h in result["absolute_soft"]})))

    lines.append("")
    lines.append("提示：本技能不判定事实真伪，只检查有没有标来源；资质类题材仍需法务审查。")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(description="广告法 / 平台红线扫描")
    ap.add_argument("file")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        result = scan(args.file)
    except (FileNotFoundError, UnicodeDecodeError, OSError) as exc:
        print(f"[输入错误] {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render(result))
    return 1 if result["redline_count"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
