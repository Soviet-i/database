# -*- coding: utf-8 -*-
"""量流名与流线的"归属距离"：名字离自己那条线多远、离别人那条线多远（17 张全量）。

    python label_audit.py            # 17 张
    python label_audit.py 6-4        # 只量文件名含该串的
    python label_audit.py -v         # 连没问题的也列出来
    python label_audit.py -s 6-4c    # strict：有问题就返回非 0（默认只报告，不阻塞）

判据（图风规范 §二.7）：
  · own   ＝ 流名中心到"它自己那条折线"的距离；
  · other ＝ 到"别的流"的最短距离；
  · other < own          → 歧义：读者会把它挂到别人的线上（最严重）；
  · own > 1.00           → 太远：看不出属于哪条线；
  · other - own < 0.25   → 勉强：基本能认，但瞄一眼容易看错。
脚本里写死的流名（`fix=`／`LABEL_FIX`）与自动排位的结果都会先算好再量，
量的就是最终画进 PDF 的那个位置。
"""
import importlib.util
import sys
from pathlib import Path

from figures import SLUGS as ALL_SLUGS

HERE = Path(__file__).resolve().parent
args = [a for a in sys.argv[1:] if not a.startswith("-")]
verbose = any(a.startswith("-") and "v" in a for a in sys.argv[1:])
SLUGS = [s for s in ALL_SLUGS if not args or any(a in s for a in args)]


def seg_dist(p, q, r):
    """点 r 到线段 pq 的距离。"""
    px, py = p
    qx, qy = q
    rx, ry = r
    dx, dy = qx - px, qy - py
    L2 = dx * dx + dy * dy
    if L2 < 1e-12:
        return ((rx - px) ** 2 + (ry - py) ** 2) ** 0.5
    t = max(0.0, min(1.0, ((rx - px) * dx + (ry - py) * dy) / L2))
    cx, cy = px + t * dx, py + t * dy
    return ((rx - cx) ** 2 + (ry - cy) ** 2) ** 0.5


def load(slug):
    """把图脚本当模块跑一遍，得到"最终位置"的 Fig。"""
    spec = importlib.util.spec_from_file_location(slug.replace("-", "_"), HERE / (slug + ".py"))
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SystemExit:
        pass
    f = mod.f
    src = (HERE / (slug + ".py")).read_text(encoding="utf-8")
    auto = "f.main(auto=True" in src        # 流名靠 autolabel 排的图
    if hasattr(mod, "r"):
        mod.r.run(verbose=False)            # Router 里的流要跑一遍才落到 f.flows
    f.probe()
    if auto:
        f.autolabel(verbose=False)
    f.fix_labels(getattr(mod, "LABEL_FIX", None))
    return f, mod


def audit(slugs, verbose=False):
    """量一遍，返回 (问题条数, 涉及的图数)。"""
    total_bad = bad_figs = 0
    kinds = {"歧义": 0, "太远": 0, "勉强": 0}
    for slug in slugs:
        f, mod = load(slug)
        routes = {i: f.PS(fl["pts"]) for i, fl in enumerate(f.flows)}
        # 写了 LABEL_FIX 但图上没有这条流：明显是改名／删流后忘了同步
        stale = [k for k in (getattr(mod, "LABEL_FIX", {}) or {})
                 if k not in {fl["fid"] for fl in f.flows}]
        fig_bad = []
        for i, fl in enumerate(f.flows):
            lx, ly = fl["lpos"]
            own = min(seg_dist(routes[i][k], routes[i][k + 1], (lx, ly))
                      for k in range(len(routes[i]) - 1))
            other = min((seg_dist(rt[k], rt[k + 1], (lx, ly))
                         for j, rt in routes.items() if j != i
                         for k in range(len(rt) - 1)), default=9.9)
            if other < own:
                verdict = "歧义"
            elif own > 1.00:
                verdict = "太远"
            elif other - own < 0.25:
                verdict = "勉强"
            else:
                verdict = ""
            if verdict:
                fig_bad.append((verdict, fl["fid"], fl["label"], own, other))
            elif verbose:
                fig_bad.append(("", fl["fid"], fl["label"], own, other))
        n_bad = sum(1 for r in fig_bad if r[0])
        total_bad += n_bad
        bad_figs += 1 if n_bad else 0
        for r in fig_bad:
            if r[0]:
                kinds[r[0]] += 1
        pinned = sum(1 for fl in f.flows if fl.get("fixed"))
        tag = "自动 %d／钉位 %d" % (len(f.flows), pinned)
        print("== %-6s 流 %2d 条（%s）%s"
              % (slug, len(f.flows), tag,
                 "  归属有问题 %d 条" % n_bad if n_bad else "  全部清楚"))
        for v, fid, lab, own, other in fig_bad:
            print("   %-4s %-18s %-24s 本线 %.2f 别线 %.2f" % (v, fid, lab[:24], own, other))
        for k in stale:
            print("   ！LABEL_FIX 里的 %s 在图上找不到（改名或删流后没同步）" % k)
    print()
    print("%d 张，%d 条流名归属有问题（%d 张图受影响）"
          % (len(slugs), total_bad, bad_figs))
    print("   歧义 %d 条、太远 %d 条、勉强 %d 条"
          % (kinds["歧义"], kinds["太远"], kinds["勉强"]))
    return total_bad


if __name__ == "__main__":
    n = audit(SLUGS, verbose)
    if n and any(a in ("-s", "--strict") for a in sys.argv[1:]):
        sys.exit(1)          # 默认不阻塞：§二.7 登记了 35 条密度例外，看清单人工判
