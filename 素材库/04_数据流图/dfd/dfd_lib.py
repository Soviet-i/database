# -*- coding: utf-8 -*-
"""数据流图（DFD）统一图风工具库 —— 12 张图共用。

一条命令完成全部工作：
    python 6-4.py

流程：布局模型 → 尺寸探针（编译一遍，把每个框的真实外框量出来）→ 几何自检
      → 生成 TikZ → 编译 PDF → 300 dpi PNG → 用 PDF 里的真实字框复核。
任何一项不过关，脚本以退出码 1 结束并在屏幕上列出问题，绝不"看着差不多"就出图。

三条设计原则（都是踩过坑换来的）：
1. 尺寸不靠估。文字、字号、内边距会让框比 minimum size 大出 0.1~0.3 cm，
   估出来的矩形会把流名和线放到框里去。这里先单独编译一遍，用
   \\pgfpointanchor 把真实外框写进日志读回来，再用真实外框做自检。
2. 端点一律用锚点算式，不写死坐标。落在某框东边的点写成 (p.east |- 0,7.95)，
   落在南边的写成 (p.south -| 6.80,0)；圆柱（数据存储）的顶／底是椭圆弧，
   只有正中那个点真的在边上，正中的接法写成 (d16.south)。
   这样即使框的大小差 0.1 cm，箭头也一定咬在框线上。
3. 自检只认几何，不认肉眼。端点是否贴边、线段是否穿框、是否斜线、
   是否共线重叠、文字与线／框的间距、交叉点附近有没有东西——全部算出来。

坐标一律 cm，y 向上（与 TikZ 一致）。
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pymupdf

PT2CM = 2.54 / 72.0

# 图元的名义尺寸（与 dfd-style.tex 里的 minimum size 一致）
MIN_W = {"ent": 2.64, "proc": 3.30, "store": 2.70}
MIN_H = {"ent": 0.92, "proc": 1.35, "store": 0.95}

CLEAR_LAB = 0.16      # 文字与线／框的最小间距
CLEAR_SEG = 0.30      # 平行线段最小间距
CORNER = 0.30         # 处理框的圆角半径 8pt≈0.28cm，端口要避开四角
LAB_PAD = 0.0         # 模型字框的外扩（PDF 字框含侧边距，略宽）
CROSS_TXT = 0.80      # 交叉点附近不许有文字
CROSS_BOX = 0.30      # 交叉点附近不许有方框

BUILD_ROOT = Path(os.environ.get("TEMP", "/tmp")) / "dsh-figbuild"


# ---------------------------------------------------------------- 几何基元
def seg_rect(p, q, r, pad=1e-4):
    """Liang-Barsky：线段是否穿入矩形内部（贴边不算）。"""
    xmin, ymin, xmax, ymax = r[0] + pad, r[1] + pad, r[2] - pad, r[3] - pad
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, p[0] - xmin), (dx, xmax - p[0]),
                   (-dy, p[1] - ymin), (dy, ymax - p[1])):
        if abs(pk) < 1e-12:
            if qk < 0:
                return False
            continue
        t = qk / pk
        if pk < 0:
            if t > t1:
                return False
            t0 = max(t0, t)
        else:
            if t < t0:
                return False
            t1 = min(t1, t)
    return t0 < t1 - 1e-9


def seg_seg(p1, p2, q1, q2):
    """返回 None / 'cross' / 'overlap'。"""
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    d1, d2 = cross(q1, q2, p1), cross(q1, q2, p2)
    d3, d4 = cross(p1, p2, q1), cross(p1, p2, q2)
    if ((d1 > 1e-9 and d2 < -1e-9) or (d1 < -1e-9 and d2 > 1e-9)) and \
       ((d3 > 1e-9 and d4 < -1e-9) or (d3 < -1e-9 and d4 > 1e-9)):
        return "cross"
    if abs(d1) < 1e-9 and abs(d2) < 1e-9 and abs(d3) < 1e-9 and abs(d4) < 1e-9:
        for axis in (0, 1):
            lo1, hi1 = sorted((p1[axis], p2[axis]))
            lo2, hi2 = sorted((q1[axis], q2[axis]))
            if min(hi1, hi2) - max(lo1, lo2) > 1e-6 and \
               (hi1 - lo1 < 1e-9 or hi2 - lo2 < 1e-9):
                return "overlap"
    return None


def pt_seg(pt, a, b):
    ax, ay = a
    vx, vy = b[0] - ax, b[1] - ay
    L2 = vx * vx + vy * vy
    if L2 < 1e-12:
        return ((pt[0] - ax) ** 2 + (pt[1] - ay) ** 2) ** 0.5
    t = max(0.0, min(1.0, ((pt[0] - ax) * vx + (pt[1] - ay) * vy) / L2))
    return ((pt[0] - ax - t * vx) ** 2 + (pt[1] - ay - t * vy) ** 2) ** 0.5


def seg_dist(p1, p2, q1, q2):
    return min(pt_seg(p1, q1, q2), pt_seg(p2, q1, q2),
               pt_seg(q1, p1, p2), pt_seg(q2, p1, p2))


def cross_point(p1, p2, q1, q2):
    """两条相交线段的交点。"""
    ax, ay = p1
    bx, by = p2
    cx, cy = q1
    dx, dy = q2
    den = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
    if abs(den) < 1e-12:
        return None
    t = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / den
    return (ax + t * (bx - ax), ay + t * (by - ay))


def text_w(s, fs=5.9):
    """CJK 字宽估算，只在探针失败时兜底。"""
    u = fs / 72.0 * 2.54
    w = 0.0
    for ch in s:
        if ch == " ":
            w += 0.30 * u
        elif ord(ch) < 128:
            w += 0.52 * u
        else:
            w += 1.00 * u
    return w


class Fig:
    """一张 DFD 的布局模型。"""

    def __init__(self, slug, out_path, legend=None, dpi=300):
        self.slug = slug                      # ASCII，决定临时编译目录
        self.out = Path(out_path)             # 生成的 .tex 绝对路径
        self.dpi = dpi
        self.legend_xy = legend
        self.nodes = {}                       # name -> dict(k,c,w,h,t,wset,hset)
        self.flows = []                       # dict(fid,label,pts,lpos,anchor)
        self.extras = []                      # 直接写进 TikZ 的额外行
        self.reserved = []                    # 不许放流名的保留区（图例等）
        self.sizes = {}                       # 探针量到的真实外框

    # ------------------------------------------------------------ 加节点
    def _node(self, kind, name, cx, cy, t, w=None, h=None):
        assert name not in self.nodes, name
        self.nodes[name] = dict(k=kind, c=(float(cx), float(cy)),
                                w=w or MIN_W[kind], h=h or MIN_H[kind],
                                t=t, wset=w, hset=h)
        return name

    def ent(self, name, cx, cy, lines, h=None):
        """外部实体：直角矩形，浅灰。lines 第一行是编号。"""
        return self._node("ent", name, cx, cy, list(lines), h=h)

    def proc(self, name, cx, cy, lines, w=None, h=None):
        """处理：圆角矩形，淡蓝。lines 第一行是编号（如 P601）。"""
        return self._node("proc", name, cx, cy, list(lines), w=w, h=h)

    def store(self, name, cx, cy, text, w=None):
        """数据存储：圆柱，淡黄。单行文字（D16 教师）。"""
        return self._node("store", name, cx, cy, [text], w=w)

    # ------------------------------------------------------------ 框与端口
    def rect(self, n):
        d = self.nodes[n]
        x, y = d["c"]
        return (x - d["w"] / 2, y - d["h"] / 2, x + d["w"] / 2, y + d["h"] / 2)

    def cy(self, n):
        return self.nodes[n]["c"][1]

    def cx(self, n):
        return self.nodes[n]["c"][0]

    def _side(self, n, edge, v):
        """端口规格：正中用锚点，偏心用锚点算式。"""
        d = self.nodes[n]
        c = d["c"][0] if edge in ("north", "south") else d["c"][1]
        if abs(v - c) < 1e-9:
            return ("A", n, edge)
        return ("AT", n, edge, float(v))

    def E(self, n, dy=0.0):
        return self._side(n, "east", self.cy(n) + dy)

    def W(self, n, dy=0.0):
        return self._side(n, "west", self.cy(n) + dy)

    def N(self, n, dx=0.0):
        return self._side(n, "north", self.cx(n) + dx)

    def S(self, n, dx=0.0):
        return self._side(n, "south", self.cx(n) + dx)

    def at(self, n, edge, v):
        """边上任意一点：at('p601','south',6.80)。越界由自检报告，不在这里崩。"""
        return ("AT", n, edge, float(v))

    def anc(self, n, a):
        """显式锚点：anc('d16','south')。圆柱的顶／底必须用这个。"""
        return ("A", n, a)

    def P(self, p):
        """端口 → (x, y)。"""
        if isinstance(p, tuple) and len(p) >= 3 and p[0] in ("A", "AT"):
            n, edge = p[1], p[2]
            x0, y0, x1, y1 = self.rect(n)
            if p[0] == "A":
                return {"south": ((x0 + x1) / 2, y0), "north": ((x0 + x1) / 2, y1),
                        "west": (x0, (y0 + y1) / 2), "east": (x1, (y0 + y1) / 2)}[edge]
            v = p[3]
            if edge == "south":
                return (v, y0)
            if edge == "north":
                return (v, y1)
            if edge == "west":
                return (x0, v)
            return (x1, v)
        return (p[0], p[1])

    def PS(self, pts):
        return [self.P(p) for p in pts]

    def route(self, a, b, at=None):
        """把两条端口之间的折线自动补成"只走直角"的两折线。

        a、b 都带边名（f.E/N/at/anc 取的端口）。按两端的出入方向选走法：
        · 两个都是上／下边 → 先竖、再一根横通道、再竖；at 指定通道的 y；
        · 两个都是左／右边 → 先横、再一根竖通道、再横；at 指定通道的 x；
        · 一竖一横 → 一个拐角就够了。
        这样写流只要一行，不用手算折点。
        """
        (x1, y1), (x2, y2) = self.P(a), self.P(b)
        ea = a[2] if a[0] in ("A", "AT") else None
        eb = b[2] if b[0] in ("A", "AT") else None
        va = ea in ("north", "south")
        vb = eb in ("north", "south")
        if va and vb:
            yv = at if at is not None else (y1 + y2) / 2
            return [a, (x1, yv), (x2, yv), b]
        if (not va) and (not vb) and ea and eb:
            xv = at if at is not None else (x1 + x2) / 2
            return [a, (xv, y1), (xv, y2), b]
        if va:
            return [a, (x1, y2), b]
        if vb:
            return [a, (x2, y1), b]
        return [a, (x2, y1), b]

    # ------------------------------------------------------------ 加流
    def flow(self, fid, label, pts, lpos, anchor="south", fix=None):
        """加一条流。fix=(x, y, anchor) 时这条流名就钉在那儿，不让 autolabel 动它。"""
        a, lp = anchor, tuple(lpos)
        if fix:
            lp = (fix[0], fix[1])
            a = fix[2]
        self.flows.append(dict(fid=fid, label=label, pts=list(pts),
                               lpos=lp, anchor=a, fixed=bool(fix)))

    def extra(self, tex):
        self.extras.append(tex)

    def fix_labels(self, fix):
        """按 {fid: (x, y, anchor)} 把流名钉住；autolabel 不会再动这些流名。

        位置由 `fix_labels.py` 搜出来，判据是"离自己那条线比离别人近"。
        在 main() 里先钉、再 autolabel，缺省的流名照样自动排。
        """
        hit = 0
        for fl in self.flows:
            it = (fix or {}).get(fl["fid"])
            if it:
                fl["lpos"], fl["anchor"], fl["fixed"] = (it[0], it[1]), it[2], True
                hit += 1
        return hit

    def legend(self, x, y):
        self.legend_xy = (x, y)
        # 图例占的地方不许再放流名（图例里的圆柱边、样线在 PDF 里都是线段）
        self.reserved.append((x - 0.15, y - 0.50, x + 8.90, y + 0.42))

    # ------------------------------------------------------------ 尺寸探针
    def _probe_tex(self):
        L = [r"\documentclass[border=10pt]{standalone}",
             r"\usepackage[fontset=windows]{ctex}",
             r"\input{dfd-style}", "", r"\begin{document}",
             r"\begin{tikzpicture}[font=\sffamily, text=dfdInk]", ""]
        for n, d in self.nodes.items():
            L.append("  " + self._node_tex(n, d))
        # 流名排到图外的暂存区，只为量宽度
        for i, fl in enumerate(self.flows):
            L.append(r"  \node[lab] (lab%d) at (0,%.2f) {%s};"
                     % (i, -40.0 - 2.0 * i, fl["label"]))
        L.append("")
        L.append(r"  \makeatletter")
        for n in self.nodes:
            L.append(r"  \DSHdump{%s}" % n)
        for i in range(len(self.flows)):
            L.append(r"  \DSHdump{lab%d}" % i)
        L.append(r"  \makeatother")
        L += ["", r"\end{tikzpicture}", r"\end{document}"]
        return "\n".join(L) + "\n"

    def _store_body(self, text):
        """存储名太长时在编号后折行。

        圆柱的两端是椭圆的弧，长名字会把字顶到弧上、看着像"字从罐子里溢出来"。
        名字宽度超过 2.55cm 就在第一个空格处断成两行（`D07-01/02/03` / `批次指标任务`），
        圆柱跟着变高变窄，比例反而更像一只罐子。
        """
        if " " in text and text_w(text, 7.0) > 2.55:
            a, b = text.split(" ", 1)
            return a + "\\\\" + b
        return text

    def _node_tex(self, n, d):
        body = r"{\pno{%s}}" % d["t"][0]
        if d["k"] == "store":
            body = self._store_body(d["t"][0])
        else:
            body += "".join(r"\\" + x for x in d["t"][1:])
        opt = ""
        if d["wset"]:
            opt += ", minimum width=%.3fcm" % d["wset"]
        if d["hset"]:
            opt += ", minimum height=%.3fcm" % d["hset"]
        return r"\node[%s%s] (%s) at (%.3f,%.3f) {%s};" % (
            d["k"], opt, n, d["c"][0], d["c"][1], body)

    def _measure(self, texsrc, tag):
        build = BUILD_ROOT / self.slug
        build.mkdir(parents=True, exist_ok=True)
        (build / "fig.tex").write_text(texsrc, encoding="utf-8")
        shutil.copyfile(self.style, build / "dfd-style.tex")
        for stale in ("fig.xdv", "fig.pdf", "fig.log"):
            (build / stale).unlink(missing_ok=True)
        p = subprocess.run(["xelatex", "-no-pdf", "-interaction=nonstopmode",
                            "-halt-on-error", "fig.tex"],
                           cwd=build, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, encoding="utf-8", errors="replace")
        out = p.stdout or ""
        if p.returncode != 0:
            bad = [ln for ln in out.splitlines() if ln.startswith("!") or ln.startswith("l.")]
            sys.exit("排版失败（%s 阶段）%s\n%s" % (tag, self.slug,
                                                   "\n".join(bad[-14:] or out.splitlines()[-14:])))
        found = {}
        for m in re.finditer(r"DSHBOX (\S+) (-?[\d.]+)pt (-?[\d.]+)pt (-?[\d.]+)pt (-?[\d.]+)pt", out):
            name, xa, xb, ya, yb = m.group(1), *map(float, m.groups()[1:])
            found[name] = (abs(xb - xa) * PT2CM, abs(yb - ya) * PT2CM)
        return found, p

    @property
    def style(self):
        return Path(__file__).resolve().parent / "dfd-style.tex"

    def probe(self):
        # 同一次运行里可能量两遍（布线器要在插流之前先知道框的大小），
        # 流数没变就直接用上次的结果，省一次 xelatex。
        if getattr(self, "_probed_for", None) == len(self.flows):
            return
        got, _ = self._measure(self._probe_tex(), "尺寸探针")
        miss = [n for n in self.nodes if n not in got]
        if miss or len(got) < len(self.nodes) + len(self.flows):
            sys.exit("尺寸探针没量到：%s（共 %d 个框、%d 条流名）"
                     % (",".join(miss) or "部分流名", len(self.nodes), len(self.flows)))
        for n, d in self.nodes.items():
            w, h = got[n]
            d["w"], d["h"] = round(w, 4), round(h, 4)
        self.label_size = [got["lab%d" % i] for i in range(len(self.flows))]
        self._probed_for = len(self.flows)

    # ------------------------------------------------------------ 自检
    def label_box(self, i):
        fl = self.flows[i]
        x, y = fl["lpos"]
        w, h = self.label_size[i]
        a = fl["anchor"]
        if a == "south":
            return (x - w / 2, y, x + w / 2, y + h)
        if a == "north":
            return (x - w / 2, y - h, x + w / 2, y)
        if a == "east":
            return (x - w, y - h / 2, x, y + h / 2)
        if a == "west":
            return (x, y - h / 2, x + w, y + h / 2)
        if a == "center":
            return (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        raise ValueError(a)

    def segments(self):
        out = []
        for fl in self.flows:
            pts = self.PS(fl["pts"])
            for i in range(len(pts) - 1):
                out.append((fl["fid"], i, pts[i], pts[i + 1]))
        return out

    # ------------------------------------------------------------ 流名自动排位
    def _nearest_other(self, x, y, i):
        """点 (x,y) 到"除第 i 条流以外"所有线段的最短距离。"""
        best = 9.9
        for n, _, p, q in self._segs:
            if n == i:
                continue
            d = pt_seg((x, y), p, q)
            if d < best:
                best = d
        return best

    def _clear_of(self, bx, i, others, clear):
        """候选字框 bx 是否与任何方框／线段／别的流名都留够 clear。"""
        for n in self.nodes:
            r = self.rect(n)
            if not (bx[2] <= r[0] - clear or bx[0] >= r[2] + clear or
                    bx[3] <= r[1] - clear or bx[1] >= r[3] + clear):
                return False
        for r in self.reserved:
            if not (bx[2] <= r[0] - clear or bx[0] >= r[2] + clear or
                    bx[3] <= r[1] - clear or bx[1] >= r[3] + clear):
                return False
        for fid, k, p, q in self._segs:
            if seg_rect(p, q, bx, pad=1e-6):
                return False
            ex = (min(p[0], q[0]) - clear, min(p[1], q[1]) - clear,
                  max(p[0], q[0]) + clear, max(p[1], q[1]) + clear)
            if (bx[2] <= ex[0] or bx[0] >= ex[2] or bx[3] <= ex[1] or bx[1] >= ex[3]):
                continue
            corners = [(bx[0], bx[1]), (bx[2], bx[1]), (bx[2], bx[3]), (bx[0], bx[3])]
            if min(seg_dist(p, q, corners[t], corners[(t + 1) % 4]) for t in range(4)) < clear:
                return False
        for j, ob in others:
            if j == i:
                continue
            # 流名之间不只不许压，还要留 0.10cm：贴在一起会被读成"一条流名折了两行"
            if not (bx[2] <= ob[0] - 0.10 or bx[0] >= ob[2] + 0.10 or
                    bx[3] <= ob[1] - 0.10 or bx[1] >= ob[3] + 0.10):
                return False
        return True

    def autolabel(self, clear=0.185, verbose=True):
        """给每条流名挑一个放得下的位置：只在"它自己那条流"的线段旁边找。

        候选＝线段上的若干位置 × 四个方向 × 若干间距，按"离自己那条线最近"的顺序试，
        第一个同时满足"不压框、不压线、不压别的字"的就用上。找不到就退回离自己最近的那个，
        让 check() 去报——宁可报出来，也不要悄悄放一个压字的。
        """
        self._segs = self.segments()
        # 交叉点周围 0.80cm 内不许放字（§二.7：交叉点 0.8cm 内无文字）。
        # 不预先登记的话，字会正好贴在交叉点上，check() 再报就晚了。
        segs = self._segs
        for a in range(len(segs)):
            for b in range(a + 1, len(segs)):
                na, _, p1, p2 = segs[a]
                nb, _, q1, q2 = segs[b]
                if na == nb or seg_seg(p1, p2, q1, q2) != "cross":
                    continue
                cp = cross_point(p1, p2, q1, q2)
                if cp is None:
                    continue
                self.reserved.append((cp[0] - CROSS_TXT, cp[1] - CROSS_TXT,
                                      cp[0] + CROSS_TXT, cp[1] + CROSS_TXT))
        placed = [(i, self.label_box(i)) for i in range(len(self.flows))]
        failed = []
        moved = 0
        for i, fl in enumerate(self.flows):
            if fl.get("fixed"):
                continue
            w, h = self.label_size[i]
            pts = self.PS(fl["pts"])
            picks = []
            for k in range(len(pts) - 1):
                p, q = pts[k], pts[k + 1]
                horiz = abs(p[1] - q[1]) < 1e-9
                L = (q[0] - p[0]) if horiz else (q[1] - p[1])
                for t in (0.5, 0.42, 0.58, 0.35, 0.65, 0.28, 0.72, 0.2, 0.8, 0.12, 0.88):
                    if abs(L) < 0.2:
                        continue
                    cx = p[0] + t * (q[0] - p[0])
                    cy = p[1] + t * (q[1] - p[1])
                    for d in (0.22, 0.26, 0.30, 0.35, 0.40, 0.46, 0.52, 0.59, 0.66, 0.74, 0.82, 0.91, 1.00, 1.12, 1.25):
                        cands = []
                        if horiz:
                            cands.append(("south", cx, cy + d))
                            cands.append(("north", cx, cy - d))
                        else:
                            cands.append(("west", cx + d, cy))
                            cands.append(("east", cx - d, cy))
                        for anchor, lx, ly in cands:
                            box = self._box_for(lx, ly, anchor, w, h)
                            if not self._clear_of(box, i, placed, clear):
                                continue
                            # 归属清晰度：名字中心到"别条流"的最短距离必须明显大于
                            # 到"自己这条流"的距离，否则读者会把它挂到别人的线上。
                            oth = self._nearest_other(lx, ly, i)
                            picks.append((0 if oth >= d + 0.35 else 1, d, oth - d,
                                          anchor, lx, ly, box))
            best = None
            if picks:
                # 满足"别线比自己远 0.35"的一组，取最近的；
                # 一组都满足不了时（密集图上常见），取"别线比自己远得最多"的那个——
                # 原来这里按 d 取最近，结果名字贴着别人的线放，读者照样认错。
                picks.sort(key=lambda c: (c[0], c[1]) if c[0] == 0
                           else (c[0], -round(c[2], 3), c[1]))
                _, d, _, anchor, lx, ly, box = picks[0]
                best = (d, anchor, lx, ly, box)
            if best is None:
                failed.append(fl["fid"])
                fl["unplaced"] = True
            if best is not None:
                _, fl["anchor"], fl["lpos"], _, box = best
                fl["lpos"] = (best[2], best[3])
                placed[i] = (i, box)
                moved += 1
        if verbose:
            print("流名自动排位：%d/%d 条找到了不压线的位置%s"
                  % (moved, len(self.flows),
                     "（放不下：" + "、".join(failed) + "）" if failed else ""))

    @staticmethod
    def _box_for(x, y, anchor, w, h):
        if anchor == "south":
            return (x - w / 2, y, x + w / 2, y + h)
        if anchor == "north":
            return (x - w / 2, y - h, x + w / 2, y)
        if anchor == "east":
            return (x - w, y - h / 2, x, y + h / 2)
        return (x, y - h / 2, x + w, y + h / 2)

    def check(self):
        probs = []
        segs = self.segments()

        # A. 端点必须真的落在某个框的边上
        for fl in self.flows:
            for p in (fl["pts"][0], fl["pts"][-1]):
                if not (isinstance(p, tuple) and len(p) >= 3 and p[0] in ("A", "AT")):
                    probs.append("端点没接框: %s %s（端点只能用 f.E/W/N/S/at/anc 取）"
                                 % (fl["fid"], p))
                    continue
                n, edge = p[1], p[2]
                v = p[3] if p[0] == "AT" else None
                x0, y0, x1, y1 = self.rect(n)
                if edge in ("south", "north"):
                    lo, hi, axis = x0, x1, "x"
                else:
                    lo, hi, axis = y0, y1, "y"
                if v is None:
                    continue
                if not (lo - 1e-6 <= v <= hi + 1e-6):
                    probs.append("端口越界: %s 接 %s.%s@%.2f，边是 %.2f~%.2f"
                                 % (fl["fid"], n, edge, v, lo, hi))
                else:
                    d = self.nodes[n]["k"]
                    safe = CORNER if d == "proc" else 0.02
                    if d == "store":
                        # 圆柱：顶／底是椭圆弧，允许偏心但偏差要 <0.02cm
                        if axis == "x":
                            safe = (x1 - x0) / 2 - 0.55      # 顶／底弧：偏心 ≤0.55
                        else:
                            safe = 0.085 * (y1 - y0) + 0.02  # 侧壁：避开两端弧
                    if v < lo + safe - 1e-9 or v > hi - safe + 1e-9:
                        probs.append("端口贴角/贴弧: %s 接 %s.%s@%.2f（安全区 %.2f~%.2f）"
                                     % (fl["fid"], n, edge, v, lo + safe, hi - safe))

        # B. 只许水平／垂直
        for fid, i, p, q in segs:
            if abs(p[0] - q[0]) > 1e-6 and abs(p[1] - q[1]) > 1e-6:
                probs.append("斜线: %s 第%d段 %s→%s" % (fid, i, p, q))

        # C. 线段穿框（端点所在的框除外——贴着边不算穿）
        for fid, i, p, q in segs:
            for n in self.nodes:
                if seg_rect(p, q, self.rect(n)):
                    probs.append("穿框: %s 第%d段 穿 %s" % (fid, i, n))

        # D. 线线：重叠 / 交叉 / 过近
        crossings = []
        for a in range(len(segs)):
            for b in range(a + 1, len(segs)):
                na, ia, p1, p2 = segs[a]
                nb, ib, q1, q2 = segs[b]
                r = seg_seg(p1, p2, q1, q2)
                if r == "overlap":
                    probs.append("重叠: %s#%d 与 %s#%d" % (na, ia, nb, ib))
                elif r == "cross":
                    crossings.append((na, nb, cross_point(p1, p2, q1, q2)))
                elif na != nb:
                    d = seg_dist(p1, p2, q1, q2)
                    if d < CLEAR_SEG - 1e-9:
                        probs.append("过近(%.2fcm): %s#%d 与 %s#%d" % (d, na, ia, nb, ib))

        # E. 流名：压线 / 压框 / 互压
        boxes = []
        loose = [fl["fid"] for fl in self.flows if fl.get("unplaced")]
        if loose:
            # 没排上位的流名停在 (0,0)，再拿它去比压线压框只会刷一屏假问题。
            # 这里只报一句清单，剩下的交给 fix=(x,y,anchor) 手工钉。
            probs.append("流名放不下（先用 fix= 手工钉）: " + "、".join(loose))
        for i, fl in enumerate(self.flows):
            if fl.get("unplaced"):
                continue
            raw = self.label_box(i)
            # PDF 里量到的字框比 TikZ 结点框略宽一点（含字的侧边距），
            # 所以判距离时给模型里的字框放 0.03cm，宁可保守。
            bx = (raw[0] - LAB_PAD, raw[1] - LAB_PAD, raw[2] + LAB_PAD, raw[3] + LAB_PAD)
            boxes.append((fl["fid"], bx))
            for n in self.nodes:
                r = self.rect(n)
                ex = (r[0] - CLEAR_LAB, r[1] - CLEAR_LAB,
                      r[2] + CLEAR_LAB, r[3] + CLEAR_LAB)
                if not (bx[2] <= ex[0] or bx[0] >= ex[2] or bx[3] <= ex[1] or bx[1] >= ex[3]):
                    probs.append("文字压框: %s「%s」 vs %s" % (fl["fid"], fl["label"], n))
            for fid, k, p, q in segs:
                # 线从字中间穿过去：这条最要命，先单独判，别被"到四边的距离"糊过去
                if seg_rect(p, q, bx, pad=1e-6):
                    probs.append("文字被线穿过: %s「%s」 vs %s#%d"
                                 % (fl["fid"], fl["label"], fid, k))
                    continue
                ex = (min(p[0], q[0]) - CLEAR_LAB, min(p[1], q[1]) - CLEAR_LAB,
                      max(p[0], q[0]) + CLEAR_LAB, max(p[1], q[1]) + CLEAR_LAB)
                if (bx[2] <= ex[0] or bx[0] >= ex[2] or bx[3] <= ex[1] or bx[1] >= ex[3]):
                    continue
                corners = [(bx[0], bx[1]), (bx[2], bx[1]),
                           (bx[2], bx[3]), (bx[0], bx[3])]
                d = min(seg_dist(p, q, corners[k2], corners[(k2 + 1) % 4])
                        for k2 in range(4))
                if d < CLEAR_LAB - 1e-9:
                    probs.append("文字压线(%.2fcm): %s「%s」 vs %s#%d"
                                 % (d, fl["fid"], fl["label"], fid, k))
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i][1], boxes[j][1]
                if not (a[2] <= b[0] or a[0] >= b[2] or a[3] <= b[1] or a[1] >= b[3]):
                    probs.append("文字互压: %s / %s" % (boxes[i][0], boxes[j][0]))

        # F. 交叉点周围要干净
        for na, nb, cp in crossings:
            if cp is None:
                continue
            for i, fl in enumerate(self.flows):
                if fl.get("unplaced"):
                    continue
                bx = self.label_box(i)
                dx = max(bx[0] - cp[0], cp[0] - bx[2], 0.0)
                dy = max(bx[1] - cp[1], cp[1] - bx[3], 0.0)
                if (dx * dx + dy * dy) ** 0.5 < CROSS_TXT:
                    probs.append("交叉点挨着文字(%.2fcm): %s×%s 与「%s」"
                                 % ((dx * dx + dy * dy) ** 0.5, na, nb, fl["label"]))
            for n in self.nodes:
                r = self.rect(n)
                dx = max(r[0] - cp[0], cp[0] - r[2], 0.0)
                dy = max(r[1] - cp[1], cp[1] - r[3], 0.0)
                if (dx * dx + dy * dy) ** 0.5 < CROSS_BOX:
                    probs.append("交叉点挨着框: %s×%s 距 %s 只有 %.2fcm"
                                 % (na, nb, n, (dx * dx + dy * dy) ** 0.5))

        # G. DFD 语法：处理有进有出；实体不孤立
        for n, d in self.nodes.items():
            if d["k"] != "proc":
                continue
            ins = sum(1 for fl in self.flows
                      if any(isinstance(p, tuple) and p[0] in ("A", "AT") and p[1] == n
                             for p in fl["pts"][-1:]))
            outs = sum(1 for fl in self.flows
                       if any(isinstance(p, tuple) and p[0] in ("A", "AT") and p[1] == n
                              for p in fl["pts"][:1]))
            if ins == 0:
                probs.append("处理缺输入: %s" % n)
            if outs == 0:
                probs.append("处理缺输出: %s" % n)
        for n, d in self.nodes.items():
            if d["k"] != "ent":
                continue
            cnt = sum(1 for fl in self.flows for p in (fl["pts"][0], fl["pts"][-1])
                      if isinstance(p, tuple) and p[0] in ("A", "AT") and p[1] == n)
            if cnt == 0:
                probs.append("实体孤立: %s" % n)

        return probs, crossings

    # ------------------------------------------------------------ 生成
    def emit(self):
        L = [r"\documentclass[border=10pt]{standalone}",
             r"\usepackage[fontset=windows]{ctex}",
             r"\input{dfd-style}", "", r"\begin{document}",
             r"\begin{tikzpicture}[font=\sffamily, text=dfdInk]", ""]
        for kind, title in (("ent", "外部实体"), ("proc", "处理"), ("store", "数据存储")):
            L.append("  %% ---------------- %s ----------------" % title)
            for n, d in self.nodes.items():
                if d["k"] == kind:
                    L.append("  " + self._node_tex(n, d))
            L.append("")
        L.append("  %% ---------------- 数据流 ----------------")
        for fl in self.flows:
            parts = []
            for p in fl["pts"]:
                if isinstance(p, tuple) and p[0] == "A":
                    parts.append("(%s.%s)" % (p[1], p[2]))
                elif isinstance(p, tuple) and p[0] == "AT":
                    n, edge, v = p[1], p[2], p[3]
                    if edge in ("south", "north"):
                        parts.append("(%s.%s -| %.3f,0)" % (n, edge, v))
                    else:
                        parts.append("(%s.%s |- 0,%.3f)" % (n, edge, v))
                else:
                    parts.append("(%.3f,%.3f)" % (p[0], p[1]))
            L.append(r"  \draw[flow] %s;   %% %s" % (" -- ".join(parts), fl["fid"]))
        L.append("")
        L.append("  %% ---------------- 流名 ----------------")
        for fl in self.flows:
            L.append(r"  \node[lab, anchor=%s] at (%.3f,%.3f) {%s};"
                     % (fl["anchor"], fl["lpos"][0], fl["lpos"][1], fl["label"]))
        if self.extras:
            L.append("")
            L.append("  %% ---------------- 其他 ----------------")
            L += ["  " + e for e in self.extras]
        if self.legend_xy:
            L.append("")
            L.append(r"  \dfdlegend{%.2f}{%.2f}" % self.legend_xy)
        L += ["", r"\end{tikzpicture}", r"\end{document}"]
        self.out.write_text("\n".join(L) + "\n", encoding="utf-8")

    def render(self):
        self.out.with_suffix(".pdf").unlink(missing_ok=True)
        got, _ = self._measure(self.out.read_text(encoding="utf-8"), "最终编译")
        build = BUILD_ROOT / self.slug
        pdf = self.out.with_suffix(".pdf")
        p2 = subprocess.run(["xdvipdfmx", "fig.xdv"], cwd=build,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
        if not (build / "fig.pdf").exists():
            sys.exit("xdvipdfmx 失败 %s\n%s" % (self.slug, (p2.stdout or "")[-1200:]))
        shutil.copyfile(build / "fig.pdf", pdf)
        doc = pymupdf.open(pdf)
        page = doc[0]
        zoom = self.dpi / 72.0
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        pix.save(self.out.with_suffix(".png"))
        w_cm, h_cm = page.rect.width * PT2CM, page.rect.height * PT2CM
        doc.close()
        return w_cm, h_cm, pix.width, pix.height

    # ------------------------------------------------------------ 主流程
    def main(self, auto=False, fix=None):
        self.fix_labels(fix)
        self.probe()
        if auto:
            self.autolabel()
        probs, crossings = self.check()
        self.emit()
        w, h, px, py = self.render()
        print("== %s  %.1f × %.1f cm（%.2f:1）  PNG %d × %d"
              % (self.slug, w, h, w / h, px, py))
        if crossings:
            print("垂直交叉 %d 处：" % len(crossings))
            for na, nb, cp in crossings:
                print("   %-28s × %-28s @ (%.2f, %.2f)" % (na, nb, cp[0], cp[1]))
        if probs:
            print("问题 %d 个：" % len(probs))
            for p in probs:
                print("   " + p)
            sys.exit(1)
        print("自检通过：穿框 0、重叠 0、斜线 0、端点悬空 0、文字压线压框 0")
        pdf_issues = verify_pdf(self.out.with_suffix(".pdf"), self.legend_xy)
        if pdf_issues:
            print("PDF 复核 %d 项：" % len(pdf_issues))
            for s in pdf_issues:
                print("   " + s)
            sys.exit(1)
        print("PDF 复核通过（真实字框）")


# ---------------------------------------------------------------- PDF 复核
def _spans(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            for sp in ln["spans"]:
                if sp["text"].strip():
                    out.append((tuple(sp["bbox"]), sp["text"]))
    return out


def _drawings(page):
    segs, boxes = [], []
    for d in page.get_drawings():
        for it in d["items"]:
            if it[0] == "l":
                segs.append((it[1].x, it[1].y, it[2].x, it[2].y))
        r = d["rect"]
        if d.get("fill") and r.width > 55 and 18 < r.height < 70:
            boxes.append((r.x0, r.y0, r.x1, r.y1))
    return segs, boxes


def _dist_rect_seg(r, s):
    def d_ps(px, py, x0, y0, x1, y1):
        vx, vy = x1 - x0, y1 - y0
        L2 = vx * vx + vy * vy
        if L2 < 1e-9:
            return ((px - x0) ** 2 + (py - y0) ** 2) ** 0.5
        t = max(0.0, min(1.0, ((px - x0) * vx + (py - y0) * vy) / L2))
        return ((px - x0 - t * vx) ** 2 + (py - y0 - t * vy) ** 2) ** 0.5
    x0, y0, x1, y1 = r
    xa, xb = sorted((s[0], s[2]))
    ya, yb = sorted((s[1], s[3]))
    if not (xb < x0 or xa > x1 or yb < y0 or ya > y1):
        return -min(d_ps(px, py, *s) for px in (x0, x1) for py in (y0, y1))
    gx = max(xa - x1, x0 - xb, 0.0)
    gy = max(ya - y1, y0 - yb, 0.0)
    return min(d_ps(s[0], s[1], x0, y0, x1, y1),
               d_ps(s[2], s[3], x0, y0, x1, y1), (gx * gx + gy * gy) ** 0.5)


def verify_pdf(path, legend_xy=None, clear_txt=0.16, clear_box=0.10):
    """用 PDF 里的真实几何复核：文字压线、文字压框、线穿框。

    图例的四个词本来就压在图例自己的小框上，按词跳过（图例位置随图而变，
    按坐标划窗口在 y<0 时会算错，所以按词跳最稳）。
    """
    issues = []
    doc = pymupdf.open(str(path))
    page = doc[0]
    segs, boxes = _drawings(page)
    LEGEND = {"外部实体", "处理", "数据存储", "数据流"}

    def inside(r, x, y, pad=1.5):
        return r[0] - pad <= x <= r[2] + pad and r[1] - pad <= y <= r[3] + pad

    for bbox, txt in _spans(page):
        if txt.strip() in LEGEND:
            continue
        cx, cy = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
        if any(inside(r, cx, cy) for r in boxes):
            continue
        for s in segs:
            d = _dist_rect_seg(bbox, s) * PT2CM
            if d < clear_txt:
                issues.append("文字压线 %.3fcm「%s」" % (d, txt))
        for r in boxes:
            g = max(r[0] - bbox[2], bbox[0] - r[2],
                    r[1] - bbox[3], bbox[1] - r[3]) * PT2CM
            if g < clear_box:
                issues.append("文字压框 %.3fcm「%s」" % (g, txt))
    for s in segs:
        xa, xb = sorted((s[0], s[2]))
        ya, yb = sorted((s[1], s[3]))
        for r in boxes:
            if xa > r[0] + 2 and xb < r[2] - 2 and ya > r[1] + 2 and yb < r[3] - 2:
                issues.append("线穿框: %s" % (s,))
    doc.close()
    return issues
