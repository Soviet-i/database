# -*- coding: utf-8 -*-
"""量一张图的真实几何，供手排坐标用。

    python rects.py 6-5        # 打印每个框的真实外框与边上的可用端口范围
    python rects.py 6-5 pts    # 再打印每条流折线点解析后的坐标

dfd_lib 的尺寸探针会把"文字＋内边距"造成的实际大小量出来。手写中间折点时
（比如从某只圆柱的北边落到 8.60 的通道），必须用这里的真实边，不能按
minimum size 估——差 0.1～0.3cm 就会插进框里。
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
slug = sys.argv[1]
want_pts = "pts" in sys.argv[2:]

spec = importlib.util.spec_from_file_location("figmod", HERE / (slug + ".py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
f = mod.f
f.probe()

print("%-8s %-6s %-34s %s" % ("名字", "类型", "外框 x0..x1 / y0..y1", "端口安全区"))
for n, d in f.nodes.items():
    x0, y0, x1, y1 = f.rect(n)
    if d["k"] == "store":
        sx = (x1 - x0) / 2 - 0.55
        sy = 0.085 * (y1 - y0) + 0.02
        note = "上/下 %.2f~%.2f  左/右 %.2f~%.2f" % (x0 + sx, x1 - sx, y0 + sy, y1 - sy)
    elif d["k"] == "proc":
        note = "上/下 %.2f~%.2f  左/右 %.2f~%.2f" % (x0 + 0.30, x1 - 0.30, y0 + 0.30, y1 - 0.30)
    else:
        note = "上/下 %.2f~%.2f  左/右 %.2f~%.2f" % (x0 + 0.02, x1 - 0.02, y0 + 0.02, y1 - 0.02)
    print("%-8s %-6s %6.2f..%6.2f / %6.2f..%6.2f   %s"
          % (n, d["k"], x0, x1, y0, y1, note))

if want_pts:
    print()
    for fl in f.flows:
        pts = f.PS(fl["pts"])
        print("%-22s %s" % (fl["fid"], " → ".join("(%.2f,%.2f)" % p for p in pts)))
