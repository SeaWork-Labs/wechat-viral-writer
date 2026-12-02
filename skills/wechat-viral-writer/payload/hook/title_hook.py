# -*- coding: utf-8 -*-
"""
title_hook.py — 标题合规只读检测

v1: def enhance_title(title): return f"【必看】{title}（90%的人不知道）"
    批量给标题加前缀，制造标题党且所有标题同质化。
v2: 不再改写任何文本，只返回问题清单，由闸门决定是否扣分。
"""
from __future__ import annotations

import json
from pathlib import Path

_DATA = Path(__file__).resolve().parent.parent / "data"


def _rules() -> dict:
    return json.loads((_DATA / "banned_words.json").read_text(encoding="utf-8"))


def check_title(title: str, max_len: int = 30) -> list[str]:
    """返回问题列表；空列表表示标题可用。绝不修改输入。"""
    issues: list[str] = []
    if not title:
        return ["缺少标题"]
    rules = _rules()
    for prefix in rules["redline"].get("absolute", []):
        if title.startswith(prefix):
            issues.append(f"以广告法极限词开头：「{prefix}」")
    for prefix in ("【必看】", "震惊！", "99%的人", "90%的人不知道", "不看后悔"):
        if title.startswith(prefix):
            issues.append(f"标题党前缀：「{prefix}」")
    for word in rules["soft"].get("induce_soft", []):
        if word in title:
            issues.append(f"诱导 / 无来源比例：「{word}」")
    for word in rules["redline"].get("claim", []):
        if word in title:
            issues.append(f"功效 / 收益承诺：「{word}」")
    if len(title) > max_len:
        issues.append(f"标题 {len(title)} 字，超过 {max_len} 字（列表页会截断）")
    return issues


if __name__ == "__main__":
    for t in ["【必看】普通人翻身（90%的人不知道）", "给职场人的信息筛选清单，不用额外基础"]:
        print(t, "→", check_title(t))
