# -*- coding: utf-8 -*-
"""
sell_hook.py — CTA 合规只读检测

v1: def add_sell(text, product="某课程"):
        return text + "\\n\\n👉 我正在用的【某课程】，已经帮我提升效率3倍。"
    硬编码功效断言（「提升效率3倍」无来源），违反广告法，且 product 是占位符。
v2: 不往正文塞任何内容，只检查文末 CTA 是否合规。
"""
from __future__ import annotations

import json
from pathlib import Path

_DATA = Path(__file__).resolve().parent.parent / "data"


def check_cta(text: str, tail_chars: int = 400) -> list[str]:
    """检查文末转化段；返回问题列表，空列表表示合规。"""
    rules = json.loads((_DATA / "banned_words.json").read_text(encoding="utf-8"))
    tail = text[-tail_chars:]
    issues: list[str] = []
    for word in rules["redline"].get("claim", []):
        if word in tail:
            issues.append(f"CTA 含功效 / 收益承诺：「{word}」")
    for word in rules["redline"].get("induce", []):
        if word in tail:
            issues.append(f"CTA 含诱导分享：「{word}」")
    for word in rules["redline"].get("absolute", []):
        if word in tail:
            issues.append(f"CTA 含极限词：「{word}」")
    if "某课程" in tail or "【产品】" in tail:
        issues.append("CTA 仍是占位产品名，未替换")
    return issues


if __name__ == "__main__":
    print(check_cta("关注我，带你看懂更多底层逻辑。"))
    print(check_cta("我正在用的【某课程】，已经帮我提升效率3倍，不转不是中国人。"))
