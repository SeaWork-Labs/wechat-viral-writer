# -*- coding: utf-8 -*-
"""
common.py — 共享层（纯标准库、离线、只读）

职责：路径定位、编码回退、极简 config.yaml 解析、词表加载、
文本切分与统计、违禁词扫描、标题相似度。

所有脚本都从这里取数据，避免各自硬编码阈值。
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def setup_stdout() -> None:
    """Windows 控制台默认 GBK，中文输出会崩，这里统一改 UTF-8。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def read_text(path: str | Path) -> str:
    """按 utf-8 / utf-8-sig / gb18030 顺序回退；失败要明确报错，不吞异常。"""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"输入文件不存在：{p}")
    last = None
    for enc in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return p.read_text(encoding=enc)
        except UnicodeDecodeError as exc:
            last = exc
    raise UnicodeDecodeError("utf-8/gb18030", b"", 0, 1, f"无法解码 {p}：{last}")


def load_json(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def load_ai_terms() -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    cur = "misc"
    for line in (DATA / "ai_terms.txt").read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("[") and s.endswith("]"):
            cur = s[1:-1].strip()
            groups.setdefault(cur, [])
        else:
            groups.setdefault(cur, []).append(s)
    return groups


def load_mini_yaml(path: str | Path) -> dict:
    """
    极简 YAML：只支持 `key: value` 与缩进列表 `- item`，注释以 # 开头。
    刻意不引入 PyYAML —— 技能运行零第三方依赖。
    """
    result: dict = {}
    current_key: str | None = None
    for raw in read_text(path).splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        stripped = line.strip()
        if stripped.startswith("- "):
            if current_key is None:
                raise ValueError(f"列表项没有归属键：{raw}")
            result.setdefault(current_key, [])
            result[current_key].append(_cast(stripped[2:].strip()))
            continue
        if ":" not in stripped:
            raise ValueError(f"不支持的 YAML 行：{raw}")
        key, _, value = stripped.partition(":")
        key = key.strip()
        value = value.split(" #", 1)[0].strip()
        if value == "":
            result[key] = []
            current_key = key
        else:
            result[key] = _cast(value)
            current_key = None
    return result


def _cast(value: str):
    v = value.strip().strip('"').strip("'")
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    if v.lower() in ("true", "false"):
        return v.lower() == "true"
    return v


def validate_config(cfg: dict) -> list[str]:
    """返回问题列表；为空表示配置可用。v1 的 config 无人读取，v2 启动即校验。"""
    problems: list[str] = []
    required_int = ("length", "length_min", "length_max", "title_count", "pass_score")
    for k in required_int:
        if k not in cfg:
            problems.append(f"缺少必填项 {k}")
        elif not isinstance(cfg[k], int):
            problems.append(f"{k} 应为整数，实际 {cfg[k]!r}")
    if isinstance(cfg.get("length"), int) and isinstance(cfg.get("length_min"), int):
        if not cfg["length_min"] <= cfg["length"] <= cfg.get("length_max", 10**9):
            problems.append("length 需在 [length_min, length_max] 区间内")
    for key in ("platforms", "goals", "styles", "cta_options"):
        if not isinstance(cfg.get(key), list) or not cfg[key]:
            problems.append(f"{key} 应为非空列表")
    if isinstance(cfg.get("goal"), str) and cfg["goal"] not in cfg.get("goals", []):
        problems.append(f"goal={cfg['goal']} 不在 goals 列表内")
    return problems


def split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"[。！？!?；;\n]+", text)
    return [p.strip() for p in parts if len(p.strip()) >= 2]


def char_count(text: str) -> int:
    """去空白后的字符数；报告里按这个口径说明，不假装是精确「中文字数」。"""
    return len(re.sub(r"\s+", "", text))


def cv(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = statistics.mean(values)
    if mean == 0:
        return 0.0
    return statistics.pstdev(values) / mean


def count_hits(text: str, terms: list[str]) -> dict[str, int]:
    return {t: text.count(t) for t in terms if t and t in text}


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def snippet(text: str, pos: int, width: int = 24) -> str:
    return text[max(0, pos - 8): pos + width].replace("\n", " ").strip()


def scan_banned(text: str) -> dict:
    """
    返回 redline / soft / hollow / placeholder 四类命中，每条带位置与类别。
    redline 命中即一票否决；soft 只扣分。
    """
    rules = load_json("banned_words.json")
    redline: list[dict] = []
    soft: list[dict] = []

    for category, terms in rules["redline"].items():
        for term in terms:
            start = 0
            while True:
                pos = text.find(term, start)
                if pos < 0:
                    break
                redline.append({
                    "category": category, "term": term,
                    "line": line_of(text, pos), "snippet": snippet(text, pos),
                })
                start = pos + len(term)

    for category, terms in rules["soft"].items():
        if category in ("absolute_soft", "hollow_citation"):
            continue
        for term in terms:
            start = 0
            while True:
                pos = text.find(term, start)
                if pos < 0:
                    break
                soft.append({
                    "category": category, "term": term,
                    "line": line_of(text, pos), "snippet": snippet(text, pos),
                })
                start = pos + len(term)

    # 软性绝对化：只提示，不判红线（避免叙事用「唯一」被误杀）
    absolute_soft = [
        {"category": "absolute_soft", "term": t,
         "line": line_of(text, text.find(t)), "snippet": snippet(text, text.find(t))}
        for t in rules["soft"]["absolute_soft"] if t in text
    ]

    # 悬空引用：命中「研究表明」等，但同句里没有来源标记
    hollow: list[dict] = []
    for marker in rules["soft"]["hollow_citation"]:
        start = 0
        while True:
            pos = text.find(marker, start)
            if pos < 0:
                break
            tail = text[pos: pos + 60]
            has_source = any(x in tail for x in ("《", "来源", "报告", "据", "20", "19"))
            if not has_source:
                hollow.append({
                    "category": "hollow_citation", "term": marker,
                    "line": line_of(text, pos), "snippet": snippet(text, pos),
                })
            start = pos + len(marker)

    placeholders = ["待补充", "自动生成", "（此处", "TODO", "XXX", "xxx", "待确认"]
    placeholder_hits = [
        {"category": "placeholder", "term": t,
         "line": line_of(text, text.find(t)), "snippet": snippet(text, text.find(t))}
        for t in placeholders if t in text
    ]

    return {
        "redline": redline,
        "soft": soft,
        "absolute_soft": absolute_soft,
        "hollow": hollow,
        "placeholder": placeholder_hits,
        "redline_count": len(redline),
        "soft_count": len(soft),
    }


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def extract_title(text: str) -> str | None:
    for line in text.splitlines()[:6]:
        s = line.strip()
        if s.startswith("# "):
            return s[2:].strip()
        if s.lower().startswith("title:"):
            return s[6:].strip()
    return None


__all__ = [
    "ROOT", "DATA", "setup_stdout", "read_text", "load_json", "load_ai_terms",
    "load_mini_yaml", "validate_config", "split_paragraphs", "split_sentences",
    "char_count", "cv", "count_hits", "scan_banned", "similarity", "extract_title",
]
