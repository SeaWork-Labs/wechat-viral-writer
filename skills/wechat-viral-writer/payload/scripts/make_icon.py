#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_icon.py — 生成 wechat-viral-writer 2.0.0 图标（可复现）

设计：深绿渐变圆角底 + 白色对话气泡（公众号内容载体）+ 气泡内三条递增
橙柱与箭头（传播增长）+ 右上两颗外散圆点（扩散）。
纯图形符号，不用汉字字标，避免字体依赖；48px 下轮廓仍可辨。

输出（assets/）：
    icon.svg              矢量源，改色改形只改本文件常量与 SVG 段
    icon-1024.png         主用（深绿底）
    icon-512/256/128.png  多尺寸
    icon-transparent.png  透明底（浅色界面备选）
另在上级 _build/ 输出 48 / 64 预览，用于肉眼验收，不进技能包。

用法：python scripts/make_icon.py
依赖：Pillow（**仅构建图标时需要**，技能运行本身零第三方依赖）
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
BUILD = ROOT.parent / "_build"

SIZE = 1024
SS = 4                      # 超采样倍数，抗锯齿
S = SIZE * SS

# ---- 可调常量（改这里即可重出整套图） ----
BG_STOPS = [
    (0.00, (0x04, 0x2E, 0x22)),   # 深墨绿
    (0.45, (0x08, 0x6E, 0x4A)),   # 中绿
    (1.00, (0x14, 0xAA, 0x6E)),   # 亮绿
]
BUBBLE_STOPS = [
    (0.00, (0xE6, 0xF8, 0xF0)),
    (1.00, (0xFF, 0xFF, 0xFF)),
]
ORANGE_STOPS = [
    (0.00, (0xFF, 0x5A, 0x2B)),
    (1.00, (0xFF, 0xA8, 0x3D)),
]

BUBBLE_BOX = (140, 265, 790, 735)
BUBBLE_RADIUS = 105
TAIL = [(240, 690), (245, 805), (350, 735)]
BARS = [(261, 120), (401, 190), (541, 250)]   # (x0, 高度)，底边 y=640
BAR_W = 78
BAR_Y0 = 640
# 尖顶 + 与柱等宽的矩形底：底边压到柱身内，柱顶圆角被完全覆盖，无接缝露白
ARROW = [(580, 312), (619, 392), (619, 420), (541, 420), (541, 392)]
DOTS = [(818, 232, 36, (0xFF, 0x9A, 0x3D)), (896, 158, 22, (0xFF, 0xB3, 0x5C))]
BG_RADIUS = 220
# ------------------------------------------


def pick(stops, t: float):
    t = min(max(t, 0.0), 1.0)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if p0 <= t <= p1:
            local = 0.0 if p1 == p0 else (t - p0) / (p1 - p0)
            return tuple(int(round(c0[i] + (c1[i] - c0[i]) * local)) for i in range(3))
    return stops[-1][1]


def gradient(size: int, stops) -> Image.Image:
    """256×256 生成斜向渐变再放大，避免逐像素扫 4096²。"""
    small = 256
    img = Image.new("RGB", (small, small))
    px = img.load()
    for y in range(small):
        for x in range(small):
            t = (x / (small - 1)) * 0.55 + (1 - y / (small - 1)) * 0.45
            px[x, y] = pick(stops, t)
    return img.resize((size, size), Image.Resampling.BICUBIC).convert("RGBA")


def p(v: int) -> int:
    return int(v * SS)


def layer_mask(draw_fn) -> Image.Image:
    m = Image.new("L", (S, S), 0)
    draw_fn(ImageDraw.Draw(m))
    return m


def tinted(grad: Image.Image, mask: Image.Image) -> Image.Image:
    out = grad.copy()
    out.putalpha(mask)
    return out


def render(with_bg: bool = True) -> Image.Image:
    base = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    if with_bg:
        bg = gradient(S, BG_STOPS)
        bg.putalpha(layer_mask(
            lambda d: d.rounded_rectangle([0, 0, S - 1, S - 1],
                                          radius=p(BG_RADIUS), fill=255)))
        base = Image.alpha_composite(base, bg)

    # 位移柔影，让气泡从底面上浮起来
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle([p(140), p(285), p(790), p(755)],
                         radius=p(BUBBLE_RADIUS), fill=(2, 28, 20, 105))
    sd.polygon([(p(x), p(y + 20)) for x, y in TAIL], fill=(2, 28, 20, 105))
    sh = sh.filter(ImageFilter.GaussianBlur(p(26)))
    base = Image.alpha_composite(base, sh)

    # 白色对话气泡（主体 + 尾巴共用一张渐变，接缝不可见）
    def bubble_shape(d):
        d.rounded_rectangle([p(BUBBLE_BOX[0]), p(BUBBLE_BOX[1]),
                              p(BUBBLE_BOX[2]), p(BUBBLE_BOX[3])],
                             radius=p(BUBBLE_RADIUS), fill=255)
        d.polygon([(p(x), p(y)) for x, y in TAIL], fill=255)
    bubble = tinted(gradient(S, BUBBLE_STOPS), layer_mask(bubble_shape))
    base = Image.alpha_composite(base, bubble)

    # 三条递增橙柱 + 顶端箭头
    def bars_shape(d):
        for x0, h in BARS:
            d.rounded_rectangle([p(x0), p(BAR_Y0 - h), p(x0 + BAR_W), p(BAR_Y0)],
                                 radius=p(18), fill=255)
        d.polygon([(p(x), p(y)) for x, y in ARROW], fill=255)
    bars = tinted(gradient(S, ORANGE_STOPS), layer_mask(bars_shape))
    base = Image.alpha_composite(base, bars)

    # 右上外散圆点（传播扩散）
    dots = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    for cx, cy, r, color in DOTS:
        dd.ellipse([p(cx - r), p(cy - r), p(cx + r), p(cy + r)], fill=color + (255,))
    base = Image.alpha_composite(base, dots)

    return base.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


SVG = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">
  <defs>
    <linearGradient id="bg" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0" stop-color="#042E22"/><stop offset="0.45" stop-color="#086E4A"/>
      <stop offset="1" stop-color="#14AA6E"/>
    </linearGradient>
    <linearGradient id="bubble" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0" stop-color="#E6F8F0"/><stop offset="1" stop-color="#FFFFFF"/>
    </linearGradient>
    <linearGradient id="orange" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0" stop-color="#FF5A2B"/><stop offset="1" stop-color="#FFA83D"/>
    </linearGradient>
    <filter id="soft" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="26"/>
    </filter>
  </defs>
  <rect x="0" y="0" width="1024" height="1024" rx="220" fill="url(#bg)"/>
  <g filter="url(#soft)" fill="#021C14" opacity="0.42">
    <rect x="140" y="285" width="650" height="470" rx="105"/>
    <polygon points="240,710 245,825 350,755"/>
  </g>
  <g fill="url(#bubble)">
    <rect x="140" y="265" width="650" height="470" rx="105"/>
    <polygon points="240,690 245,805 350,735"/>
  </g>
  <g fill="url(#orange)">
    <rect x="261" y="520" width="78" height="120" rx="18"/>
    <rect x="401" y="450" width="78" height="190" rx="18"/>
    <rect x="541" y="390" width="78" height="250" rx="18"/>
    <polygon points="580,312 619,392 619,420 541,420 541,392"/>
  </g>
  <circle cx="818" cy="232" r="36" fill="#FF9A3D"/>
  <circle cx="896" cy="158" r="22" fill="#FFB35C"/>
</svg>
'''


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)

    main_png = render(with_bg=True)
    main_png.save(ASSETS / "icon-1024.png")
    for n in (512, 256, 128):
        main_png.resize((n, n), Image.Resampling.LANCZOS).save(ASSETS / f"icon-{n}.png")
    render(with_bg=False).save(ASSETS / "icon-transparent.png")
    (ASSETS / "icon.svg").write_text(SVG, encoding="utf-8")

    for n in (48, 64, 96):
        main_png.resize((n, n), Image.Resampling.LANCZOS).save(BUILD / f"icon-probe-{n}.png")

    print("图标已生成：")
    for f in sorted(ASSETS.iterdir()):
        print(f"  assets/{f.name}  {f.stat().st_size} bytes")
    print("缩略预览：")
    for n in (48, 64, 96):
        print(f"  _build/icon-probe-{n}.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
