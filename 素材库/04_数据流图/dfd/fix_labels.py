# -*- coding: utf-8 -*-
"""给归属不清的流名另找位置，判据与渲染器一致（直接调 Fig._clear_of）。

    python fix_labels.py               # 17 张里所有归属不清的流名
    python fix_labels.py 6-4c          # 只处理一张
    python fix_labels.py -n 6-4c       # 只看，不写回脚本

做法：在流名所属折线上每 0.08 cm 取一点，沿法线两侧 0.24～0.90 cm 试位置，
再用"离自己那条线的距离 own""离别的流的最短距离 other"打分——
**先让 other - own 变大，再让 own 变小**。找到比现在更好的位置就直接写回脚本的
`LABEL_FIX`（`{fid: (x, y, anchor)}`，已写在脚本里的位置会被保留并作为障碍）。

图例、别的流名、框、交叉点保留区都算障碍（`Fig._clear_of` 一把判掉）。
"""
import re
import sys
from pathlib import Path

from dfd_lib import pt_seg
from figures import SLUGS as ALL_SLUGS
from label_audit import load

HERE = Path(__file__).resolve().parent
STEP, D0, D1, DD = 0.08, 0.24, 0.90, 0.06


def score(segs, i, pt):
    """own／other：pt 到自己那条线与到别的流的最短距离。"""
    own = min((pt_seg(pt, p, q) for j, p, q in segs if j == i), default=9.9)
    oth = min((pt_seg(pt, p, q) for j, p, q in segs if j != i), default=9.9)
    return own, oth


def search(f, segs, i, d_now, o_now):
    """在流 i 的折线周围找 better 位置。

    返回 (best, near)：best 按"别线比自己远多少"打分；near 只按"离自己那条线最近"，
    用于实在找不到干净位置时的兜底。
    """
    w, h = f.label_size[i]
    placed = [(j, f.label_box(j)) for j in range(len(f.flows)) if j != i]
    best = near_best = None
    for k in range(len(f.flows[i]["pts2"]) - 1):
        p, q = f.flows[i]["pts2"][k], f.flows[i]["pts2"][k + 1]
        horiz = abs(p[1] - q[1]) < 1e-9
        L = abs(q[0] - p[0]) if horiz else abs(q[1] - p[1])
        n = max(1, int(L / STEP))
        for s in range(n + 1):
            t = s / n
            cx, cy = p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])
            d = D0
            while d <= D1 + 1e-9:
                for side in (1, -1):
                    if horiz:
                        px, py, anchor = cx, cy + side * d, ("south" if side > 0 else "north")
                    else:
                        px, py, anchor = cx + side * d, cy, ("west" if side > 0 else "east")
                    bx = f._box_for(px, py, anchor, w, h)
                    if not f._clear_of(bx, i, placed, 0.185):
                        d += DD
                        continue
                    own, oth = score(segs, i, (px, py))
                    if own > 1.02:
                        d += DD
                        continue
                    gain = round((oth - own) - (o_now - d_now), 3)
                    cand = (gain, round(oth - own, 3), abs(own - 0.40), px, py, anchor, own, oth)
                    if best is None or cand[:3] > best[:3]:
                        best = cand
                    # 备选：只看"离自己那条线最近"。实在没有干净位置时用它，
                    # 宁可名字贴着邻线（能认出是这条线的），也别飘到 8 cm 外去。
                    near = (own, oth, px, py, anchor)
                    if near_best is None or near[:2] < near_best[:2]:
                        near_best = near
                d += DD
    return best, near_best


def patch_script(slug, fixes):
    """把 fixes 合并进脚本里的 LABEL_FIX 字典（统一重排成一行一条）。"""
    p = HERE / (slug + ".py")
    s = p.read_text(encoding="utf-8")
    m = re.search(r"LABEL_FIX = \{(.*?)\}", s, re.S)
    if not m:
        return False
    entries = re.findall(r'"([^"]+)"\s*:\s*\((.*?)\)', m.group(1), re.S)
    d = {fid: " ".join(val.split()) for fid, val in entries}
    for fid, it in fixes.items():
        d[fid] = '%.2f, %.2f, "%s"' % (it[0], it[1], it[2])
    body = "".join('    "%s": (%s),\n' % (fid, val) for fid, val in d.items())
    s = s[:m.start()] + "LABEL_FIX = {\n" + body + "}" + s[m.end():]
    p.write_text(s, encoding="utf-8")
    return True


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    write = "-n" not in sys.argv[1:]
    slugs = [s for s in ALL_SLUGS if not args or any(a in s for a in args)]
    total = 0
    for slug in slugs:
        f, mod = load(slug)
        routes = {i: f.PS(fl["pts"]) for i, fl in enumerate(f.flows)}
        segs = [(i, routes[i][k], routes[i][k + 1])
                for i in range(len(f.flows)) for k in range(len(routes[i]) - 1)]
        for i, fl in enumerate(f.flows):
            fl["pts2"] = routes[i]
        fixes, rows = {}, []
        for i, fl in enumerate(f.flows):
            lx, ly = fl["lpos"]
            own, oth = score(segs, i, (lx, ly))
            if oth >= own + 0.25 and own <= 1.00:
                continue                     # 这一条本来就清楚
            best, near = search(f, segs, i, own, oth)
            if best is None and near is None:
                rows.append((fl["fid"], own, oth, None, "沿途没有不压框的位置"))
                continue
            gain, margin, _, px, py, anchor, own2, oth2 = best if best else (0, -9, 0, 0, 0, 0, 9, 9)
            if margin >= max(0.18, oth - own + 0.05):
                fixes[fl["fid"]] = (px, py, anchor)
                rows.append((fl["fid"], own, oth, (px, py, anchor, own2, oth2, margin), ""))
                fl["lpos"], fl["anchor"] = (px, py), anchor
            elif near is not None and near[0] < own - 0.25:
                # 没有干净位置：退而求"贴着自己那条线"，别让它飘在半空
                own2, oth2, px, py, anchor = near
                if abs(px - fl["lpos"][0]) + abs(py - fl["lpos"][1]) > 0.05:
                    fixes[fl["fid"]] = (px, py, anchor)
                rows.append((fl["fid"], own, oth, (px, py, anchor, own2, oth2, oth2 - own2),
                             "无干净位置，改放本线 %.2f 处（别线 %.2f）" % (own2, oth2)))
                fl["lpos"], fl["anchor"] = (px, py), anchor
            else:
                rows.append((fl["fid"], own, oth,
                             (px, py, anchor, own2, oth2, margin),
                             "最好只到（本线 %.2f 别线 %.2f），不够" % (own2, oth2)))
        if not rows:
            continue
        total += len(rows)
        print("== %-6s %d 条需要动" % (slug, len(rows)))
        for fid, own, oth, got, why in rows:
            if got and not why:
                px, py, anchor, own2, oth2, margin = got
                print('   %-18s 现在 本线 %.2f 别线 %.2f  →  (%.2f, %.2f, "%s")  本线 %.2f 别线 %.2f'
                      % (fid, own, oth, px, py, anchor, own2, oth2))
            else:
                print("   %-18s 现在 本线 %.2f 别线 %.2f  →  %s（只能改线或缩名字）"
                      % (fid, own, oth, why or "找不到更好的位置"))
        if write and fixes:
            if patch_script(slug, fixes):
                print("   已写回 %s.py 的 LABEL_FIX（%d 条）" % (slug, len(fixes)))
            else:
                print("   ！%s.py 里没有 LABEL_FIX 字典，需手工加" % slug)
    print("\n合计 %d 条归属不清的流名" % total)


if __name__ == "__main__":
    main()
