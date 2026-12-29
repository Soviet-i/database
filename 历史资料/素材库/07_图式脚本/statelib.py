# -*- coding: utf-8 -*-
"""状态迁移图绘制内核：与流程图共用配色与字号。

坐标 mm，字号 pt，y 轴向下。
状态位置用 (row, col) 网格给出，行高/列宽按内容自动撑开。
"""
from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle
from matplotlib.textpath import TextPath

INK = "#22303C"
BOX_FILL = "#EAF2FB"
BOX_LINE = "#1F4E79"
NOTE_FILL = "#FFF2CC"
NOTE_LINE = "#BF8F00"
EDGE = "#44607A"
EDGE_LABEL = "#9A6400"

FS_STATE = 9.6
FS_EDGE = 8.6
LH = 1.40
PAD_X = 3.2
PAD_Y = 2.0
WRAP = 40.0
GUT_X = 18.0
GUT_Y = 14.0
MARGIN = 6.0
LW_BOX = 0.9
LW_EDGE = 0.9
HEAD_R = 2.05
HEAD_W = 1.3
RADIUS = 2.2
CN_FONT = "Microsoft YaHei"

_FPS: dict = {}


def _fp(fs):
    if fs not in _FPS:
        _FPS[fs] = FontProperties(family=CN_FONT, size=fs)
    return _FPS[fs]


def text_w(s: str, fs: float) -> float:
    if not s:
        return 0.0
    try:
        tp = TextPath((0, 0), s, prop=_fp(fs))
        return abs(tp.get_extents().width) * 25.4 / 72.0
    except Exception:
        return sum(1.0 if ord(c) > 127 else 0.55 for c in s) * fs * 0.3528


NO_HEAD = "、。，；：？！）」』】》%,.;:?!)]}"


def wrap(s: str, maxw: float, fs: float) -> list:
    out = []
    for seg in s.split("\n"):
        if not seg:
            out.append("")
            continue
        cur = ""
        for ch in seg:
            trial = cur + ch
            if cur and text_w(trial, fs) > maxw:
                if ch in NO_HEAD:
                    out.append(cur + ch)
                    cur = ""
                    continue
                out.append(cur)
                cur = ch
            else:
                cur = trial
        if cur:
            out.append(cur)
    # 末行只剩一个字时并回上一行，避免"孤字行"
    if len(out) >= 2 and len(out[-1]) == 1 and len(out[-2]) > 2:
        out[-2] = out[-2] + out[-1]
        out.pop()
    return out


def seg_rect(p0, p1, r):
    """线段与矩形是否相交（Liang-Barsky，支持斜线）。"""
    xmin, ymin, xmax, ymax = r[0], r[1], r[2], r[3]
    if xmin > xmax or ymin > ymax:
        return False
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p0[0] - xmin), (dx, xmax - p0[0]),
                   (-dy, p0[1] - ymin), (dy, ymax - p0[1])):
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


class StateDiagram:
    def __init__(self):
        self.states = []
        self.edges = []
        self.notes = []

    # ------------------------------------------------------------ 内容
    def state(self, sid, text, row, col, kind="state", anchor=None):
        n = dict(id=sid, text=text, row=row, col=col, kind=kind, anchor=anchor)
        if kind == "state":
            n["lines"] = wrap(text, WRAP, FS_STATE)
            tw = max(text_w(x, FS_STATE) for x in n["lines"]) if n["lines"] else 0
            th = len(n["lines"]) * FS_STATE * LH * 0.3528
            n["w"], n["h"] = tw + 2 * PAD_X, th + 2 * PAD_Y
        elif kind == "initial":
            n["w"] = n["h"] = 5.0
        elif kind == "final":
            n["w"] = n["h"] = 6.8
        elif kind == "choice":
            n["w"] = n["h"] = 7.0
        self.states.append(n)
        return n

    def by(self, sid):
        for n in self.states:
            if n["id"] == sid:
                return n
        raise KeyError(sid)

    def edge(self, a, b, label="", a_side=None, b_side=None, mid=None,
             chan=None, chan_dx=None, label_side=None, b_dx=0.0):
        self.edges.append(dict(a=a, b=b, label=label, a_side=a_side,
                               b_side=b_side, mid=mid, chan=chan,
                               chan_dx=chan_dx, label_side=label_side,
                               b_dx=b_dx))

    def self_loop(self, a, label, side="right", dx=9.0, dy=6.0):
        self.edges.append(dict(a=a, b=a, label=label, kind="self",
                               a_side=side, dx=dx, dy=dy))

    def note(self, text, row, col, to=None, width=52.0):
        lines = wrap(text, width, FS_EDGE + 0.6)
        tw = max(text_w(x, FS_EDGE + 0.6) for x in lines)
        th = len(lines) * (FS_EDGE + 0.6) * LH * 0.3528
        self.notes.append(dict(text=lines, row=row, col=col, to=to,
                               w=tw + 7.0, h=th + 5.0))

    # ------------------------------------------------------------ 排布
    def layout(self):
        rows = sorted({n["row"] for n in self.states})
        cols = sorted({n["col"] for n in self.states})
        self._rh = {r: max([n["h"] for n in self.states if n["row"] == r] + [0])
                    for r in rows}
        self._cw = {c: max([n["w"] for n in self.states if n["col"] == c] + [0])
                    for c in cols}
        self._ry, y = {}, MARGIN
        for r in rows:
            self._ry[r] = y + self._rh[r] / 2
            y += self._rh[r] + GUT_Y
        self._cx, x = {}, MARGIN
        for c in cols:
            self._cx[c] = x + self._cw[c] / 2
            x += self._cw[c] + GUT_X
        self._width = x - GUT_X + MARGIN
        self._bottom = y - GUT_Y + MARGIN
        for n in self.states:
            n["cx"], n["cy"] = self._cx[n["col"]], self._ry[n["row"]]
        self._height = self._bottom
        for i, e in enumerate(self.edges):
            e["pts"] = self._path(e)
            e["_frac"] = 0.44 if i % 2 == 0 else 0.72

        # 内容范围（含回线、自环、备注），备注位置据此决定
        x0, x1 = 0.0, self._width
        for e in self.edges:
            if not e.get("label"):
                continue
            tw = max(text_w(ln, FS_EDGE) for ln in e["label"].split("\n"))
            if e.get("kind") == "self":
                a0 = self.by(e["a"])
                sgn = -1 if e["a_side"] == "left" else 1
                ex = a0["cx"] + sgn * (a0["w"] / 2 + e["dx"])
                if sgn < 0:
                    x0 = min(x0, ex - tw - 1.0)
                else:
                    x1 = max(x1, ex + tw + 1.0)
            elif e["a_side"] == e["b_side"] and e["a_side"] in ("left", "right"):
                mx = (e["pts"][0][0] + e["pts"][1][0]) / 2
                if e["a_side"] == "left":
                    x0 = min(x0, mx - tw / 2 - 1.5)
                else:
                    x1 = max(x1, mx + tw / 2 + 1.5)
            elif len(e["pts"]) >= 2 and e["a_side"] is None:
                (px0, _), (px1, _) = e["pts"][0], e["pts"][-1]
                mx = px0 + (px1 - px0) * 0.62
                x1 = max(x1, mx + 1.6 + tw)

        if self.notes:
            nx = x1 + 9.0
            prev_bottom = -1e9
            for nt in sorted(self.notes, key=lambda z: self._ry.get(z["row"], MARGIN)):
                nt["cx"] = nx + nt["w"] / 2
                yy = self._ry.get(nt["row"], MARGIN) if nt["row"] is not None else MARGIN
                yy = max(yy, prev_bottom + nt["h"] / 2 + 4.0)
                nt["cy"] = yy
                prev_bottom = yy + nt["h"] / 2
            x1 = nx + max(n["w"] for n in self.notes) + 3.0
        self._x0, self._x1 = x0, x1
        self._width = x1 - x0
        return self

    # ------------------------------------------------------------ 连线
    @staticmethod
    def _anchor(n, side):
        if side == "top":
            return n["cx"], n["cy"] - n["h"] / 2
        if side == "bottom":
            return n["cx"], n["cy"] + n["h"] / 2
        if side == "left":
            return n["cx"] - n["w"] / 2, n["cy"]
        return n["cx"] + n["w"] / 2, n["cy"]

    @staticmethod
    def _border(n, tx, ty):
        """从 n 的中心指向 (tx,ty) 的射线与 n 外框的交点。"""
        dx, dy = tx - n["cx"], ty - n["cy"]
        if abs(dx) < 1e-6 and abs(dy) < 1e-6:
            return n["cx"], n["cy"]
        hw, hh = n["w"] / 2, n["h"] / 2
        k = min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
        return n["cx"] + dx * k, n["cy"] + dy * k

    def _path(self, e):
        a, b = self.by(e["a"]), self.by(e["b"])
        if e["a_side"] is None and e["b_side"] is None and e.get("kind") != "self":
            p0 = self._border(a, b["cx"], b["cy"])
            p1 = self._border(b, a["cx"], a["cy"])
            e["_mid"] = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
            return [p0, p1]
        if e.get("kind") == "self":
            # 自环：从侧边出、绕到框顶上方、再落回顶边（避开顶边中点的入箭头）
            sgn = -1 if e["a_side"] == "left" else 1
            y0 = a["cy"] - a["h"] / 2
            ax = a["cx"] + sgn * a["w"] / 2
            ex = ax + sgn * e["dx"]
            ty = y0 - e["dy"]
            ix = a["cx"] - a["w"] / 2 + 4.2
            return [(ax, a["cy"]), (ex, a["cy"]), (ex, ty), (ix, ty), (ix, y0)]
        ax, ay = self._anchor(a, e["a_side"])
        bx, by = self._anchor(b, e["b_side"])
        bx += e.get("b_dx", 0.0)
        if e.get("b_dx") and b["kind"] in ("final", "initial") \
                and e["b_side"] in ("top", "bottom"):
            # 圆节点：按真实圆周落点，别用外接矩形的角
            r, dx = b["w"] / 2, min(abs(e["b_dx"]), b["w"] / 2 - 0.2)
            dy = math.sqrt(max(r * r - dx * dx, 0.0))
            by = b["cy"] - dy if e["b_side"] == "top" else b["cy"] + dy
        sa, sb = e["a_side"], e["b_side"]

        if sa in ("left", "right") and sb in ("left", "right"):
            if abs(ay - by) < 0.3:
                return [(ax, ay), (bx, by)]
            c = e["chan"]
            if c is None:
                d = e["chan_dx"] if e.get("chan_dx") else 7.0
                c = (max(ax, bx) + d) if sa == "right" else (min(ax, bx) - d)
            return [(ax, ay), (c, ay), (c, by), (bx, by)]
        if sa in ("top", "bottom") and sb in ("top", "bottom"):
            if abs(ax - bx) < 0.3 and abs(ay - by) > 1:
                return [(ax, ay), (bx, by)]
            if e["mid"] is not None:
                m = e["mid"](a, b) if callable(e["mid"]) else e["mid"]
            elif sa == "top":
                m = min(ay, by) - 7.0
            else:
                m = max(ay, by) + 7.0
            return [(ax, ay), (ax, m), (bx, m), (bx, by)]
        if sa in ("top", "bottom"):
            return [(ax, ay), (ax, by), (bx, by)]
        return [(ax, ay), (bx, ay), (bx, by)]

    # ------------------------------------------------------------ 绘制
    def draw(self, stem):
        self.layout()
        fig = plt.figure(figsize=((self._x1 - self._x0) / 25.4, self._height / 25.4))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(self._x0, self._x1)
        ax.set_ylim(self._height, 0)
        ax.axis("off")

        for nt in self.notes:                              # 备注与引线
            x0, y0 = nt["cx"] - nt["w"] / 2, nt["cy"] - nt["h"] / 2
            f = 5.0
            ax.add_patch(Polygon([(x0, y0), (x0 + nt["w"] - f, y0),
                                  (x0 + nt["w"], y0 + f), (x0 + nt["w"], y0 + nt["h"]),
                                  (x0, y0 + nt["h"])], closed=True,
                                 facecolor=NOTE_FILL, edgecolor=NOTE_LINE,
                                 linewidth=0.7, zorder=3))
            ax.plot([x0 + nt["w"] - f, x0 + nt["w"] - f, x0 + nt["w"]],
                    [y0, y0 + f, y0 + f], color=NOTE_LINE, linewidth=0.7, zorder=4)
            yy = y0 + 2.6
            for ln in nt["text"]:
                ax.text(x0 + 3.2, yy, ln, ha="left", va="top", fontsize=FS_EDGE + 0.6,
                        color=INK, zorder=4, fontproperties=_fp(FS_EDGE + 0.6))
                yy += (FS_EDGE + 0.6) * LH * 0.3528
            if nt["to"]:
                t = self.by(nt["to"])
                # 引线直指状态框右边缘中点（短直线，不贴任何迁移线）
                p1 = (t["cx"] + t["w"] / 2 + 0.6, t["cy"] - t["h"] * 0.42)
                ax.plot([x0, p1[0]], [nt["cy"], p1[1]], color=NOTE_LINE,
                        linewidth=0.7, linestyle=(0, (2.2, 1.8)), zorder=2)

        for e in self.edges:
            pts = e["pts"]
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=EDGE,
                    linewidth=LW_EDGE, solid_capstyle="round",
                    solid_joinstyle="round", zorder=2)
            self._head(ax, pts[-2], pts[-1])
        self._placed = []
        for e in self.edges:
            if e["label"]:
                self._label(ax, e)
        for n in self.states:
            self._node(ax, n)

        # 画完再按实际内容（含文字、折线、备注）收紧画布，避免被裁
        fig.canvas.draw()
        r = fig.canvas.get_renderer()
        inv = ax.transData.inverted()
        x0, x1 = self._x0, self._x1
        y0, y1 = 0.0, self._height
        for n in self.states:
            x0 = min(x0, n["cx"] - n["w"] / 2)
            x1 = max(x1, n["cx"] + n["w"] / 2)
            y0 = min(y0, n["cy"] - n["h"] / 2)
            y1 = max(y1, n["cy"] + n["h"] / 2)
        for nt in self.notes:
            x0 = min(x0, nt["cx"] - nt["w"] / 2)
            x1 = max(x1, nt["cx"] + nt["w"] / 2)
            y0 = min(y0, nt["cy"] - nt["h"] / 2)
            y1 = max(y1, nt["cy"] + nt["h"] / 2)
        for e in self.edges:
            for (px, py) in e["pts"]:
                x0, x1 = min(x0, px), max(x1, px)
                y0, y1 = min(y0, py), max(y1, py)
        for t in ax.texts:
            bb = t.get_window_extent(r)
            (ax0, ay0) = inv.transform((bb.x0, bb.y0))
            (ax1, ay1) = inv.transform((bb.x1, bb.y1))
            x0, x1 = min(x0, ax0, ax1), max(x1, ax0, ax1)
            y0, y1 = min(y0, ay0, ay1), max(y1, ay0, ay1)
        for ln in ax.lines:
            for (px, py) in ln.get_xydata():
                x0, x1 = min(x0, px), max(x1, px)
                y0, y1 = min(y0, py), max(y1, py)
        pad = 1.6
        x0, x1, y0, y1 = x0 - pad, x1 + pad, y0 - pad, y1 + pad
        ax.set_xlim(x0, x1)
        ax.set_ylim(y1, y0)
        fig.set_size_inches((x1 - x0) / 25.4, (y1 - y0) / 25.4)
        self._x0, self._x1 = x0, x1
        self._height = y1 - y0
        fig.savefig(stem + ".png", dpi=300, facecolor="white")
        fig.savefig(stem + ".svg", facecolor="white")
        plt.close(fig)
        return x1 - x0, y1 - y0

    def _node(self, ax, n):
        k, cx, cy = n["kind"], n["cx"], n["cy"]
        if k == "state":
            ax.add_patch(FancyBboxPatch((cx - n["w"] / 2 + RADIUS, cy - n["h"] / 2 + RADIUS),
                                        n["w"] - 2 * RADIUS, n["h"] - 2 * RADIUS,
                                        boxstyle="round,pad=%f,rounding_size=%f"
                                                 % (RADIUS, RADIUS),
                                        facecolor=BOX_FILL, edgecolor=BOX_LINE,
                                        linewidth=LW_BOX, zorder=3))
            lines = n["lines"]
            lh = FS_STATE * LH * 0.3528
            y = cy - (len(lines) - 1) * lh / 2
            for ln in lines:
                ax.text(cx, y, ln, ha="center", va="center", fontsize=FS_STATE,
                        color=INK, zorder=4, fontproperties=_fp(FS_STATE))
                y += lh
        elif k == "initial":
            ax.add_patch(Circle((cx, cy), n["w"] / 2, facecolor="#22303C",
                                edgecolor="#22303C", zorder=3))
        elif k == "final":
            ax.add_patch(Circle((cx, cy), n["w"] / 2, facecolor="white",
                                edgecolor="#22303C", linewidth=1.15, zorder=3))
            ax.add_patch(Circle((cx, cy), n["w"] / 2 - 1.5, facecolor="#22303C",
                                edgecolor="#22303C", zorder=3))
        else:
            w, h = n["w"] / 2, n["h"] / 2
            ax.add_patch(Polygon([(cx, cy - h), (cx + w, cy), (cx, cy + h), (cx - w, cy)],
                                 closed=True, facecolor=NOTE_FILL, edgecolor=NOTE_LINE,
                                 linewidth=0.8, zorder=3))

    def _head(self, ax, p0, p1):
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        bx, by = p1[0] - HEAD_R * math.cos(ang), p1[1] - HEAD_R * math.sin(ang)
        nx, ny = -math.sin(ang), math.cos(ang)
        ax.add_patch(Polygon([(p1[0], p1[1]),
                              (bx + nx * HEAD_W / 2, by + ny * HEAD_W / 2),
                              (bx - nx * HEAD_W / 2, by - ny * HEAD_W / 2)],
                             closed=True, facecolor=EDGE, edgecolor=EDGE, zorder=3))

    def _clamp(self, x, y, tw, ha):
        lo, hi = getattr(self, "_x0", 0) + 1.5, getattr(self, "_x1", self._width) - 1.5
        if ha == "center":
            x = min(max(x, lo + tw / 2), hi - tw / 2)
        elif ha == "left":
            if x + tw > hi:
                x = max(lo, hi - tw)
        else:
            if x - tw < lo:
                x = lo + tw
        return x, y

    def _label(self, ax, e):
        tw = max(text_w(ln, FS_EDGE) for ln in e["label"].split("\n"))
        th = len(e["label"].split("\n")) * FS_EDGE * 1.25 * 0.3528
        placed = self._placed
        bad = [dict(x0=n["cx"] - n["w"] / 2, x1=n["cx"] + n["w"] / 2,
                    y0=n["cy"] - n["h"] / 2, y1=n["cy"] + n["h"] / 2)
               for n in self.states]
        for nt in self.notes:
            bad.append(dict(x0=nt["cx"] - nt["w"] / 2, x1=nt["cx"] + nt["w"] / 2,
                            y0=nt["cy"] - nt["h"] / 2, y1=nt["cy"] + nt["h"] / 2))
        segs = []
        for ee in self.edges:
            pts2 = ee["pts"]
            for i in range(len(pts2) - 1):
                segs.append((pts2[i], pts2[i + 1]))

        def fits(x, y, ha):
            if ha == "left":
                r = (x, y - th / 2, x + tw, y + th / 2)
            elif ha == "right":
                r = (x - tw, y - th / 2, x, y + th / 2)
            else:
                r = (x - tw / 2, y - th / 2, x + tw / 2, y + th / 2)
            for q in bad + placed:
                if r[0] < q["x1"] + 3.2 and r[2] > q["x0"] - 3.2 \
                        and r[1] < q["y1"] + 1.2 and r[3] > q["y0"] - 1.2:
                    return None
            for (p0, p1) in segs:
                if seg_rect((p0[0], p0[1]), (p1[0], p1[1]), r):
                    return None
            return r

        if e.get("kind") == "self":
            a0 = self.by(e["a"])
            sgn = -1 if e["a_side"] == "left" else 1
            x = a0["cx"] + sgn * (a0["w"] / 2 + e["dx"] + 1.5)
            y = a0["cy"] - a0["h"] / 2 - e["dy"] / 2
            r = fits(x, y, "right" if sgn < 0 else "left")
            if r:
                placed.append(dict(x0=r[0], x1=r[2], y0=r[1], y1=r[3]))
            t = ax.text(x, y, e["label"], ha="right" if sgn < 0 else "left",
                        va="center", fontsize=FS_EDGE, color=EDGE_LABEL, zorder=5,
                        fontproperties=_fp(FS_EDGE))
            t.set_path_effects([pe.withStroke(linewidth=2.4, foreground="white")])
            return

        pts = e["pts"]
        best, blen = 0, -1
        for i in range(len(pts) - 1):
            ln = abs(pts[i + 1][0] - pts[i][0]) + abs(pts[i + 1][1] - pts[i][1])
            if ln > blen:
                best, blen = i, ln
        p0, p1 = pts[best], pts[best + 1]
        vert = abs(p1[0] - p0[0]) < 0.3
        side = e.get("label_side")

        cands = []
        for off in (3.2, 6.0, 9.4, 12.6, 16.0):
            for f in (0.46, 0.66, 0.28, 0.82, 0.55):
                mx = p0[0] + (p1[0] - p0[0]) * f
                my = p0[1] + (p1[1] - p0[1]) * f
                if vert:
                    for dy in (0.0, -5.0, 5.0, -9.5, 9.5):
                        cands.append((mx + off, my + dy, "left"))
                        cands.append((mx - off, my + dy, "right"))
                else:
                    for dx in (0.0, -7.0, 7.0):
                        cands.append((mx + dx, my - off * 0.9, "center"))
                        cands.append((mx + dx, my + off * 0.9, "center"))
        pick = None
        for (x, y, ha) in cands:
            r = fits(x, y, ha)
            if r:
                pick = (x, y, ha, r)
                break
        if pick is None:
            x, y, ha = cands[0]
            pick = (x, y, ha, None)
        placed.append(dict(x0=pick[3][0], x1=pick[3][2], y0=pick[3][1],
                           y1=pick[3][3])) if pick[3] else None
        t = ax.text(pick[0], pick[1], e["label"], ha=pick[2], va="center",
                    fontsize=FS_EDGE, color=EDGE_LABEL, zorder=5,
                    fontproperties=_fp(FS_EDGE))
        t.set_path_effects([pe.withStroke(linewidth=2.4, foreground="white")])
