# -*- coding: utf-8 -*-
"""设计说明书配图公共画布：毫米坐标，y 轴向下，出图时自动收紧画布。

所有图共用同一套版式（与 `07_图式脚本` 同族）：深蓝框线、浅蓝填充、橙黄强调、
Microsoft YaHei、300 dpi PNG + SVG、图内不写标题与图例。

用法：
    c = Canvas()
    c.box(0, 0, 40, 12, "表示层")
    c.arrow([(40, 6), (60, 6)], label="HTTPS 443")
    c.save("图3-1_xxx")
"""
from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle
from matplotlib.textpath import TextPath

# ---------------------------------------------------------------- 配色
INK = "#22303C"          # 正文
LINE = "#1F4E79"         # 主框线
FILL = "#EAF2FB"         # 主填充
SOFT = "#F3F7FC"         # 次级填充
HILINE = "#BF8F00"       # 强调线（橙黄）
HIFILL = "#FFF2CC"       # 强调填充
EDGE = "#44607A"         # 连线
LBL = "#9A6400"          # 连线标签
MUTE = "#6B7783"         # 弱化文字
GREEN = "#1E6F50"        # 数据/存储
GREENF = "#E7F2EC"
RED = "#A03A2E"          # 失败/回滚
REDF = "#FBECE9"
WARN = "#8A5A00"
GREY = "#8C99A6"

FONT_CN = "Microsoft YaHei"
FONT_MONO = "Consolas"

FS = 9.6                 # 正文
FS_S = 8.4               # 次级
FS_T = 6.8               # 角标
LH = 1.38
LW = 0.85                # 轮廓
LW_E = 0.9               # 连线
HEAD_L = 1.8             # 箭头长
HEAD_W = 1.25            # 箭头宽


def _prop(fs, bold=False, mono=False):
    fam = FONT_MONO if mono else FONT_CN
    return FontProperties(family=fam, size=fs, weight="bold" if bold else "normal")


def text_w(s: str, fs: float = FS, bold: bool = False, mono: bool = False) -> float:
    """单行文字宽度（mm）。"""
    if not s:
        return 0.0
    try:
        tp = TextPath((0, 0), s, prop=_prop(fs, bold, mono))
        return abs(tp.get_extents().width) * 25.4 / 72.0
    except Exception:
        return sum(1.0 if ord(ch) > 127 else 0.56 for ch in s) * fs * 0.3528


NO_HEAD = "。，、；：？！）〕】》”’,.;:?!)]}"
NO_TAIL = "（〔【《“‘([{"


def wrap(s: str, maxw: float, fs: float = FS, bold: bool = False,
         mono: bool = False) -> list:
    """按宽度折行：英文按词、中文按字，标点不落行首、左括号不留行尾。"""
    out = []
    for seg in str(s).split("\n"):
        if not seg:
            out.append("")
            continue
        cur = ""
        for ch in seg:
            if cur and text_w(cur + ch, fs, bold, mono) > maxw:
                if ch in NO_HEAD:
                    out.append(cur + ch)
                    cur = ""
                    continue
                cut = len(cur)
                if cur and cur[-1] in NO_TAIL:
                    cut -= 1
                out.append(cur[:cut])
                cur = cur[cut:] + ch
            else:
                cur += ch
        if cur:
            out.append(cur)
    # 段内过短的尾行并回上一行
    i = 1
    while i < len(out):
        if 0 < len(out[i]) <= 2 and len(out[i - 1]) >= 4:
            out[i - 1] += out[i]
            out.pop(i)
            continue
        i += 1
    return out


def text_h(n: int, fs: float) -> float:
    return n * fs * LH * 0.3528


class Canvas:
    """毫米坐标系（y 向下）的绘图画布，save 时按内容收紧。"""

    def __init__(self):
        self._ops = []
        self._x0 = self._y0 = 1e9
        self._x1 = self._y1 = -1e9

    # ------------------------------------------------------------ 内部
    def _grow(self, x0, y0, x1, y1):
        self._x0 = min(self._x0, x0)
        self._y0 = min(self._y0, y0)
        self._x1 = max(self._x1, x1)
        self._y1 = max(self._y1, y1)

    def _add(self, z, fn, bb):
        self._ops.append((z, fn))
        self._grow(*bb)

    def _lines(self, ax, x, y, lines, fs, color, ha="center", va="center",
               bold=False, mono=False, z=4, rot=0.0, halo=False):
        h = text_h(len(lines), fs)
        if va == "center":
            ty = y - h / 2 + fs * LH * 0.3528 / 2
        elif va == "top":
            ty = y + fs * LH * 0.3528 / 2
        else:
            ty = y - h + fs * LH * 0.3528 / 2
        for i, ln in enumerate(lines):
            t = ax.text(x, ty + i * fs * LH * 0.3528, ln, ha=ha, va="center",
                        fontsize=fs, color=color, zorder=z,
                        fontproperties=_prop(fs, bold, mono),
                        rotation=rot, rotation_mode="anchor" if rot else None)
            if halo:
                t.set_path_effects([pe.withStroke(linewidth=2.4, foreground="white")])
        return h

    def _head(self, ax, p0, p1, color=EDGE, z=3):
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        bx, by = p1[0] - HEAD_L * math.cos(ang), p1[1] - HEAD_L * math.sin(ang)
        nx, ny = -math.sin(ang), math.cos(ang)
        ax.add_patch(Polygon([(p1[0], p1[1]),
                              (bx + nx * HEAD_W / 2, by + ny * HEAD_W / 2),
                              (bx - nx * HEAD_W / 2, by - ny * HEAD_W / 2)],
                             closed=True, facecolor=color, edgecolor=color,
                             linewidth=0.2, zorder=z))

    # ------------------------------------------------------------ 基本图元
    def rect(self, x, y, w, h, fill="none", edge=LINE, lw=LW, r=0.0,
             dash=None, z=2, alpha=1.0):
        def fn(ax):
            if r > 0:
                p = FancyBboxPatch((x + r, y + r), max(w - 2 * r, 0.1),
                                   max(h - 2 * r, 0.1),
                                   boxstyle="round,pad=%f,rounding_size=%f" % (r, r),
                                   facecolor=fill, edgecolor=edge, linewidth=lw,
                                   linestyle=dash or "solid", zorder=z, alpha=alpha)
            else:
                p = Rectangle((x, y), w, h, facecolor=fill, edgecolor=edge,
                              linewidth=lw, linestyle=dash or "solid", zorder=z,
                              alpha=alpha, joinstyle="miter")
            ax.add_patch(p)
        self._add(z, fn, (x, y, x + w, y + h))

    def text(self, x, y, s, fs=FS, color=INK, ha="left", va="center",
             bold=False, mono=False, rot=0.0, z=5, halo=False, maxw=None):
        lines = wrap(s, maxw, fs, bold, mono) if maxw else str(s).split("\n")
        wmax = max(text_w(l, fs, bold, mono) for l in lines)
        h = text_h(len(lines), fs)
        if ha == "center":
            bx0, bx1 = x - wmax / 2, x + wmax / 2
        elif ha == "right":
            bx0, bx1 = x - wmax, x
        else:
            bx0, bx1 = x, x + wmax
        if va == "center":
            by0, by1 = y - h / 2, y + h / 2
        elif va == "top":
            by0, by1 = y, y + h
        else:
            by0, by1 = y - h, y
        if rot:
            cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
            r = math.radians(rot)
            # 旋转后的外接框
            hw = abs((bx1 - bx0) * math.cos(r)) / 2 + abs((by1 - by0) * math.sin(r)) / 2
            hh = abs((bx1 - bx0) * math.sin(r)) / 2 + abs((by1 - by0) * math.cos(r)) / 2
            bx0, bx1, by0, by1 = cx - hw, cx + hw, cy - hh, cy + hh
        self._add(z, lambda ax: self._lines(ax, x, y, lines, fs, color, ha, va,
                                            bold, mono, z, rot, halo),
                  (bx0, by0, bx1, by1))
        return lines

    def box(self, x, y, w, h, s="", fs=FS, fill=FILL, edge=LINE, lw=LW, r=0.0,
            bold=False, color=INK, z=3, dash=None, lh=1.0, sub="", fs_sub=FS_S,
            sub_color=MUTE, pad=2.0, align="center"):
        """矩形模块。s 为标题行（可含 \\n），sub 为副标题（小字）。"""
        self.rect(x, y, w, h, fill, edge, lw, r, dash, z)
        if not s and not sub:
            return
        tl = wrap(s, w - 2 * pad, fs, bold) if s else []
        sl = wrap(sub, w - 2 * pad, fs_sub) if sub else []
        hh = text_h(len(tl), fs) + (text_h(len(sl), fs_sub) + 0.9 if sl else 0)
        top = y + (h - hh) / 2
        cx = x + w / 2 if align == "center" else x + pad
        ax_ha = "center" if align == "center" else "left"
        if tl:
            self._add(z + 1, (lambda ax, _t=top: self._lines(
                ax, cx, _t, tl, fs, color, ax_ha, "top", bold, False, z + 1)),
                (x, y, x + w, y + h))
            top += text_h(len(tl), fs) + (0.9 if sl else 0)
        if sl:
            self._add(z + 1, (lambda ax, _t=top: self._lines(
                ax, cx, _t, sl, fs_sub, sub_color, ax_ha, "top", False, False, z + 1)),
                (x, y, x + w, y + h))

    def line(self, pts, color=EDGE, lw=LW_E, dash=None, z=2, arrow=False,
             head_color=None, both=False, cap="butt"):
        pts = [(float(a), float(b)) for a, b in pts]

        def fn(ax):
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=color,
                    linewidth=lw, linestyle=dash or "solid",
                    solid_capstyle=cap, solid_joinstyle="miter", zorder=z)
            if arrow:
                self._head(ax, pts[-2], pts[-1], head_color or color, z)
            if both:
                self._head(ax, pts[1], pts[0], head_color or color, z)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self._add(z, fn, (min(xs), min(ys), max(xs), max(ys)))

    def arrow(self, pts, label="", fs=FS_S, color=EDGE, lw=LW_E, dash=None,
              lpos=0.5, loff=(0.0, -1.5), ha="center", z=2, label_color=LBL,
              both=False, halo=True):
        self.line(pts, color, lw, dash, z, True, both=both)
        if label:
            x, y = _along(pts, lpos)
            self.text(x + loff[0], y + loff[1], label, fs, label_color, ha=ha,
                      z=z + 3, halo=halo)

    def bracket(self, x, y0, y1, label="", side="right", color=LINE, lw=1.0,
                arm=1.6, fs=FS_S, gap=0.9, z=4):
        """竖直括线：两端带横臂，label 竖排在括线外侧。"""
        dx = 1 if side == "right" else -1
        pts = [(x + dx * arm, y0), (x, y0), (x, y1), (x + dx * arm, y1)]
        self.line(pts, color, lw, None, z)
        if label:
            self.text(x + dx * (gap + fs * 0.9 * 0.3528), (y0 + y1) / 2, label,
                      fs, MUTE, ha="center", va="center", rot=90, z=z + 1)

    def frame(self, x, y, w, h, tag="", color=LINE, fill=None, lw=LW,
              dash=None, r=2.4, z=1, tag_color=None, alpha=0.55):
        """事务框：双线圆角框 + 左上角标（BPMN 事务子流程的画法）。"""
        if fill:
            self.rect(x, y, w, h, fill, "none", 0, r, None, z, alpha)
        self.rect(x, y, w, h, "none", color, lw, r, dash, z + 1)
        self.rect(x + 0.9, y + 0.9, w - 1.8, h - 1.8, "none", color, lw * 0.55,
                  max(r - 0.9, 1.2), dash, z + 1)
        if tag:
            tw = text_w(tag, FS_T, True) + 2.4
            self.rect(x + 1.6, y + 1.6, tw, 4.0, tag_color or color, "none", 0,
                     0.9, None, z + 2)
            self.text(x + 1.6 + tw / 2, y + 3.6, tag, FS_T, "white", "center",
                      "center", True, z=z + 3)

    def note(self, x, y, w, s, fs=FS_S, color=MUTE, fold=2.6, z=4, fill="#FFFFFF",
             dash=(0, (2.2, 1.6)), align="left", lw=0.7):
        """折角便签（UML note）：高度按文字自动算。"""
        lines = wrap(s, w - 5.0, fs)
        h = text_h(len(lines), fs) + 3.0
        def fn(ax):
            ax.add_patch(Polygon([(x, y), (x + w - fold, y), (x + w, y + fold),
                                  (x + w, y + h), (x, y + h)], closed=True,
                                 facecolor=fill, edgecolor=color, linewidth=lw,
                                 linestyle=dash, zorder=z, joinstyle="miter"))
            ax.plot([x + w - fold, x + w - fold, x + w],
                    [y, y + fold, y + fold], color=color, linewidth=lw * 0.8,
                    linestyle=dash, zorder=z + 1)
            self._lines(ax, x + 2.4, y + 1.6, lines, fs, INK, "left", "top",
                        False, False, z + 1)
        self._add(z, fn, (x, y, x + w, y + h))
        return h

    def node3d(self, x, y, w, h, title, sub="", d=2.4, fill=SOFT, edge=LINE,
               fs=FS, fs_sub=FS_S, bold=True, z=2, title_color=INK):
        """UML 部署节点：带厚度的立体框。"""
        def fn(ax):
            ax.add_patch(Polygon([(x, y), (x + d, y - d), (x + w + d, y - d),
                                  (x + w, y)], closed=True, facecolor="#FFFFFF",
                                 edgecolor=edge, linewidth=LW * 0.9, zorder=z,
                                 joinstyle="miter"))
            ax.add_patch(Polygon([(x + w, y), (x + w + d, y - d),
                                  (x + w + d, y + h - d), (x + w, y + h)],
                                 closed=True, facecolor="#DCE7F3", edgecolor=edge,
                                 linewidth=LW * 0.9, zorder=z, joinstyle="miter"))
            ax.add_patch(Rectangle((x, y), w, h, facecolor=fill, edgecolor=edge,
                                   linewidth=LW_E, zorder=z + 1))
            tl = wrap(title, w - 3.4, fs, bold)
            sl = wrap(sub, w - 3.4, fs_sub) if sub else []
            hh = text_h(len(tl), fs) + (text_h(len(sl), fs_sub) + 0.8 if sl else 0)
            top = y + max((h - hh) / 2, 1.6)
            self._lines(ax, x + 1.8, top, tl, fs, title_color, "left", "top",
                        bold, False, z + 2)
            if sl:
                self._lines(ax, x + 1.8, top + text_h(len(tl), fs) + 0.8, sl,
                            fs_sub, MUTE, "left", "top", False, False, z + 2)
        self._add(z + 1, fn, (x, y - d, x + w + d, y + h))
        return h

    def badge(self, x, y, r, s, fill=RED, color="white", fs=FS_T, z=6):
        def fn(ax):
            ax.add_patch(Circle((x, y), r, facecolor=fill, edgecolor="white",
                                linewidth=0.6, zorder=z))
            t = ax.text(x, y - 0.1, s, ha="center", va="center", fontsize=fs,
                        color=color, zorder=z + 1,
                        fontproperties=_prop(fs, True))
        self._add(z, fn, (x - r, y - r, x + r, y + r))

    def cross_marker(self, x, y, r=2.1, color=RED, z=6):
        """取消边界事件记号：圆圈内一个叉（BPMN cancel boundary event）。"""
        def fn(ax):
            ax.add_patch(Circle((x, y), r, facecolor="white", edgecolor=color,
                                linewidth=1.0, zorder=z))
            k = r * 0.52
            ax.plot([x - k, x + k], [y - k, y + k], color=color, linewidth=1.1,
                    solid_capstyle="round", zorder=z + 1)
            ax.plot([x - k, x + k], [y + k, y - k], color=color, linewidth=1.1,
                    solid_capstyle="round", zorder=z + 1)
        self._add(z, fn, (x - r, y - r, x + r, y + r))

    def triangle(self, x, y, w, h, fill=HIFILL, edge=HILINE, lw=LW, z=4,
                 up=True, text=""):
        def fn(ax):
            pts = [(x, y + h), (x + w / 2, y), (x + w, y + h)] if up else \
                  [(x, y), (x + w / 2, y + h), (x + w, y)]
            ax.add_patch(Polygon(pts, closed=True, facecolor=fill, edgecolor=edge,
                                 linewidth=lw, zorder=z, joinstyle="miter"))
            if text:
                self._lines(ax, x + w / 2, y + h * 0.62, [text], FS_S, INK,
                            "center", "center", False, False, z + 1)
        self._add(z, fn, (x, y, x + w, y + h))

    def hband(self, x, y, w, h, name, fill=SOFT, edge=LINE, fs=FS, lw=LW,
              tag="", tag_w=17.0, r=1.6, z=2, name_color=INK):
        """分层带：左侧竖排在层名（分层架构图的层标签）。"""
        self.rect(x, y, w, h, fill, edge, lw, r, z=z)
        if tag:
            self.line([(x + tag_w, y + 2.0), (x + tag_w, y + h - 2.0)],
                      GREY, 0.5, (0, (2.0, 2.0)), z + 1)
        self.text(x + tag_w / 2, y + h / 2, name, fs, name_color, "center",
                  "center", True, rot=90 if len(name) > 4 else 0, z=z + 1)

    # ------------------------------------------------------------ 输出
    def save(self, stem, pad=1.8, dpi=300, svg=True):
        x0, y0, x1, y1 = self._x0 - pad, self._y0 - pad, self._x1 + pad, self._y1 + pad
        span, hgt = x1 - x0, y1 - y0
        fig = plt.figure(figsize=(span / 25.4, hgt / 25.4))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(x0, x1)
        ax.set_ylim(y1, y0)
        ax.axis("off")
        for _, fn in sorted(self._ops, key=lambda o: o[0]):
            fn(ax)
        fig.savefig(stem + ".png", dpi=dpi, facecolor="white")
        if svg:
            fig.savefig(stem + ".svg", facecolor="white")
        plt.close(fig)
        print("%-46s %5.1f x %5.1f mm  (%d x %d px)"
              % (stem.split("\\")[-1].split("/")[-1], span, hgt,
                 round(span / 25.4 * dpi), round(hgt / 25.4 * dpi)))
        return span, hgt


def _along(pts, t):
    """折线上按长度比例取点。"""
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(seg) or 1.0
    want = total * t
    acc = 0.0
    for i, ln in enumerate(seg):
        if acc + ln >= want or i == len(seg) - 1:
            k = (want - acc) / ln if ln else 0.0
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            return x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
        acc += ln
    return pts[-1]


def elbow(x0, y0, x1, y1, mode="hv", mid=None):
    """正交折线：mode hv = 先横后竖；vh = 先竖后横。"""
    if mode == "hv":
        mx = x1 if mid is None else mid
        return [(x0, y0), (mx, y0), (mx, y1), (x1, y1)]
    my = y1 if mid is None else mid
    return [(x0, y0), (x0, my), (x1, my), (x1, y1)]
