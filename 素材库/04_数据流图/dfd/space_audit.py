# -*- coding: utf-8 -*-
"""留白体检：只看编出来的 PNG，把图里"空着的地方"量成数（图风规范 §二.10）。

    python space_audit.py              # 全部 17 张
    python space_audit.py 6-4          # 只量文件名含该串的

两列指标，都在"内容外框"里量（不含 standalone 的 10 pt 白边）：
  空格   把外框切成 1 cm 见方的格子，`墨迹 < 0.8%` 的格子算空；空格率 = 空格 ÷ 总格数。
         **只作诊断**：11 条流的图天然疏，这个数高不高不说明画得好不好。
  空块   最大的一块连续空白有多大（宽 × 高，cm）。硬判据是"不许同时 ≥6 cm 宽、≥4 cm 高"——
         这种块通常意味着"有个框孤零零挂在角上，只连一两条线"。

判据：空块 宽 ≥ 6 cm 且 高 ≥ 4 cm 即失败。
"""
import sys
from pathlib import Path

import numpy as np
import pymupdf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DPI = 300.0
CELL_CM = 1.0
EMPTY_INK = 0.008          # 一格墨迹低于 0.8% 算空（一条满宽线的墨迹约 1.9%）
BAD_W, BAD_H = 6.0, 4.0    # 又宽又高的空白块判失败


def ink_mask(png):
    pix = pymupdf.Pixmap(str(png))
    if pix.n > 3:                      # CMYK / alpha → RGB
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    return (255 - a[:, :, :3].astype(np.int16).min(axis=2)) > 26


def max_rect(empty):
    """最大全空矩形（按格算）：返回 (格数, 宽格, 高格, 左上角格坐标)。"""
    H, W = empty.shape
    best = (0, 0, 0, 0, 0)
    h = [0] * W
    for y in range(H):
        for x in range(W):
            h[x] = h[x] + 1 if empty[y, x] else 0
        st = []
        for x in range(W + 1):
            cur = h[x] if x < W else 0
            sx = x
            while st and st[-1][0] >= cur:
                hh, sx = st.pop()
                if hh * (x - sx) > best[0]:
                    best = (hh * (x - sx), x - sx, hh, sx, y - hh + 1)
            st.append((cur, sx))
    return best


def measure(png):
    m = ink_mask(png)
    ys, xs = np.nonzero(m)
    if len(xs) == 0:
        return None
    sub = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    sh, sw = sub.shape
    px_cm = DPI / 2.54
    cell = int(round(CELL_CM * px_cm))
    ny, nx = max(1, sh // cell), max(1, sw // cell)
    blocks = sub[:ny * cell, :nx * cell].reshape(ny, cell, nx, cell).mean(axis=(1, 3))
    empty = blocks < EMPTY_INK
    area, w, hh, gx, gy = max_rect(empty)
    return {
        "w_cm": sw / px_cm, "h_cm": sh / px_cm,
        "empty": empty.mean(),
        "bw": w * CELL_CM, "bh": hh * CELL_CM, "at": (gx, gy),
    }


def main():
    args = sys.argv[1:]
    pngs = sorted(p for p in ROOT.glob("图6-*.png")
                  if not args or any(a in p.name for a in args))
    if not pngs:
        sys.exit("没有找到 PNG")
    bad = 0
    print("%-26s %-12s %-6s %s" % ("图", "尺寸cm", "空格", "最大空块（宽×高 / 位置）"))
    print("-" * 78)
    for png in pngs:
        r = measure(png)
        if r is None:
            print("%-26s 空白图" % png.stem)
            bad += 1
            continue
        fail = r["bw"] >= BAD_W and r["bh"] >= BAD_H
        bad += 1 if fail else 0
        print("%-26s %-12s %-6s %4.0f×%-3.0f cm  @(%2d,%2d)%s"
              % (png.stem, "%.1f×%.1f" % (r["w_cm"], r["h_cm"]),
                 "%.0f%%" % (r["empty"] * 100),
                 r["bw"], r["bh"], r["at"][0], r["at"][1],
                 "   ← 留白成块" if fail else ""))
    print("-" * 78)
    print("%d 张，留白超标 %d 张（判据：空白块 ≥%.0f cm 宽且 ≥%.0f cm 高）"
          % (len(pngs), bad, BAD_W, BAD_H))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
