# -*- coding: utf-8 -*-
"""流程图绘制内核 v3：泳道 + 直角矩形动作 + 菱形判定 + 正交连线。

坐标 mm，字号 pt，y 轴向下。

body 元素：
    ("start",)                                开始（实心圆）
    ("act", "文字", 泳道号)                    动作（直角矩形）
    ("if", "条件？", [(标签, 支线), ...], 泳道号)     判定（菱形）
    ("cascade", [(条件, 失败支线), ...], 泳道号)     逐项校验，失败支线汇入汇合点
    ("repeat", body, "条件？", 泳道号, "继续标签")   前测循环
    ("cont", "接 图 4-xb", 泳道号)              分段衔接（虚线圆角框）
    ("end",) / ("kill",)                      结束
    ("end_side",)                             结束圆摆在上一个框右侧

排版：主线一列到底；判定后各支线并排（第 0 支在正干，其余右移一列），
汇合点排在所有支线结束之后，所以连线只会「向下 / 向右 / 向左上回」，
不会出现「向下穿过别的框」。

走线：每条线都是正交折线，终点必落在目标框锚点上；按候选模板枚举路径，
逐段校验「不压框（留 0.75mm 净空）」与「不与已有线共线重叠」，因此不会
出现两条线画在同一位置（重影箭头）或线穿过框体（看似断线）。找不到合法
路径时抛 FlowError，而不是悄悄画一条错的。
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

# ---------------------------------------------------------------- 配色
INK = "#22303C"
BOX_FILL = "#EAF2FB"
BOX_LINE = "#1F4E79"
DEC_FILL = "#FFF2CC"
DEC_LINE = "#BF8F00"
JOIN_FILL = "#FFFFFF"
LANE_LINE = "#1F4E79"
LANE_TEXT = "#1F4E79"
EDGE = "#44607A"
EDGE_LABEL = "#9A6400"

# ---------------------------------------------------------------- 字号与间距
FS_ACT = 10.0
FS_DEC = 9.8
FS_LANE = 11.0
FS_EDGE = 8.6

LH = 1.38
PAD_X = 2.2
PAD_Y = 1.8
WRAP_ACT = 46.0
WRAP_DEC = 34.0
DEC_K = 1.45
DEC_MIN_W = 21.0
DEC_MIN_H = 10.5

HEAD_H = 8.6
MARGIN = 4.0
LW_BOX = 0.85
LW_EDGE = 0.9
HEAD_R = 2.05
HEAD_W = 1.3
CLR = 0.75                 # 连线与框体的最小净空
SEP = 2.9                  # 两条平行连线的最小间距（低于此值会看成一条线）
CN_FONT = "Microsoft YaHei"

PMAX = 3                   # 每个泳道最多 4 列（正干 + 支线列 + 汇流列）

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
NO_TAIL = "（「『【《([{"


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
                if ch in NO_HEAD:                       # 标点挤在行末，略微超宽
                    out.append(cur + ch)
                    cur = ""
                    continue
                cut = len(cur)
                if cur and cur[-1] in NO_TAIL:          # 左括号不能收行
                    cut -= 1
                out.append(cur[:cut])
                cur = cur[cut:] + ch
            else:
                cur = trial
        if cur:
            out.append(cur)
    # 段内短行（≤2 字）并回上一行；跨段不并
    i = 0
    while i < len(out):
        if i > 0 and len(out[i]) <= 2 and len(out[i - 1]) >= 4 and out[i] != "":
            out[i - 1] = out[i - 1] + out[i]
            out.pop(i)
            continue
        i += 1
    return out


class FlowError(RuntimeError):
    pass


class Flow:
    def __init__(self, lanes, body, gut=12.0, pad=8.0, vgut=7.0,
                 wrap_act=WRAP_ACT, wrap_dec=WRAP_DEC, txns=None):
        self.lanes = list(lanes)
        self.GUT = float(gut)          # 同泳道内相邻列的间隙（竖直走线通道）
        self.PAD = float(pad)          # 泳道内边距（左侧走循环回线）
        self.VGUT = float(vgut)        # 行间距（水平走线通道）
        self.wrap_act = wrap_act
        self.wrap_dec = wrap_dec
        self.txns = list(txns or [])   # 事务框：cover 若干步骤，右侧注释栏写回滚点
        self.nodes = []
        self.edges = []
        self._seq(body, 0, 0, 0)

    # ------------------------------------------------------------ 节点 / 边
    def _add(self, kind, text, lane, row, panel):
        n = dict(kind=kind, text=text, lane=lane, row=row, panel=panel,
                 w=0.0, h=0.0, lines=[])
        if kind in ("act", "dec"):
            maxw = self.wrap_act if kind == "act" else self.wrap_dec
            fs = FS_ACT if kind == "act" else FS_DEC
            n["lines"] = wrap(text, maxw, fs)
            tw = max(text_w(x, fs) for x in n["lines"]) if n["lines"] else 0
            th = len(n["lines"]) * fs * LH * 0.3528
            if kind == "act":
                n["w"] = tw + 2 * PAD_X
                n["h"] = th + 2 * PAD_Y
            else:
                n["w"] = max(DEC_MIN_W, tw * DEC_K + 3)
                n["h"] = max(DEC_MIN_H, th * DEC_K + 3)
        elif kind == "cont":
            n["lines"] = [text]
            n["w"] = text_w(text, FS_DEC) + 9.0
            n["h"] = 8.0
        elif kind == "start":
            n["w"] = n["h"] = 4.4
        elif kind == "join":
            n["w"], n["h"] = 9.0, 6.0
        elif kind == "bus":
            n["w"], n["h"] = 1.0, 1.0
        else:
            n["w"] = n["h"] = 6.4
        self.nodes.append(n)
        return n

    def _edge(self, a, b, label="", ports=None, b_dx=0.0):
        if a is None or b is None:
            return None
        e = dict(a=a, b=b, label=label, ports=ports, b_dx=b_dx, pts=None)
        self.edges.append(e)
        return e

    # ------------------------------------------------------------ 排布
    def _seq(self, items, lane, row, panel):
        """返回 (入口节点, 出口[(节点, 标签)], 下一行, 下一泳道)。

        cascade 的失败支线用 "@fail" 标记挂起，在本段末尾建汇合点收拢，
        再作为本段的出口继续往下（因此失败支线不会插进正干）。
        """
        first = None
        exits = []
        fails = []
        tails = []
        deferred = []
        for it in items:
            if it[0] == "to_bus":
                deferred += [("@fail", a, lb) for (a, lb) in exits]
                exits = []
                continue
            if it[0] == "bus_here":
                if fails:
                    bus = self._make_bus(fails, row, panel)
                    exits = exits + [(bus, "")]
                    fails = []
                continue
            if it[0] == "end_side":
                n = self._add("end", "", lane, max(0, row - 1), min(panel + 1, PMAX))
                if exits:
                    self._edge(exits[0][0], n, ports=("right", "left"))
                exits = []
                continue
            f, ex, row, lane = self._elem(it, lane, row, panel)
            ex = list(ex)
            fails += [x for x in ex if x[0] == "@fail"]
            tails += [x for x in ex if x[0] == "@tail"]
            ex = [x for x in ex if x[0] not in ("@fail", "@tail")]
            if first is None:
                first = f
            else:
                for (a, lb) in exits:
                    self._edge(a, f, lb)
            exits = ex
        if fails:
            bus = self._make_bus(fails, row, panel)
            tails.append(("@tail", bus, ""))
        exits = exits + [(n, lb) for (_, n, lb) in tails] + deferred
        return first, exits, row, lane

    def _elem(self, it, lane, row, panel):
        kind = it[0]
        if kind in ("act", "dec", "cont"):
            l = it[2] if len(it) > 2 and isinstance(it[2], int) else lane
            n = self._add(kind, it[1], l, row, panel)
            return n, [(n, "")], row + 1, l

        if kind == "start":
            n = self._add("start", "", lane, row, panel)
            return n, [(n, "")], row + 1, lane

        if kind in ("end", "kill"):
            n = self._add("end", "", lane, row, panel)
            return n, [], row + 1, lane

        if kind == "if":
            cond, branches = it[1], it[2]
            l = it[3] if len(it) > 3 and isinstance(it[3], int) else lane
            d = self._add("dec", cond, l, row, panel)
            ends = [row + 1]
            exits = []

            lb0, bb0 = branches[0]
            if bb0:
                f, e2, r2, _ = self._seq(bb0, lane, row + 1, panel)
                self._edge(d, f, lb0, ports=("bottom", "top"))
                exits.extend(e2)
                ends.append(r2)
            else:
                exits.append((d, lb0))

            pn = min(panel + 1, PMAX)
            for lb, bb in branches[1:]:
                if not bb:
                    exits.append((d, lb))
                    continue
                f, e2, r2, _ = self._seq(bb, lane, row + 1, pn)
                if pn > panel:
                    self._edge(d, f, lb)["fork"] = True
                else:
                    self._edge(d, f, lb, ports=("bottom", "top"))
                exits.extend(e2)
                ends.append(r2)
            return d, exits, max(ends), l

        if kind == "cascade":
            checks = it[1]
            l = it[2] if len(it) > 2 and isinstance(it[2], int) else lane
            pn = min(panel + 1, PMAX)
            fails = []
            prev = None
            first = None
            for (cond, fail) in checks:
                d = self._add("dec", cond, l, row, panel)
                if first is None:
                    first = d
                if prev is not None:
                    self._edge(prev, d, "是", ports=("bottom", "top"))
                nxt = row + 1
                if fail:
                    f, e2, r2, _ = self._seq(fail, lane, row, pn)
                    self._edge(d, f, "否", ports=("right", "left"))
                    fails += [("@fail", a, lb) for (a, lb) in e2]
                    nxt = max(row + 1, r2)
                else:
                    fails.append(("@fail", d, "否"))
                prev = d
                row = nxt
            # 全部校验通过＝最后一张判断框的「是」继续向下，必须作为本段出口，
            # 否则后续主干节点没人指向（5-4a「按当前已选人数复核名额」、5-7「生成异动单」）。
            out = [("@fail", a, lb) for (_, a, lb) in fails]
            if prev is not None:
                out.append((prev, "是"))
            return first, out, row, l

        if kind == "repeat":
            bbody, cond = it[1], it[2]
            l = it[3] if len(it) > 3 and isinstance(it[3], int) else lane
            cont = it[4] if len(it) > 4 else "是"
            f, e2, r2, _ = self._seq(bbody, lane, row, panel)
            dp = self._add("dec", cond, l, r2, panel)
            keep = []
            for x in e2:
                if x[0] == "@fail":
                    keep.append(x)
                else:
                    self._edge(x[0], dp, x[1])
            self._edge(dp, f, cont, ports=("left", "left"))
            other = "否" if cont == "是" else "是"
            return f, [(dp, other)] + keep, r2 + 1, l

        raise ValueError("未知元素 " + str(kind))

    def _make_bus(self, fails, row, panel):
        r0 = min(a["row"] for (_, a, _) in fails)
        lanes_used = {}
        for (_, a, _) in fails:
            lanes_used[a["lane"]] = lanes_used.get(a["lane"], 0) + 1
        lane0 = max(lanes_used, key=lambda k: lanes_used[k])
        p0 = max(a["panel"] for (_, a, _) in fails if a["lane"] == lane0)
        bus = self._add("bus", "", lane0, r0, min(p0 + 1, PMAX))
        bus["row1"] = max(row - 1, max(a["row"] for (_, a, _) in fails))
        for (_, a, lb) in fails:
            pa = "right" if a["panel"] <= p0 else "left"
            self._edge(a, bus, lb, ports=(pa, "side"))
        return bus

    # ------------------------------------------------------------ 坐标
    def layout(self):
        rows = sorted({n["row"] for n in self.nodes})
        self._rowh = {r: max([n["h"] for n in self.nodes
                              if n["row"] == r and n["kind"] != "bus"] + [0])
                      for r in rows}
        ys, tops, bots = {}, {}, {}
        y = MARGIN * 0.5 + HEAD_H + 5.0
        for r in rows:
            h = self._rowh[r]
            tops[r], bots[r] = y, y + h
            ys[r] = y + h / 2
            y += h + self.VGUT
        self._ys, self._rowtop, self._rowbot = ys, tops, bots
        self._bottom = y - self.VGUT + MARGIN
        self._rows = rows

        self._colw = []
        for li in range(len(self.lanes)):
            cols = {}
            for n in self.nodes:
                if n["lane"] != li:
                    continue
                cols[n["panel"]] = max(cols.get(n["panel"], 0.0), n["w"])
            self._colw.append(cols)

        lane_x = []
        x = MARGIN
        for li in range(len(self.lanes)):
            cols = self._colw[li]
            nd = (max(cols) + 1) if cols else 1
            lefts, cx = [], x + self.PAD
            for c in range(nd):
                lefts.append(cx)
                cx += cols.get(c, 0.0) + self.GUT
            width = (cx - self.GUT - x) + self.PAD
            lane_x.append((x, x + width, lefts, cols, nd))
            x += width
        self._lane_x = lane_x
        self._width = x + MARGIN
        self._height = self._bottom + MARGIN * 0.5

        for n in self.nodes:
            x0, x1, lefts, cols, nd = lane_x[n["lane"]]
            d = min(n["panel"], nd - 1)
            n["cx"] = lefts[d] + cols.get(d, 0.0) / 2
            n["cy"] = ys[n["row"]]
            if n["kind"] == "bus":
                att = [e["a"]["cy"] for e in self.edges if e["b"] is n]
                lo = min(att) if att else n["cy"]
                hi = max(att) if att else n["cy"]
                n["cy"] = (lo + hi) / 2
                n["h"] = max(hi - lo, 2.0)
        for n in self.nodes:
            n["x0"], n["x1"] = n["cx"] - n["w"] / 2, n["cx"] + n["w"] / 2
            n["y0"], n["y1"] = n["cy"] - n["h"] / 2, n["cy"] + n["h"] / 2

        # 走线候选
        self._XC = [round(i * 2.0, 2) for i in range(int(self._width / 2.0) + 2)]
        yc = [MARGIN * 0.5]
        k = 1
        for r in rows:
            for j in range(1, k + 1):
                yc.append(round(bots[r] + self.VGUT * j / (k + 1), 2))
        yc.append(round(self._bottom, 2))
        self._YC = yc

        self._resv = set()
        for e in self.edges:
            if e["ports"] == ("left", "left"):
                self._resv.add((id(e["a"]), "left"))
                self._resv.add((id(e["b"]), "left"))
        for e in self.edges:
            if e.get("fork") and not e["ports"]:
                a, b = e["a"], e["b"]
                e["ports"] = ("right", "left") if b["cx"] > a["cx"] else ("left", "right")
            if e["ports"] == ("left", "left"):
                e["_loop"] = True
        return self

    # ------------------------------------------------------------ 事务框 / 回滚点
    NOTE_W = 48.0           # 右侧回滚注记宽度

    def _node_by_text(self, s):
        for n in self.nodes:
            if (n["text"] or "") == s:
                return n
        for n in self.nodes:
            if s and s in (n["text"] or ""):
                return n
        raise KeyError("事务框找不到步骤：" + str(s))

    def _txn_rect(self, t):
        """事务框覆盖的矩形：起止步骤所在的行区 + 涉及泳道的列宽。"""
        a = self._node_by_text(t["start"])
        b = self._node_by_text(t["end"])
        lo, hi = min(a["row"], b["row"]), max(a["row"], b["row"])
        lanes = set(range(min(a["lane"], b["lane"]), max(a["lane"], b["lane"]) + 1))
        sel = [n for n in self.nodes
               if n["kind"] != "bus" and lo <= n["row"] <= hi and n["lane"] in lanes]
        x0 = min(n["x0"] for n in sel) - 3.0
        x1 = max(n["x1"] for n in sel) + 3.0
        y0 = self._rowtop[lo] - 5.4
        y1 = self._rowbot[hi] + 3.2
        return x0, y0, x1, y1

    def _txn_bands(self, ax):
        for t in self.txns:
            x0, y0, x1, y1 = self._txn_rect(t)
            color = t.get("color", "#1F4E79")
            ax.add_patch(FancyBboxPatch(
                (x0 + 2.6, y0 + 2.6), x1 - x0 - 5.2, y1 - y0 - 5.2,
                boxstyle="round,pad=2.6,rounding_size=3.0",
                facecolor=t.get("fill", "#EAF2FB"), alpha=0.55,
                edgecolor=color, linewidth=0.8, linestyle=(0, (3.2, 2.4)),
                zorder=0.6))
            lab = t.get("label", "")
            if lab:
                ax.text(x1 - 2.6, y0 + 2.6, lab, ha="right", va="center",
                        fontsize=7.6, color=color, zorder=1.6,
                        fontproperties=_fp(7.6))

    def _txn_notes(self, ax):
        """回滚注记：贴在该步骤右侧，虚线引一条线，不编号、不加角标。"""
        if not self.txns:
            return
        x_note = self._width + 7.0
        fs = 7.6
        lh = fs * 1.45 * 0.3528
        for t in self.txns:
            for rb in t.get("rollbacks", []):
                n = self._node_by_text(rb["at"])
                lines = wrap(rb["text"], self.NOTE_W - 6.0, fs)
                h = len(lines) * lh + 3.4
                y0 = n["cy"] - h / 2
                ax.add_patch(FancyBboxPatch(
                    (x_note + 2.2, y0 + 2.2), self.NOTE_W - 4.4, h - 4.4,
                    boxstyle="round,pad=2.2,rounding_size=1.6",
                    facecolor="#FFFFFF", edgecolor="#A03A2E", linewidth=0.6,
                    linestyle=(0, (2.2, 1.8)), zorder=5))
                y = y0 + 1.5
                for ln in lines:
                    ax.text(x_note + 3.6, y, ln, ha="left", va="top", fontsize=fs,
                            color="#A03A2E", zorder=6, fontproperties=_fp(fs))
                    y += lh
                ax.plot([n["x1"] + 0.6, x_note + 2.2], [n["cy"], n["cy"]],
                        color="#A03A2E", linewidth=0.55, linestyle=(0, (2.0, 1.8)),
                        zorder=4)

    @staticmethod
    def _anchor(n, side, dx=0.0, dy=0.0):
        if n["kind"] in ("start", "end") and (dx or dy):
            r = n["w"] / 2
            if side in ("left", "right"):
                k = math.sqrt(max(r * r - dy * dy, 0.25))
                return (n["cx"] + (k if side == "right" else -k), n["cy"] + dy)
            k = math.sqrt(max(r * r - dx * dx, 0.25))
            return (n["cx"] + dx, n["cy"] + (k if side == "bottom" else -k))
        if side in ("top", "bottom"):
            if dx and n["kind"] == "dec":
                k = min(abs(dx) / (n["w"] / 2), 1.0)
                off = (n["h"] / 2) * k
                return (n["cx"] + dx,
                        n["y0"] + off if side == "top" else n["y1"] - off)
            return n["cx"] + dx, n["y0"] if side == "top" else n["y1"]
        if side == "right":
            return n["x1"], n["cy"]
        if side == "side":
            return n["x0"], n["cy"]
        return n["x0"], n["cy"]

    # ------------------------------------------------------------ 冲突检测
    def _hit_box(self, x0, y0, x1, y1, skip, soft=()):
        """框体碰撞。菱形按真实斜边判定，其余按矩形；soft 用内缩量（只碰边不算）。"""
        lo, hi = min(x0, x1), max(x0, x1)
        vlo, vhi = min(y0, y1), max(y0, y1)
        vert = abs(x1 - x0) < 1e-6
        for n in self.nodes:
            if n["kind"] == "bus" or id(n) in skip:
                continue
            e = -0.12 if id(n) in soft else CLR
            if n["kind"] in ("start", "end"):
                px = min(max(n["cx"], lo), hi)
                py = min(max(n["cy"], vlo), vhi)
                if math.hypot(n["cx"] - px, n["cy"] - py) < n["w"] / 2 + e:
                    return True
                continue
            if n["kind"] == "dec":
                hw, hh = n["w"] / 2, n["h"] / 2
                if vert:
                    t = 1.0 - abs(lo - n["cx"]) / hw
                    if t <= 0:
                        continue
                    ylo, yhi = n["cy"] - hh * t, n["cy"] + hh * t
                    if vlo < yhi + e and vhi > ylo - e:
                        return True
                else:
                    t = 1.0 - abs(vlo - n["cy"]) / hh
                    if t <= 0:
                        continue
                    xlo, xhi = n["cx"] - hw * t, n["cx"] + hw * t
                    if lo < xhi + e and hi > xlo - e:
                        return True
                continue
            ax0, ax1 = n["x0"] - e, n["x1"] + e
            ay0, ay1 = n["y0"] - e, n["y1"] + e
            if ax1 < lo or ax0 > hi or ay1 < vlo or ay0 > vhi:
                continue
            if lo < ax1 and hi > ax0 and vlo < ay1 and vhi > ay0:
                return True
        return False

    def _overlap_prev(self, x0, y0, x1, y1):
        if abs(x1 - x0) < 1e-6:
            lo, hi = min(y0, y1), max(y0, y1)
            for (o, c, a, b) in self._segs:
                if o != "v" or abs(c - x0) > SEP:
                    continue
                if min(hi, b) - max(lo, a) > 0.6:
                    return True
        else:
            lo, hi = min(x0, x1), max(x0, x1)
            for (o, c, a, b) in self._segs:
                if o != "h" or abs(c - y0) > SEP:
                    continue
                if min(hi, b) - max(lo, a) > 0.6:
                    return True
        return False

    def _free(self, pts, a, b):
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            if abs(x0 - x1) < 1e-6 and abs(y0 - y1) < 1e-6:
                return False
            soft = set()
            if i == 0:
                soft.add(id(a))
            if i == len(pts) - 2:
                soft.add(id(b))
            if self._hit_box(x0, y0, x1, y1, (), soft):
                return False
            if self._overlap_prev(x0, y0, x1, y1):
                return False
        return True

    # ------------------------------------------------------------ 走线
    @staticmethod
    def _sign(p):
        return {"right": 1, "left": -1, "bottom": 1, "top": -1}[p]

    @staticmethod
    def _geo_src(a, b):
        dx, dy = b["cx"] - a["cx"], b["cy"] - a["cy"]
        order = []
        if dy > 0:
            order.append("bottom")
        elif dx > 0:
            order.append("right")
        elif dx < 0:
            order.append("left")
        if dy > 0 and "bottom" not in order:
            order.append("bottom")
        if dx > 0 and "right" not in order:
            order.append("right")
        if dx < 0 and "left" not in order:
            order.append("left")
        for q in ("bottom", "right", "left", "top"):
            if q not in order:
                order.append(q)
        return order

    @staticmethod
    def _geo_dst(a, b):
        dx, dy = b["cx"] - a["cx"], b["cy"] - a["cy"]
        order = []
        if dy > 0:
            order.append("top")
        if dx > 0 and "left" not in order:
            order.append("left")
        if dx < 0 and "right" not in order:
            order.append("right")
        for q in ("top", "left", "right", "bottom"):
            if q not in order:
                order.append(q)
        return order

    def _cand_pairs(self, a, b, forced, b_dx=0.0):
        """按「端口是否已被占用 + 几何直觉」排序的端口组合。"""
        gs, gd = self._geo_src(a, b), self._geo_dst(a, b)
        so = ([forced[0]] + [q for q in gs if q != forced[0]]) if forced else gs
        to = ([forced[1]] + [q for q in gd if q != forced[1]]) if forced else gd
        out = []
        for i, pa in enumerate(so):
            for j, pb in enumerate(to):
                sc = i * 2 + j * 1
                if pb == "bottom":
                    sc += 45
                if pa == "top":
                    sc += 40
                if pb != "side":
                    sc += 14 * (self._used.get((id(a), pa), 0)
                                + self._used.get((id(b), pb), 0))
                if forced != ("left", "left"):
                    if (id(a), pa) in self._resv:
                        sc += 30
                    if (id(b), pb) in self._resv:
                        sc += 30
                out.append((sc, (pa, pb, b_dx)))
                if b_dx == 0.0 and pb in ("top", "bottom") \
                        and pa not in ("top", "bottom"):
                    for d in (-0.30 * b["w"], 0.30 * b["w"]):
                        out.append((sc + 6, (pa, pb, d)))
        out.sort(key=lambda z: z[0])
        return [p for _, p in out[:14]]

    @staticmethod
    def _dedupe(pts):
        out = [pts[0]]
        for q in pts[1:]:
            if abs(q[0] - out[-1][0]) > 0.05 or abs(q[1] - out[-1][1]) > 0.05:
                out.append(q)
        return out

    def _shapes(self, pa, pb, ax, ay, bx, by):
        for q in self._shapes0(pa, pb, ax, ay, bx, by):
            q = self._dedupe(q)
            if len(q) >= 2:
                yield q

    def _shapes0(self, pa, pb, ax, ay, bx, by):
        if pb == "side":
            yield [(ax, ay), (bx, ay)]
            return
        H = ("left", "right")
        if pa in H and pb in H:
            sa = self._sign(pa)
            sb = self._sign(pb)
            mid = (ax + bx) / 2
            for x in sorted(self._XC, key=lambda v: abs(v - mid)):
                if (x - ax) * sa <= 0.9 or (x - bx) * sb <= 0.9:
                    continue
                yield [(ax, ay), (x, ay), (x, by), (bx, by)]
        elif pa in H or pb in H:
            if pa in H:
                sa = self._sign(pa)
                if (bx - ax) * sa <= 0.9:
                    return
                yield [(ax, ay), (bx, ay), (bx, by)]
            else:
                sa = self._sign(pa)
                if (by - ay) * sa <= 0.9:
                    return
                yield [(ax, ay), (ax, by), (bx, by)]
        else:
            ta = self._sign(pa)
            tb = self._sign(pb)
            if abs(ax - bx) < 0.35 and (by - ay) * ta > 0.9:
                yield [(ax, ay), (bx, by)]
            mid = (ay + by) / 2
            for y in sorted(self._YC, key=lambda v: abs(v - mid)):
                if (y - ay) * ta <= 0.9 or (y - by) * tb <= 0.9:
                    continue
                yield [(ax, ay), (ax, y), (bx, y), (bx, by)]

    def route(self):
        self._segs = []
        self._used = {}
        self._into = {}
        for n in self.nodes:
            if n["kind"] == "bus":
                self._segs.append(("v", n["cx"], n["y0"], n["y1"]))
        self.bad = []
        for e in self.edges:
            a, b = e["a"], e["b"]
            best = None
            cnt = self._into.get(id(b), 0)
            o = 0.0 if cnt == 0 else (2.4 if cnt % 2 else -2.4)
            circ = b["kind"] in ("start", "end")
            for pa, pb, bdx in self._cand_pairs(a, b, e.get("ports"), e.get("b_dx", 0.0)):
                ax, ay = self._anchor(a, pa)
                adx = bdx + (o if (circ and pb in ("top", "bottom")) else 0.0)
                ady = o if (circ and pb in ("left", "right")) else 0.0
                bx, by = self._anchor(b, pb, adx, ady)
                n = 0
                for pts in self._shapes(pa, pb, ax, ay, bx, by):
                    n += 1
                    if n > 400:
                        break
                    if self._free(pts, a, b):
                        best = (pts, pa, pb, adx, ady)
                        break
                if best:
                    break
            if best is None:
                self.bad.append((a["text"] or a["kind"], b["text"] or b["kind"],
                                 e.get("label", "")))
                raise FlowError("无法走通：%s → %s（%s）"
                                % (a["text"] or a["kind"], b["text"] or b["kind"],
                                   e.get("label", "")))
            pts, pa, pb, bdx, bdy = best
            e["pts"], e["pa"], e["pb"] = pts, pa, pb
            e["b_dx"], e["b_dy"] = bdx, bdy
            self._into[id(b)] = cnt + 1
            self._used[(id(a), pa)] = self._used.get((id(a), pa), 0) + 1
            self._used[(id(b), pb)] = self._used.get((id(b), pb), 0) + 1
            for i in range(len(pts) - 1):
                (x0, y0), (x1, y1) = pts[i], pts[i + 1]
                if abs(x0 - x1) < 1e-6:
                    self._segs.append(("v", x0, min(y0, y1), max(y0, y1)))
                else:
                    self._segs.append(("h", y0, min(x0, x1), max(x0, x1)))
        return self

    # ------------------------------------------------------------ 标签
    def _label_specs(self):
        specs = []
        for e in self.edges:
            if not e.get("label") or e["pts"] is None:
                continue
            lines = e["label"].split("\n")
            tw = max(text_w(ln, FS_EDGE) for ln in lines)
            th = len(lines) * FS_EDGE * 1.25 * 0.3528
            ax, ay = e["pts"][0]
            pa = e["pa"]
            if pa in ("right", "left"):
                s = 1 if pa == "right" else -1
                cands = [(ax + s * 2.0, ay - 3.0, "left" if s > 0 else "right"),
                         (ax + s * 2.0, ay + 3.0, "left" if s > 0 else "right"),
                         (ax + s * 7.0, ay - 3.0, "left" if s > 0 else "right")]
            else:
                s = 1 if pa == "bottom" else -1
                cands = [(ax + 2.4, ay + s * 3.4, "left"),
                         (ax - 2.4, ay + s * 3.4, "right"),
                         (ax + 2.4, ay + s * 7.2, "left")]
            specs.append(dict(text=e["label"], tw=tw, th=th, cands=cands, e=e))
        return specs

    @staticmethod
    def _lrect(x, y, tw, th, ha):
        if ha == "left":
            return (x, y - th / 2, x + tw, y + th / 2)
        if ha == "right":
            return (x - tw, y - th / 2, x, y + th / 2)
        return (x - tw / 2, y - th / 2, x + tw / 2, y + th / 2)

    def place_labels(self):
        placed = []
        self._labels = []
        self._specs = self._label_specs()
        segs = []
        for e in self.edges:
            if e.get("pts") is None:
                continue
            for i in range(len(e["pts"]) - 1):
                (x0, y0), (x1, y1) = e["pts"][i], e["pts"][i + 1]
                segs.append((x0, y0, x1, y1, id(e), i))
        for sp in self._specs:
            pick = None
            for (x, y, ha) in sp["cands"]:
                r = self._lrect(x, y, sp["tw"], sp["th"], ha)
                if self._rect_hits_box(r) or any(self._rect_overlap(r, q) for q in placed):
                    continue
                if self._rect_hits_seg(r, segs, id(sp.get("e"))):
                    continue
                pick = (x, y, ha, r)
                break
            if pick is None:
                x, y, ha = sp["cands"][0]
                pick = (x, y, ha, self._lrect(x, y, sp["tw"], sp["th"], ha))
            placed.append(pick[3])
            sp["pos"] = (pick[0], pick[1], pick[2])
            self._labels.append(dict(text=sp["text"], x=pick[0], y=pick[1], ha=pick[2]))
        return self

    @staticmethod
    def _rect_hits_seg(r, segs, own):
        # 自己这条线只让开首段（紧贴箭线的就是它），后续折线一样要避开，
        # 否则「是/否」会压在自家拐角上。
        for (x0, y0, x1, y1, eid, idx) in segs:
            if eid == own and idx == 0:
                continue
            if abs(x0 - x1) < 1e-6:
                if r[0] < x0 < r[2] and min(y0, y1) < r[3] and max(y0, y1) > r[1]:
                    return True
            elif r[1] < y0 < r[3] and min(x0, x1) < r[2] and max(x0, x1) > r[0]:
                return True
        return False

    def _rect_hits_box(self, r):
        x0, y0, x1, y1 = r
        for n in self.nodes:
            if x0 < n["x1"] and x1 > n["x0"] and y0 < n["y1"] and y1 > n["y0"]:
                return True
        return False

    @staticmethod
    def _rect_overlap(r, q):
        return r[0] < q[2] and r[2] > q[0] and r[1] < q[3] and r[3] > q[1]

    # ------------------------------------------------------------ 校验
    def audit(self):
        """独立的第二遍硬校验；返回问题清单。"""
        bad = []
        for e in self.edges:
            pts = e["pts"]
            if not pts or len(pts) < 2:
                bad.append("空连线：%s" % e["a"]["text"])
                continue
            ax, ay = self._anchor(e["a"], e["pa"]) if e["pa"] else pts[0]
            bx, by = (self._anchor(e["b"], e["pb"], e.get("b_dx", 0.0), e.get("b_dy", 0.0))
                      if e["pb"] else pts[-1])
            if abs(pts[0][0] - ax) > 0.02 or abs(pts[0][1] - ay) > 0.02:
                bad.append("起点脱框：%s" % e["a"]["text"])
            if e["pb"] == "side":
                if abs(pts[-1][0] - bx) > 0.02:
                    bad.append("终点脱框：%s" % e["b"]["text"])
            elif abs(pts[-1][0] - bx) > 0.02 or abs(pts[-1][1] - by) > 0.02:
                bad.append("终点脱框：%s" % e["b"]["text"])
            for i in range(len(pts) - 1):
                (x0, y0), (x1, y1) = pts[i], pts[i + 1]
                if abs(x0 - x1) > 1e-6 and abs(y0 - y1) > 1e-6:
                    bad.append("斜线：%s" % e["a"]["text"])
                soft = set()
                if i == 0:
                    soft.add(id(e["a"]))
                if i == len(pts) - 2:
                    soft.add(id(e["b"]))
                if self._hit_box(x0, y0, x1, y1, (), soft):
                    bad.append("压框：%s → %s" % (e["a"]["text"], e["b"]["text"]))
        # 孤立节点：除起点/汇合线外，任何节点都必须至少有一条进入连线
        touched = {id(e["b"]) for e in self.edges}
        for n in self.nodes:
            if n["kind"] in ("start", "bus"):
                continue
            if n["kind"] == "cont" and (n["text"] or "").startswith("续"):
                continue          # 接上一分图的入口节点，本来就没有入线
            if id(n) not in touched:
                bad.append("无入线：%s" % (n["text"] or n["kind"]))
        # 两条线共线重叠
        segs = []
        for e in self.edges:
            for i in range(len(e["pts"]) - 1):
                (x0, y0), (x1, y1) = e["pts"][i], e["pts"][i + 1]
                if abs(x0 - x1) < 1e-6:
                    segs.append(("v", x0, min(y0, y1), max(y0, y1), id(e)))
                else:
                    segs.append(("h", y0, min(x0, x1), max(x0, x1), id(e)))
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                o1, c1, a1, b1, e1 = segs[i]
                o2, c2, a2, b2, e2 = segs[j]
                if o1 != o2 or e1 == e2 or abs(c1 - c2) > 0.5:
                    continue
                if min(b1, b2) - max(a1, a2) > 0.6:
                    bad.append("连线重影：两条线画在同一位置 (%.1f)" % c1)
        return bad

    # ------------------------------------------------------------ 绘制
    def draw(self, stem, audit=True):
        self.layout()
        self.route()
        self.place_labels()
        if audit:
            bad = self.audit()
            if bad:
                raise FlowError("%s 自检未通过：%s" % (stem, "；".join(bad[:6])))

        pad = 2.2
        x0 = -pad
        y0 = -pad
        x1 = self._width + pad
        y1 = self._height + pad
        if self.txns and any(t.get("rollbacks") for t in self.txns):
            x1 = max(x1, self._width + 7.0 + self.NOTE_W + 2.2)
        for e in self.edges:
            for (px, py) in e["pts"]:
                x0, x1 = min(x0, px), max(x1, px)
                y0, y1 = min(y0, py), max(y1, py)
        for lb in self._labels:
            tw = text_w(lb["text"], FS_EDGE)
            if lb["ha"] == "left":
                x1 = max(x1, lb["x"] + tw + 1.0)
            else:
                x0 = min(x0, lb["x"] - tw - 1.0)
        span, hgt = x1 - x0, y1 - y0
        self._x0, self._x1 = x0, x1
        self._span, self._hgt = span, hgt

        fig = plt.figure(figsize=(span / 25.4, hgt / 25.4))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(x0, x1)
        ax.set_ylim(y1, y0)
        ax.axis("off")

        self._txn_bands(ax)

        top = MARGIN * 0.5
        for li, name in enumerate(self.lanes):
            lx0, lx1 = self._lane_x[li][0], self._lane_x[li][1]
            ax.add_patch(Rectangle((lx0, top), lx1 - lx0, self._bottom - top,
                                   fill=False, edgecolor=LANE_LINE,
                                   linewidth=0.9, zorder=1))
            ax.plot([lx0, lx1], [top + HEAD_H, top + HEAD_H], color=LANE_LINE,
                    linewidth=0.7, zorder=1)
            ax.text((lx0 + lx1) / 2, top + HEAD_H / 2, name, ha="center",
                    va="center", fontsize=FS_LANE, color=LANE_TEXT,
                    fontproperties=_fp(FS_LANE))

        for e in self.edges:
            pts = e["pts"]
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=EDGE,
                    linewidth=LW_EDGE, solid_capstyle="butt",
                    solid_joinstyle="miter", zorder=2)
            if e.get("pb") != "side":
                self._head(ax, pts[-2], pts[-1])
        for n in self.nodes:
            self._node(ax, n)
        self._txn_notes(ax)
        for lb in self._labels:
            t = ax.text(lb["x"], lb["y"], lb["text"], ha=lb["ha"], va="center",
                        fontsize=FS_EDGE, color=EDGE_LABEL, zorder=6,
                        fontproperties=_fp(FS_EDGE))
            t.set_path_effects([pe.withStroke(linewidth=2.6, foreground="white")])

        fig.savefig(stem + ".png", dpi=300, facecolor="white")
        fig.savefig(stem + ".svg", facecolor="white")
        plt.close(fig)
        return span, hgt

    def _node(self, ax, n):
        k, cx, cy = n["kind"], n["cx"], n["cy"]
        if k == "act":
            ax.add_patch(Rectangle((n["x0"], n["y0"]), n["w"], n["h"],
                                   facecolor=BOX_FILL, edgecolor=BOX_LINE,
                                   linewidth=LW_BOX, zorder=3, joinstyle="miter"))
            self._text(ax, n, cx, cy, FS_ACT)
        elif k == "dec":
            w, h = n["w"] / 2, n["h"] / 2
            ax.add_patch(Polygon([(cx, cy - h), (cx + w, cy), (cx, cy + h), (cx - w, cy)],
                                 closed=True, facecolor=DEC_FILL, edgecolor=DEC_LINE,
                                 linewidth=LW_BOX, zorder=3, joinstyle="miter"))
            self._text(ax, n, cx, cy, FS_DEC)
        elif k == "join":
            w, h = n["w"] / 2, n["h"] / 2
            ax.add_patch(Polygon([(cx, cy - h), (cx + w, cy), (cx, cy + h), (cx - w, cy)],
                                 closed=True, facecolor=JOIN_FILL, edgecolor=DEC_LINE,
                                 linewidth=0.8, zorder=3, joinstyle="miter"))
        elif k == "bus":
            ax.plot([cx, cx], [n["y0"], n["y1"]], color=EDGE, linewidth=LW_EDGE,
                    solid_capstyle="butt", zorder=2)
        elif k == "cont":
            ax.add_patch(FancyBboxPatch((n["x0"] + 4.0, n["y0"] + 4.0),
                                        n["w"] - 8.0, n["h"] - 8.0,
                                        boxstyle="round,pad=4.0,rounding_size=4.0",
                                        facecolor="white", edgecolor=EDGE,
                                        linewidth=0.75, linestyle=(0, (2.4, 1.8)),
                                        zorder=3))
            ax.text(cx, cy, n["lines"][0], ha="center", va="center",
                    fontsize=FS_DEC, color=EDGE, zorder=4,
                    fontproperties=_fp(FS_DEC))
        elif k == "start":
            ax.add_patch(Circle((cx, cy), n["w"] / 2, facecolor="#22303C",
                                edgecolor="#22303C", zorder=3))
        else:
            ax.add_patch(Circle((cx, cy), n["w"] / 2, facecolor="white",
                                edgecolor="#22303C", linewidth=1.1, zorder=3))
            ax.add_patch(Circle((cx, cy), n["w"] / 2 - 1.35, facecolor="#22303C",
                                edgecolor="#22303C", zorder=3))

    def _text(self, ax, n, cx, cy, fs):
        lines = n["lines"]
        lh = fs * LH * 0.3528
        y = cy - (len(lines) - 1) * lh / 2
        for ln in lines:
            ax.text(cx, y, ln, ha="center", va="center", fontsize=fs, color=INK,
                    zorder=4, fontproperties=_fp(fs))
            y += lh

    @staticmethod
    def _head(ax, p0, p1):
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        bx, by = p1[0] - HEAD_R * math.cos(ang), p1[1] - HEAD_R * math.sin(ang)
        nx, ny = -math.sin(ang), math.cos(ang)
        ax.add_patch(Polygon([(p1[0], p1[1]),
                              (bx + nx * HEAD_W / 2, by + ny * HEAD_W / 2),
                              (bx - nx * HEAD_W / 2, by - ny * HEAD_W / 2)],
                             closed=True, facecolor=EDGE, edgecolor=EDGE, zorder=3))
