# -*- coding: utf-8 -*-
"""
emotion_hook.py — 情绪话术密度只读检测

v1: def add_emotion(text): return text.replace("很多人", "绝大多数普通人")
    纯字符串替换，对内容零增益，还强化了空泛指代。
v2: 不改写文本，只统计焦虑话术密度，供闸门与去 AI 味流程参考。
"""
from __future__ import annotations

import json
from pathlib import Path

_DATA = Path(__file__).resolve().parent.parent / "data"


def emotion_density(text: str) -> dict:
    """返回焦虑话术命中明细与每千字密度。"""
    rules = json.loads((_DATA / "banned_words.json").read_text(encoding="utf-8"))
    terms = rules["soft"].get("anxiety", [])
    hits = {t: text.count(t) for t in terms if t in text}
    chars = len("".join(text.split()))
    total = sum(hits.values())
    return {
        "hits": hits,
        "total": total,
        "per_1k": round(total / max(chars, 1) * 1000, 2),
        "verdict": "通过" if total == 0 else "含焦虑话术，需换成具体代价描述",
    }


if __name__ == "__main__":
    print(emotion_density("再不行动就晚了，同龄人已经悄悄拉开差距，这是认知碾压。"))
