# -*- coding: utf-8 -*-
"""把一张图的一小块裁出来放大，供审图时看细节（不看全图看不出的毛病都在细节里）。

用法：
    python crop.py 图6-4_M3一层DFD.png 0.0 0.0 0.5 0.5     # 左上四分之一
    python crop.py 图6-4_M3一层DFD.png 0.4 0.3 0.2 0.2 3   # 从 (0.4,0.3) 起取 20%×20%，放大 3 倍
参数都是相对全图的 0～1 比例（x0 y0 w h），最后可给一个放大倍数（默认 2.5）。
输出写到 %TEMP%\\dsh-crop\\ 下并打印路径。
"""
import os
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(os.environ.get("TEMP", "/tmp")) / "dsh-crop"

name = sys.argv[1]
x0, y0, w, h = (float(v) for v in sys.argv[2:6])
zoom = float(sys.argv[6]) if len(sys.argv) > 6 else 2.5

src = Path(name)
if not src.exists():
    src = ROOT / name
doc = pymupdf.open(str(src))
page = doc[0]
r = page.rect
clip = pymupdf.Rect(r.x0 + x0 * r.width, r.y0 + y0 * r.height,
                    r.x0 + (x0 + w) * r.width, r.y0 + (y0 + h) * r.height)
OUT.mkdir(parents=True, exist_ok=True)
dst = OUT / ("%s_%.2f_%.2f_x%.1f.png" % (src.stem, x0, y0, zoom))
pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip, alpha=False)
pix.save(dst)
doc.close()
print(dst)
print("%d × %d px   clip=%.1f,%.1f → %.1f,%.1f pt" % (pix.width, pix.height, clip.x0, clip.y0, clip.x1, clip.y1))
