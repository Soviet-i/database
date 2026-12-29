# -*- coding: utf-8 -*-
"""正交自动布线器 —— 给每条流挑一条折线，目标：不穿框、不重叠、不贴线、少交叉。

为什么要它：图 6-3／6-4／6-9 拆成两半后，每张仍有 17～29 条流。手工给每条算通道
的 y／x，改一处就牵连一片，来回试二十遍还不一定收敛。这里把"挑通道"变成打分：
候选 ＝ 端口候选 × 通道池，逐条试，取罚分最小的那条；再对仍有交叉的流做
rip-up & reroute 几轮。

三条端口合法性从几何里推出来，不靠人记：
· 从北边出去的流，下一个点必须在框上方；从西边出去的必须在左边（南、东同理）；
· 进入北边的流，前一个点必须在框上方（否则那一段是从框里穿出来的）；
· 这两种情况合起来就是"第一／最后一段必须朝框外走"，一个点积就判掉。
端口还自动躲开圆角和椭圆柱的弧（安全区与 dfd_lib.check() 同一套公式），
所以布线器挑出来的端口不会在自检里报"贴角/贴弧"。

用法（见 6-3a.py）：

    r = Router(f, hchan=Router.ladder(0.60, 16.20, 0.10),
                  vchan=Router.ladder(0.60, 29.00, 0.10))
    r.flow("E1→P2.1", "排考方案与班级范围",
           src=("e1", "south", [0.70, 1.00, 1.30]),
           dst=("p21", "west", [8.70, 8.90, 9.10]))
    r.run()
    f.main(auto=True)

端口三元组是（节点名, 边, 沿边的绝对坐标表）。给两三个候选让布线器自己挑；
实在要手工指定折线时用 pts=[...] 绕过布线器。
"""
from dfd_lib import (CLEAR_SEG, CROSS_BOX, cross_point, seg_dist, seg_rect,
                     seg_seg)

REJECT = 1e9
CROSS_PEN = 12.0        # 一处垂直交叉的罚分（比多走 6cm 还贵，所以宁绕不交）
BOX_NEAR = 60.0         # 交叉点离框太近，额外罚
GAP_PEN = 1.5           # 平行线挤在一起的软罚：给流名让出白边
BEND_PEN = 0.25
LEN_PEN = 0.03
OUT = {"north": (0.0, 1.0), "south": (0.0, -1.0),
       "east": (1.0, 0.0), "west": (-1.0, 0.0)}


class Router:
    def __init__(self, f, hchan=(), vchan=()):
        self.f = f
        # 端口要落进"安全区"，而安全区是用实测外框算的——所以先把框量一遍。
        # 这时还没有流，探针只量框，很快；f.main() 里再量一遍带流名的。
        f.probe()
        self.h = list(hchan)
        self.v = list(vchan)
        self.specs = []
        self.routes = {}          # fid -> [端口元组/坐标]（交给 f.flow 用）
        self.xy = {}              # fid -> [(x, y)]（布线打分用）
        self.fixed = {}           # fid -> [pts]（手工指定）

    # ------------------------------------------------------------------ 通道池
    @staticmethod
    def ladder(lo, hi, step=0.10):
        """等距通道池。lo/hi 可以反着给。"""
        lo, hi = min(lo, hi), max(lo, hi)
        n = int(round((hi - lo) / step)) + 1
        return [round(lo + i * step, 4) for i in range(n)]

    # ------------------------------------------------------------------ 登记
    def flow(self, fid, label, src=None, dst=None, fix=None, pts=None, hlim=None):
        """登记一条流。

        src/dst ＝ (节点, 边, [沿边坐标…])；pts 给定时直接用它；
        hlim ＝ (lo, hi) 把这条流的通道限制在某个高度带里——同一张图上
        "往左去的一组走低层、往右去的一组走高层"这种分工，靠它来钉死，
        否则贪心布线会把两组混在同一层、交叉一大堆。
        """
        self.specs.append(dict(fid=fid, label=label, src=src, dst=dst,
                               fix=fix, pts=pts, hlim=hlim))

    # ------------------------------------------------------------------ 端口
    def _safe(self, n, edge):
        """同 dfd_lib.check()：返回该边可用的坐标区间（已躲开圆角与椭圆弧）。"""
        x0, y0, x1, y1 = self.f.rect(n)
        k = self.f.nodes[n]["k"]
        if edge in ("south", "north"):
            lo, hi = x0, x1
            safe = 0.30 if k == "proc" else (0.02 if k == "ent"
                                             else (x1 - x0) / 2 - 0.55)
        else:
            lo, hi = y0, y1
            safe = 0.30 if k == "proc" else (
                0.02 if k == "ent" else 0.085 * (y1 - y0) + 0.02)
        return lo + safe, hi - safe

    def _ports(self, spec):
        """把 (节点, 边, [候选坐标]) 展开成端口元组表，越界的候选直接丢掉。

        允许写成一组备选边：[(n, "south", [...]), (n, "west", [...])]，
        布线器会一起挑——同一个处理从南边进还是从西边进，让它按交叉数决定。
        """
        alts = [spec] if isinstance(spec[0], str) else list(spec)
        out = []
        for n, edge, offs in alts:
            lo, hi = self._safe(n, edge)
            got = [self.f.at(n, edge, float(v)) for v in offs
                   if lo - 1e-9 <= float(v) <= hi + 1e-9]
            if not got:   # 整条边的候选都越界，说明作者给的候选本身错了
                raise SystemExit("端口候选全越界：%s.%s 安全区 %.2f~%.2f，给的是 %s"
                                 % (n, edge, lo, hi, offs))
            out += got
        return out

    def slot(self, n, edge, k, i, inset=0.02):
        """节点 n 的 edge 上均分 k 个槽位，返回第 i 个（已躲开圆角／椭圆弧）。

        同一盒子同一条边上有 k 条流时，作者只要写 i=0..k-1，端口就一定落在安全区里
        且互不重叠——不用再去猜"这个框到底有多宽"。
        """
        lo, hi = self._safe(n, edge)
        lo, hi = lo + inset, hi - inset
        if k <= 1 or hi <= lo:
            return [(lo + hi) / 2]
        return [round(lo + (hi - lo) * i / (k - 1), 3)]

    # ------------------------------------------------------------------ 候选折线
    def _ends_ok(self, pts):
        """首段、末段是否朝框外走（这条一过，端点就一定咬在框的外侧）。"""
        f = self.f
        p0, p1 = f.P(pts[0]), f.P(pts[1])
        d = OUT[pts[0][2]]
        if (p1[0] - p0[0]) * d[0] + (p1[1] - p0[1]) * d[1] <= 1e-6:
            return False
        pn, pm = f.P(pts[-1]), f.P(pts[-2])
        d = OUT[pts[-1][2]]
        if (pm[0] - pn[0]) * d[0] + (pm[1] - pn[1]) * d[1] <= 1e-6:
            return False
        return True

    def _cands(self, a, b, hlim=None, vlim=None):
        f = self.f
        xa, ya = f.P(a)
        xb, yb = f.P(b)
        va = a[2] in ("north", "south")
        vb = b[2] in ("north", "south")
        loh, hih = hlim if hlim else (-1e9, 1e9)
        lov, hiv = vlim if vlim else (-1e9, 1e9)

        def in_r(u, lo, hi):
            return lo - 1e-9 <= u <= hi + 1e-9

        def cut(ladder, span, lo=-1e9, hi=1e9):
            return [u for u in self._in(ladder, span) if in_r(u, lo, hi)]

        out = []
        if va and vb:
            if abs(xa - xb) < 1e-9:
                out.append([a, b])
            for y in cut(self.h, self._span(a[2], b[2], ya, yb), loh, hih):
                out.append([a, (xa, y), (xb, y), b])
        elif (not va) and (not vb):
            if abs(ya - yb) < 1e-9:
                out.append([a, b])
            for x in cut(self.v, self._span(a[2], b[2], xa, xb), lov, hiv):
                out.append([a, (x, ya), (x, yb), b])
        else:
            # 一竖一横：一个拐角就够（绝大多数情况走这条）
            out.append([a, (xa, yb), b] if va else [a, (xb, ya), b])
            # 拐角被挡时，允许"竖—横—竖—横"绕一下，只在端点附近找通道
            hs = cut(self.h, (min(ya, yb) - 1.2, max(ya, yb) + 1.2), loh, hih)[::2][:12]
            vs = cut(self.v, (min(xa, xb) - 1.2, max(xa, xb) + 1.2), lov, hiv)[::2][:12]
            for y in hs:
                for x in vs:
                    out.append([a, (xa, y), (x, y), (x, yb), b] if va else
                               [a, (x, ya), (x, y), (xb, y), b])
        return out

    @staticmethod
    def _span(ea, eb, ua, ub):
        """两端端口的方向决定通道必须落在哪一段开区间内（空区间＝无解）。

        每个端口给一条不等式：朝上／朝右开的边走 lo（通道要比它更外），
        朝下／朝左开的边走 hi。两条一夹就是通道的合法区间。
        """
        lo, hi = -1e9, 1e9
        for e, u in ((ea, ua), (eb, ub)):
            if e in ("north", "east"):
                lo = max(lo, u)
            else:
                hi = min(hi, u)
        return (lo, hi)

    @staticmethod
    def _in(ladder, span):
        lo, hi = span
        if lo >= hi:
            return []
        import bisect
        i = bisect.bisect_right(ladder, lo)
        j = bisect.bisect_left(ladder, hi)
        return ladder[i:j]

    # ------------------------------------------------------------------ 打分
    def _score(self, pts, fid):
        """pts 必须是 (x, y) 表（布线器内部一律用数值坐标比较）。"""
        f = self.f
        if len(pts) < 2:
            return REJECT
        segs = list(zip(pts[:-1], pts[1:]))
        pen = 0.0
        for p, q in segs:
            if abs(p[0] - q[0]) < 1e-9 and abs(p[1] - q[1]) < 1e-9:
                return REJECT
            if abs(p[0] - q[0]) > 1e-6 and abs(p[1] - q[1]) > 1e-6:
                return REJECT
            for n in f.nodes:
                if seg_rect(p, q, f.rect(n)):
                    return REJECT
            pen += LEN_PEN * (abs(p[0] - q[0]) + abs(p[1] - q[1]))
        for p, q in segs:
            ph = abs(p[1] - q[1]) < 1e-9
            for ofid, opts in self.xy.items():
                if ofid == fid:
                    continue
                for s, t in zip(opts[:-1], opts[1:]):
                    r = seg_seg(p, q, s, t)
                    if r == "overlap":
                        return REJECT
                    if r == "cross":
                        pen += CROSS_PEN
                        cp = cross_point(p, q, s, t)
                        if cp is None:
                            continue
                        for n in f.nodes:
                            rr = f.rect(n)
                            dx = max(rr[0] - cp[0], cp[0] - rr[2], 0.0)
                            dy = max(rr[1] - cp[1], cp[1] - rr[3], 0.0)
                            if (dx * dx + dy * dy) ** 0.5 < CROSS_BOX + 0.10:
                                pen += BOX_NEAR
                        continue
                    d = seg_dist(p, q, s, t)
                    if d < CLEAR_SEG:
                        pen += (CLEAR_SEG - d) * 8000
                        continue
                    # 平行且投影重叠：挤得越近越难放流名，给一点软罚
                    if ph == (abs(s[1] - t[1]) < 1e-9) and d < 0.70:
                        if ph:
                            ov = (min(p[0], q[0]), max(p[0], q[0]),
                                  min(s[0], t[0]), max(s[0], t[0]))
                        else:
                            ov = (min(p[1], q[1]), max(p[1], q[1]),
                                  min(s[1], t[1]), max(s[1], t[1]))
                        if min(ov[1], ov[3]) - max(ov[0], ov[2]) > 1e-6:
                            pen += GAP_PEN * (0.70 - d)
        pen += BEND_PEN * (len(pts) - 2)
        return pen

    def _best(self, spec):
        if spec.get("pts"):
            return spec["pts"], 0.0
        best, bpen = None, REJECT
        for a in self._ports(spec["src"]):
            for b in self._ports(spec["dst"]):
                for c in self._cands(a, b, spec.get("hlim"), spec.get("vlim")):
                    if not self._ends_ok(c):
                        continue
                    p = self._score(self.f.PS(c), spec["fid"])
                    if p < bpen:
                        best, bpen = c, p
        if best is None:
            raise SystemExit("布线失败：%s（%s→%s）没有合法折线"
                             % (spec["fid"], spec["src"][0], spec["dst"][0]))
        return best, bpen

    # ------------------------------------------------------------------ 求解
    def _put(self, fid, pts):
        self.routes[fid] = pts
        self.xy[fid] = self.f.PS(pts)

    def run(self, passes=4, verbose=True):
        order = list(self.specs)
        for s in order:
            pts, _ = self._best(s)
            self._put(s["fid"], pts)
        for k in range(passes):
            changed = 0
            for s in order:
                if s.get("pts"):
                    continue
                fid = s["fid"]
                old, oldxy = self.routes[fid], self.xy[fid]
                oldpen = self._score(oldxy, fid)
                del self.routes[fid], self.xy[fid]
                new, newpen = self._best(s)
                if newpen < oldpen - 1e-6:
                    self._put(fid, new)
                    changed += 1
                else:
                    self.routes[fid], self.xy[fid] = old, oldxy
            if verbose:
                print("布线第 %d 轮：%d 条改动，交叉 %d 处"
                      % (k + 1, changed, self.crossings()))
            if not changed:
                break
        for s in self.specs:
            self.f.flow(s["fid"], s["label"], self.routes[s["fid"]],
                        (0, 0), fix=s.get("fix"))
        return self

    def dump(self, path=None):
        """把每条流的实际折线和全部交叉点打出来（调图时用 DFD_DUMP=1 打开）。"""
        from pathlib import Path
        L = []
        for s in self.specs:
            L.append("%-18s %s" % (s["fid"],
                                   " ".join("(%.2f,%.2f)" % p
                                            for p in self.xy[s["fid"]])))
        segs = []
        for fid, pts in self.xy.items():
            segs += [(fid, p, q) for p, q in zip(pts[:-1], pts[1:])]
        L.append("--- 交叉 %d 处 ---" % self.crossings())
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                if segs[i][0] == segs[j][0]:
                    continue
                if seg_seg(segs[i][1], segs[i][2],
                           segs[j][1], segs[j][2]) == "cross":
                    cp = cross_point(segs[i][1], segs[i][2],
                                     segs[j][1], segs[j][2])
                    L.append("%-18s × %-18s (%.2f,%.2f)"
                             % (segs[i][0], segs[j][0], cp[0], cp[1]))
        txt = "\n".join(L)
        if path:
            Path(path).write_text(txt, encoding="utf-8")
        return txt

    def crossings(self):
        segs = []
        for fid, pts in self.xy.items():
            segs += [(fid, p, q) for p, q in zip(pts[:-1], pts[1:])]
        n = 0
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                if segs[i][0] == segs[j][0]:
                    continue
                if seg_seg(segs[i][1], segs[i][2],
                           segs[j][1], segs[j][2]) == "cross":
                    n += 1
        return n
