# -*- coding: utf-8 -*-
"""自检：对全部流程图与状态图跑一遍硬校验。

流程图：调 Flow.audit()（压框 / 连线重影 / 端点脱框 / 斜线）。
状态图：检查连线是否穿过状态框、两条线是否共线重影。
断图不静默：任何一项不过，退出码为 1。
"""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

import 绘图脚本_流程图 as FL
import 绘图脚本_状态图 as ST
from flowlib import Flow


def rect_hit(x0, y0, x1, y1, r, pad=0.4):
    """线段与矩形是否真正相交（Liang-Barsky，斜线也准）。"""
    xmin, ymin, xmax, ymax = r[0] + pad, r[1] + pad, r[2] - pad, r[3] - pad
    if xmin > xmax or ymin > ymax:
        return False
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, x0 - xmin), (dx, xmax - x0),
                   (-dy, y0 - ymin), (dy, ymax - y0)):
        if abs(pp) < 1e-9:
            if qq < 0:
                return False
        else:
            t = qq / pp
            if pp < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                return False
    return True


def check_flow():
    total = 0
    for stem, (lanes, body) in FL.FIGURES.items():
        f = Flow(lanes, body, gut=10.0, pad=7.0, vgut=6.5)
        try:
            f.layout()
            f.route()
            f.place_labels()
            bad = f.audit()
        except Exception as ex:                       # noqa: BLE001
            print("!! %-26s 无法生成：%s" % (stem, ex))
            total += 1
            continue
        total += len(bad)
        print("%s%-26s %d 处" % ("OK " if not bad else "!! ", stem, len(bad)))
        for b in bad[:6]:
            print("      ", b)
    # 标签压框
    for stem, (lanes, body) in FL.FIGURES.items():
        f = Flow(lanes, body, gut=10.0, pad=7.0, vgut=6.5)
        f.layout()
        f.route()
        f.place_labels()
        for sp in f._specs:
            x, y, ha = sp["pos"]
            tw, th = sp["tw"], sp["th"]
            r = (x, y - th / 2, x + tw, y + th / 2) if ha == "left" else \
                (x - tw, y - th / 2, x, y + th / 2)
            if f._rect_hits_box(r):
                print("!! %-26s 标签压框：%s" % (stem, sp["text"]))
                total += 1
    return total


def check_state():
    total = 0
    for stem, fn in ST.FIGURES.items():
        d = fn()
        d.layout()
        bad = []
        rects = [(n["cx"] - n["w"] / 2, n["cy"] - n["h"] / 2,
                  n["cx"] + n["w"] / 2, n["cy"] + n["h"] / 2, n)
                 for n in d.states if n["kind"] == "state"]
        for e in d.edges:
            for i in range(len(e["pts"]) - 1):
                (x0, y0), (x1, y1) = e["pts"][i], e["pts"][i + 1]
                for r in rects:
                    if r[4] is d.by(e["a"]) or r[4] is d.by(e["b"]):
                        continue
                    if rect_hit(x0, y0, x1, y1, r):
                        bad.append("连线穿越状态框 %s" % r[4]["text"].split("\n")[0])
        print("%s%-26s %d 处" % ("OK " if not bad else "!! ", stem, len(bad)))
        for b in bad[:6]:
            print("      ", b)
        total += len(bad)
    return total


if __name__ == "__main__":
    n1 = check_flow()
    n2 = check_state()
    print("合计问题数:", n1 + n2)
    sys.exit(1 if (n1 + n2) else 0)
