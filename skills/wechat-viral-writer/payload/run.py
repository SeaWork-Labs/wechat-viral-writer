# -*- coding: utf-8 -*-
"""
run.py — wechat-viral-writer 2.0.0 的 CLI 入口：**质检，不生成文章**

v1 的 run.py 用四段模板拼出约 200 字「文章」，却宣称输出 3000 字，
还从 8 个标题模板里 random.choice 抽 20 次（必然重复）。
那套实现在 no-skill 对照实验里是负增益，2.0 已删除。
正文由 Agent 按 prompt/ 生成，本文件只负责验收。

用法：
    python run.py --config                 打印并校验配置
    python run.py --check article.md      100 分发布闸门（--strict 加严）
    python run.py --compliance article.md 广告法 / 平台红线扫描
    python run.py --titles title_matrix.md 标题矩阵去重
    python run.py --deai article.md       去 AI 味四维扫描
    python run.py --self-test             跑正反例回归

退出码：0 通过 / 1 未达标或被否决 / 2 输入或配置错误
依赖：纯标准库，离线，无网络请求，无第三方包。
"""
from __future__ import annotations

import argparse
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import common  # noqa: E402


def _cfg() -> dict:
    cfg = common.load_mini_yaml(ROOT / "config.yaml")
    problems = common.validate_config(cfg)
    if problems:
        raise ValueError("config.yaml 校验失败：" + "; ".join(problems))
    return cfg


def _call(module_name: str, argv: list[str]) -> tuple[int, str]:
    mod = __import__(module_name)
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = mod.main(argv)
    return code, buf.getvalue().strip()


def self_test() -> int:
    """正反例回归：v1 的真实输出必须被 2.0 的闸门拦下。"""
    examples = ROOT / "examples"
    good = examples / "good-article.md"
    bad = examples / "bad-v1-output.md"
    titles = examples / "good-title-matrix.md"
    missing = [str(p) for p in (good, bad, titles) if not p.exists()]
    if missing:
        print("[输入错误] 缺少示例文件：" + ", ".join(missing), file=sys.stderr)
        return 2

    checks: list[tuple[str, int, int, str]] = []  # name, got, want, detail

    code, _ = _call("compliance_scan", [str(bad)])
    checks.append(("v1 反例命中红线", code, 1, "compliance_scan 应返回 1"))

    code, _ = _call("check_article", ["--strict", str(bad)])
    checks.append(("v1 反例过不了闸门", code, 1, "check_article --strict 应返回 1"))

    code, out = _call("check_article", ["--strict", str(good)])
    checks.append(("正例通过闸门", code, 0, "check_article --strict 应返回 0"))

    code, _ = _call("title_dedupe", [str(titles)])
    checks.append(("标题矩阵去重通过", code, 0, "title_dedupe 应返回 0"))

    code, _ = _call("deai_scan", [str(good)])
    checks.append(("正例去 AI 味通过", code, 0, "deai_scan 应返回 0"))

    print("=" * 56)
    print("self-test 回归（纯标准库，离线）")
    print("=" * 56)
    failed = 0
    for name, got, want, note in checks:
        ok = got == want
        failed += 0 if ok else 1
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:<24} 退出码 {got}（期望 {want}）  {note}")
    print("")
    print("结论：" + ("全部通过" if failed == 0 else f"{failed} 项未通过，请检查示例与阈值"))
    return 0 if failed == 0 else 1


def main(argv: list[str] | None = None) -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(
        description="wechat-viral-writer 2.0.0 质检入口（不生成文章）",
        epilog="正文由 Agent 按 prompt/ 生成；本工具只负责验收。",
    )
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--config", action="store_true", help="打印并校验 config.yaml")
    g.add_argument("--check", metavar="FILE", help="100 分发布闸门")
    g.add_argument("--compliance", metavar="FILE", help="广告法 / 平台红线扫描")
    g.add_argument("--titles", metavar="FILE", help="标题矩阵去重")
    g.add_argument("--deai", metavar="FILE", help="去 AI 味四维扫描")
    g.add_argument("--self-test", action="store_true", help="正反例回归")
    ap.add_argument("--strict", action="store_true", help="配合 --check：未达通过线返回 1")
    ap.add_argument("--json", action="store_true", help="输出 JSON（部分子命令支持）")
    args = ap.parse_args(argv)

    try:
        cfg = _cfg()
    except (OSError, ValueError) as exc:
        print(f"[配置错误] {exc}", file=sys.stderr)
        return 2

    if args.config:
        print("config.yaml 校验通过：")
        for k, v in cfg.items():
            if not k.startswith("_"):
                print(f"  {k}: {v}")
        return 0

    if args.self_test:
        return self_test()

    route = None
    extra: list[str] = []
    if args.check:
        route, extra = "check_article", [args.check]
        if args.strict:
            extra.append("--strict")
        if args.json:
            extra.append("--json")
    elif args.compliance:
        route, extra = "compliance_scan", [args.compliance]
        if args.json:
            extra.append("--json")
    elif args.titles:
        route, extra = "title_dedupe", [args.titles]
        if args.json:
            extra.append("--json")
    elif args.deai:
        route, extra = "deai_scan", [args.deai]
        if args.json:
            extra.append("--json")

    if route is None:
        ap.print_help()
        print("\n提示：目标字数等默认值取自 config.yaml（当前 length=%s）。" % cfg.get("length"))
        return 2

    try:
        mod = __import__(route)
        return mod.main(extra)
    except (FileNotFoundError, UnicodeDecodeError, ValueError, OSError) as exc:
        print(f"[输入错误] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
