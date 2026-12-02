# -*- coding: utf-8 -*-
"""
hook/ — 只读校验函数。

【重要】v1 的三个 hook 是「改写文本」的（加【必看】前缀、替换「很多人」、
硬塞「提升效率3倍」），而且从未被 run.py import，属于死代码 + 合规风险。
v2 全部改为**只读检测**，由 check_article.py 在闸门里实际调用。
"""
from .title_hook import check_title
from .emotion_hook import emotion_density
from .sell_hook import check_cta

__all__ = ["check_title", "emotion_density", "check_cta"]
