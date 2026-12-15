"""用例图版式后处理：参与者等距、用例按声明次序重排、连线拉直、标注避让。

PlantUML 只能把版面交给 Graphviz，结果有四处不合用：
  · 参与者位置被连线重心拖偏，且每条线从角色身上不同位置引出；
  · 框内用例的左右次序由交叉最小化决定，和声明次序（＝ UC 编号次序）无关；
  · 边是样条曲线，绕开节点就拐弯；MuPDF 又不认 stroke-dasharray，转 PNG 后虚线变实线；
  · 框顶到用例行之间没有留白，扇形连线全挤在一条窄带上。

本脚本在 SVG 层重排：参与者按框宽等距；同一行的节点按**声明次序**（.puml 里写的次序）
从左到右等距排开，行由原始 y 坐标分带识别；每条连线重算为直线，端点按下面的规矩定死；
箭头转到新方向；虚线拆成短段；标注加白底并画在最上层；系统框标题挪到框内左上角。

端点规矩（图 3-1～3-6 共用，改图时别破坏）：
  · 参与者 → 用例：一律从角色名下方同一个锚点出发，连到用例椭圆的**顶端点**（cx, cy-ry）；
  · 用例 → 下方子流程：用例一侧固定为**底端点**，子流程一侧落在朝向对方的椭圆边界上；
  · 子流程 → 上方用例（<<extend>>）：箭头落在用例的**底端点**，起点在子流程边界上；
  · 同一行内两个用例之间（如改分 extend 查卷）：两端都落在朝向对方的**左右边界**上，
    并给这一对留出 LABEL_GAP 的间距，好放 <<extend>> 标注。

用法：
    python straighten_svg.py 图.svg          # 原地改，同时留 图.orig.svg 备份
"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

ELEM_RE = re.compile(r'<g id="elem_([^"]+)"([^>]*)>(.*?)</g>', re.S)
LINK_RE = re.compile(r'<g id="link_([^"]*)">.*?</g>', re.S)
PATH_RE = re.compile(r'<path d="([^"]+)"([^>]*)/>')
POLY_RE = re.compile(r'<polygon [^>]*?points="([^"]+)"([^>]*)/>')
TEXT_RE = re.compile(r"<text ([^>]*)>([^<]*)</text>")
ELLIPSE_RE = re.compile(
    r'<ellipse [^>]*?cx="(-?[\d.]+)"[^>]*?cy="(-?[\d.]+)"'
    r'[^>]*?rx="(-?[\d.]+)"[^>]*?ry="(-?[\d.]+)"')
DASH_RE = re.compile(r"stroke-dasharray:([\d.]+)[,\s]+([\d.]+);?")
TRANSFORM_RE = re.compile(r'transform="translate\((-?[\d.]+),(-?[\d.]+)\)"')
CODE_RE = re.compile(r"(M\d|UC-\d\d-\d\d)")

ACTOR_ORDER = ("Admin", "Teacher", "Student")
ACTOR_LEFT, ACTOR_RIGHT = 0.15, 0.85   # 两个及以上的参与者：最左／最右的落点（占框宽）
ACTOR_ANCHOR_DY = 7.0   # 锚点在角色名基线下方多少像素（= 脚下那一点）
LABEL_OFFSET = 9.0
LABEL_GAP = 78.0        # 同一行里要放 <<extend>> 标注的那一对椭圆之间的距离
TOP_SPACE = 40.0        # 框顶到用例行之间额外留出的高度（图更高，连线不挤在一条带上）
BAND_TOL = 60.0         # y 相差多少以内算同一行
MARKER = "<!-- straightened -->"


def _attr(attrs, name):
    m = re.search(r'\b%s="(-?[\d.]+)"' % name, attrs)
    return float(m.group(1)) if m else None


def _boundary(node, toward):
    """椭圆边界上朝 toward 的点。"""
    cx, cy, rx, ry = node["cx"], node["cy"], node["rx"], node["ry"]
    dx, dy = toward[0] - cx, toward[1] - cy
    d = math.hypot(dx, dy)
    if d < 1e-6:
        return cx, cy
    ux, uy = dx / d, dy / d
    scale = 1.0 / math.sqrt((ux / rx) ** 2 + (uy / ry) ** 2)
    return cx + ux * scale, cy + uy * scale


def _top(node):
    return node["cx"], node["cy"] - node["ry"]


def _bottom(node):
    return node["cx"], node["cy"] + node["ry"]


def _is_hub(node):
    """公共子流程／可选分支：UC-00-xx，或没有编号的（名额扣减、审批流转、X1、生成学籍证明）。"""
    code = node["code"] or ""
    return not code or code.startswith("UC-00")


# ------------------------------------------------------------------ 节点解析
def _parse_nodes(svg):
    """读出每个椭圆节点的绝对中心、半径、编号，以及声明次序（决定同一行的左右次序）。"""
    nodes = {}
    for order, m in enumerate(ELEM_RE.finditer(svg)):
        name, attrs, body = m.group(1), m.group(2), m.group(3)
        el = ELLIPSE_RE.search(body)
        if not el:
            continue
        cx, cy, rx, ry = (float(el.group(i)) for i in range(1, 5))
        mt = TRANSFORM_RE.search(attrs)
        tx, ty = (float(mt.group(1)), float(mt.group(2))) if mt else (0.0, 0.0)
        node = {"cx": cx + tx, "cy": cy + ty, "rx": rx, "ry": ry,
                "name": name, "tx": tx, "ty": ty, "actor": False, "order": order}
        if rx <= 9 and ry <= 9:  # 小家伙 = 参与者小人的头
            t = TEXT_RE.search(body)
            if t:
                node["actor"] = True
                node["label_y"] = ty + (_attr(t.group(1), "y") or cy + 40)
        code = CODE_RE.search(re.sub(r"<[^>]+>", " ", body))
        node["code"] = code.group(1) if code else None
        nodes[name] = node
    return nodes


def _translate(node, dx, dy, svg):
    """平移节点：改写 <g> 上的 translate，并把 cx／cy 换成新坐标。"""
    if abs(dx) < 0.01 and abs(dy) < 0.01:
        return svg
    old = re.search(r'<g id="elem_%s"[^>]*>' % re.escape(node["name"]), svg).group(0)
    node["tx"] += dx
    node["ty"] += dy
    node["cx"] += dx
    node["cy"] += dy
    rest = TRANSFORM_RE.sub("", old[len('<g id="elem_%s"' % node["name"]):-1])
    new = '<g id="elem_%s" transform="translate(%.2f,%.2f)"%s>' % (
        node["name"], node["tx"], node["ty"], rest)
    return svg.replace(old, new, 1)


def _cluster_box(svg):
    """系统框的 (左, 宽)；一张图只有一个框。

    PlantUML 的 rect 属性按字母序排（fill/height/rx/ry/style/width/x/y），
    x 写在 width 之后，且还有 rx／ry 这种带 x／y 的属性名，所以先取整条 rect 再按属性名读。
    """
    m = re.search(r'<g id="cluster_[^"]*"[^>]*>.*?(<rect [^>]*/>)', svg, re.S)
    if not m:
        return (None, None)
    return (_attr(m.group(1), "x"), _attr(m.group(1), "width"))


def _bands(nodes):
    """把非角色节点按 y 分带：一带就是图里的一行（用例行、子流程行）。"""
    items = sorted((n for n in nodes.values() if not n["actor"]),
                   key=lambda n: (n["cy"], n["order"]))
    bands = []
    for n in items:
        for band in bands:
            if abs(band[0]["cy"] - n["cy"]) <= BAND_TOL:
                band.append(n)
                break
        else:
            bands.append([n])
    return bands


def _wide_pairs(svg, nodes, bands):
    """同一行里由虚线相连的两个节点：要给这一对留出放标注的间距。"""
    band_of = {n["name"]: i for i, band in enumerate(bands) for n in band}
    pairs = set()
    for m in LINK_RE.finditer(svg):
        parts = m.group(1).split("_")
        na, nb = nodes.get(parts[0]), nodes.get(parts[-1])
        if not na or not nb or na["actor"] or nb["actor"]:
            continue
        if band_of.get(na["name"]) != band_of.get(nb["name"]):
            continue
        if DASH_RE.search(m.group(0)):
            pairs.add(frozenset((na["name"], nb["name"])))
    return pairs


def _spread(items, wide):
    """一行内按声明次序等距排开：要放标注的那一对留 LABEL_GAP，其余均分剩余宽度。"""
    moves = {n["name"]: 0.0 for n in items}
    if len(items) < 2:
        return moves
    left = min(n["cx"] - n["rx"] for n in items)
    right = max(n["cx"] + n["rx"] for n in items)
    widths = [2 * n["rx"] for n in items]
    need = [LABEL_GAP if frozenset((items[i]["name"], items[i + 1]["name"])) in wide else 0.0
            for i in range(len(items) - 1)]
    free = sum(1 for g in need if not g)
    base = ((right - left - sum(widths) - sum(need)) / free) if free else 0.0
    base = max(base, 6.0)
    gaps = [g or base for g in need]
    x = (left + right - sum(widths) - sum(gaps)) / 2
    for i, (node, w) in enumerate(zip(items, widths)):
        moves[node["name"]] = x + w / 2 - node["cx"]
        x += w + (gaps[i] if i < len(gaps) else 0.0)
    return moves


def layout_nodes(svg, nodes):
    """参与者等距，各行按声明次序重排。"""
    bx, bw = _cluster_box(svg)
    actors = [n for n in nodes.values() if n["actor"]]
    actors.sort(key=lambda n: (ACTOR_ORDER.index(n["name"]) if n["name"] in ACTOR_ORDER else 9,
                               n["order"]))
    if actors and bw is not None:
        if len(actors) == 1:
            targets = [bx + bw * 0.5]
        else:
            step = (ACTOR_RIGHT - ACTOR_LEFT) / (len(actors) - 1)
            targets = [bx + bw * (ACTOR_LEFT + step * i) for i in range(len(actors))]
        for node, target in zip(actors, targets):
            svg = _translate(node, target - node["cx"], 0, svg)

    bands = _bands(nodes)
    wide = _wide_pairs(svg, nodes, bands)
    for band in bands:
        band.sort(key=lambda n: n["order"])
        moves = _spread(band, wide)
        for node in band:
            svg = _translate(node, moves[node["name"]], 0, svg)
    return svg


def spread_top(svg, nodes):
    """把框内节点整体下移 TOP_SPACE，并把框底边、画布一起加高。

    参与者不动，所以「角色 → 用例」的扇形变长、变缓，不再全挤在框顶那一条窄带里；
    用例行到下方子流程行的间距完全不变（两行一起下移）。
    """
    if not TOP_SPACE:
        return svg
    for node in nodes.values():
        if not node["actor"]:
            svg = _translate(node, 0, TOP_SPACE, svg)
    m = re.search(r'(<g id="cluster_[^"]*"[^>]*>)(.*?)(</g>)', svg, re.S)
    if m:
        body = re.sub(r'(<rect [^>]*?\bheight=")([\d.]+)(")',
                      lambda mm: mm.group(1) + "%.2f" % (float(mm.group(2)) + TOP_SPACE) + mm.group(3),
                      m.group(2), count=1)
        svg = svg.replace(m.group(0), m.group(1) + body + m.group(3), 1)
    # 画布也要跟着长高，否则下移的部分会被裁掉
    head = re.search(r'<svg[^>]*>', svg).group(0)
    new_head = re.sub(r'viewBox="0 0 ([\d.]+) ([\d.]+)"',
                      lambda mm: 'viewBox="0 0 %s %.2f"' % (mm.group(1), float(mm.group(2)) + TOP_SPACE),
                      head)
    new_head = re.sub(r'height="([\d.]+)px"',
                      lambda mm: 'height="%.2fpx"' % (float(mm.group(1)) + TOP_SPACE), new_head)
    new_head = re.sub(r'height:([\d.]+)px',
                      lambda mm: 'height:%.2fpx' % (float(mm.group(1)) + TOP_SPACE), new_head)
    return svg.replace(head, new_head, 1)


# -------------------------------------------------------------------- 连线
def _dash_d(start, stop, on, off):
    """把一条虚线拆成若干短线（MuPDF 不认 stroke-dasharray）。"""
    x0, y0 = start
    x1, y1 = stop
    dx, dy = x1 - x0, y1 - y0
    total = math.hypot(dx, dy)
    if total <= 0:
        return ""
    ux, uy = dx / total, dy / total
    parts, pos = [], 0.0
    while pos < total:
        a, b = pos, min(pos + on, total)
        parts.append("M %.2f,%.2f L %.2f,%.2f" % (x0 + ux * a, y0 + uy * a, x0 + ux * b, y0 + uy * b))
        pos = b + off
    return " ".join(parts)


def _ends(na, nb, m_path):
    """判定 (head, tail)：head 是箭头所指，tail 是起点。

    用例图里参与者只做发起点，箭头永远指向用例，所以只要一端是角色就直接定方向；
    两端都不是角色时看 path 的 id（"X-to-Y" 指 X→Y，"Y-backto-X" 指 Y→X）。
    """
    if na["actor"] != nb["actor"]:
        return (nb, na) if na["actor"] else (na, nb)
    head, tail = nb, na
    m_id = re.search(r'id="([^"]+)"', m_path.group(2))
    if m_id and "-backto-" in m_id.group(1):
        head, tail = na, nb
    return head, tail


def _dashed_ends(tail, head):
    """虚线两端：靠用例那一侧按规矩定死，另一侧按方向落在椭圆边界上。"""
    if abs(tail["cy"] - head["cy"]) <= BAND_TOL:      # 同一行：左右边界对接
        return (_boundary(tail, (head["cx"], head["cy"])),
                _boundary(head, (tail["cx"], tail["cy"])))
    if tail["cy"] < head["cy"]:                        # 用例在上、子流程在下
        start = _bottom(tail)
        return start, _boundary(head, start) if _is_hub(head) else _top(head)
    tip = _bottom(head)                                # 子流程在下、往上指到用例底端
    return _boundary(tail, tip), tip


def _one_link(m, nodes, labels, segs):
    key, link = m.group(1), m.group(0)
    parts = key.split("_")
    na, nb = nodes.get(parts[0]), nodes.get(parts[-1])
    m_path = PATH_RE.search(link)
    if not m_path or not na or not nb:
        return link

    head, tail = _ends(na, nb, m_path)
    if tail["actor"]:
        start, tip = (tail["cx"], tail["label_y"] + ACTOR_ANCHOR_DY), _top(head)
    else:
        start, tip = _dashed_ends(tail, head)
    segs.append((start, tip))

    m_poly = POLY_RE.search(link)
    arrow_len = 10.0 if m_poly else 0.0
    half_w = 3.6
    if arrow_len:
        ux, uy = tip[0] - start[0], tip[1] - start[1]
        n = math.hypot(ux, uy) or 1.0
        ux, uy = ux / n, uy / n
        stop = (tip[0] - ux * arrow_len, tip[1] - uy * arrow_len)
    else:
        ux, uy = 0.0, 0.0
        stop = tip

    attrs = m_path.group(2)
    m_dash = DASH_RE.search(attrs)
    if m_dash:
        d = _dash_d(start, stop, float(m_dash.group(1)), float(m_dash.group(2)))
        attrs = DASH_RE.sub("", attrs)
    else:
        d = "M %.2f,%.2f L %.2f,%.2f" % (start[0], start[1], stop[0], stop[1])
    out = '<path d="%s"%s/>' % (d, attrs)

    if arrow_len:
        nx, ny = -uy, ux
        left = (stop[0] + nx * half_w, stop[1] + ny * half_w)
        right = (stop[0] - nx * half_w, stop[1] - ny * half_w)
        color = "#3A3A3A"
        mfill = re.search(r'fill="([^"]+)"', m_poly.group(0))
        if mfill:
            color = mfill.group(1)
        out += ('<polygon fill="%s" points="%.2f,%.2f %.2f,%.2f %.2f,%.2f" '
                'style="stroke:%s;stroke-width:1.0;"/>' % (
                    color, tip[0], tip[1], left[0], left[1], right[0], right[1], color))

    m_text = TEXT_RE.search(link)
    if m_text and m_text.group(2).strip():
        labels.append({"attrs": m_text.group(1), "label": m_text.group(2),
                       "start": start, "stop": stop, "idx": len(segs) - 1})

    spans = []
    if m_text:
        spans.append((m_text.start(), m_text.end(), ""))
    if m_poly:
        spans.append((m_poly.start(), m_poly.end(), ""))
    spans.append((m_path.start(), m_path.end(), out))
    for a, b, rep in sorted(spans, key=lambda s: s[0], reverse=True):
        link = link[:a] + rep + link[b:]
    return link


def _rect_overlap(a, b):
    dx = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    dy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(0.0, dx) * max(0.0, dy)


def _seg_in_rect(seg, rect, step=3.0):
    """线段是否穿过矩形（沿线取样，够用且比精确求交简单）。"""
    (x0, y0), (x1, y1) = seg
    n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
    for i in range(n + 1):
        px, py = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
        if rect[0] <= px <= rect[0] + rect[2] and rect[1] <= py <= rect[1] + rect[3]:
            return True
    return False


def _rect_hits_ellipse(rect, el, pad=2.0):
    """矩形是否碰到椭圆（按椭圆算，不用外接矩形，标注才敢贴近椭圆）。"""
    cx, cy, rx, ry = el
    px = min(max(cx, rect[0]), rect[0] + rect[2])
    py = min(max(cy, rect[1]), rect[1] + rect[3])
    return ((px - cx) / (rx + pad)) ** 2 + ((py - cy) / (ry + pad)) ** 2 < 1.0


def _place_labels(items, nodes, segs):
    """给每条 <<include>>／<<extend>> 找位置。

    沿线取候选点（含两侧偏移），硬条件是不压椭圆、不压已放的标注；
    软条件是不让别的连线穿过标注框，且尽量靠近目标端（箭头那侧），
    免得标注缩在起点附近、和别的虚线分不清归属。
    """
    ellipses = [(n["cx"], n["cy"], n["rx"], n["ry"]) for n in nodes.values()]
    rects, texts, placed = [], [], []
    for it in items:
        sx, sy = it["start"]
        ex, ey = it["stop"]
        dx, dy = ex - sx, ey - sy
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length, dx / length
        up = -1 if ny > 0 else 1     # 朝画面上方的一侧
        w = _attr(it["attrs"], "textLength") or len(it["label"]) * 7.5
        others = [s for i, s in enumerate(segs) if i != it["idx"]]
        cands = []
        for t in (0.5, 0.62, 0.38, 0.72, 0.28, 0.8, 0.2, 0.88):
            for sgn in (up, -up):
                tx = sx + dx * t + nx * sgn * LABEL_OFFSET
                ty = sy + dy * t + ny * sgn * LABEL_OFFSET + 4.5
                cands.append((tx, ty, (tx - w / 2 - 3, ty - 13, w + 6, 17), t))

        def cost(c):
            rect = c[2]
            if any(_rect_hits_ellipse(rect, e) for e in ellipses):
                return 1e9
            hard = sum(_rect_overlap(rect, o) for o in placed)
            if hard:
                return 1e8 + hard
            crossing = sum(1 for s in others if _seg_in_rect(s, rect))
            # 不压别的线的前提下，尽量靠目标端（箭头那侧），免得缩在起点
            return crossing * 150.0 - 60.0 * c[3]

        best = min(cands, key=cost)
        tx, ty, rect, _ = best
        placed.append(rect)
        attrs_t = it["attrs"]
        if "text-anchor" not in attrs_t:
            attrs_t += ' text-anchor="middle"'
        attrs_t = re.sub(r'\bx="-?[\d.]+"', 'x="%.2f"' % tx, attrs_t, count=1)
        attrs_t = re.sub(r'\by="-?[\d.]+"', 'y="%.2f"' % ty, attrs_t, count=1)
        rects.append('<rect x="%.1f" y="%.1f" width="%.1f" height="17" fill="#FFFFFF"/>'
                     % (rect[0], rect[1], rect[2]))
        texts.append('<text %s>%s</text>' % (attrs_t, it["label"]))
    return "".join(rects), "".join(texts)


def _take_title(svg):
    """把系统框标题从框里拿出来，留到最后画（标题下垫一小块白底）。

    标题挤在框的左上角，扇形连线难免从它身上穿过；最后画 + 贴身白底，
    只会遮住穿过的线的一小截（线陡时不足 10 px），字不会再被线划开。
    返回 (新 svg, 标题组)。
    """
    m = re.search(r'(<g id="cluster_[^"]*"[^>]*>)(.*?)(</g>)', svg, re.S)
    if not m:
        return svg, ""
    rect = re.search(r'<rect [^>]*/>', m.group(2))
    mt = re.search(r"<text ([^>]*)>([^<]*)</text>", m.group(2))
    if not rect or not mt:
        return svg, ""
    bx = _attr(rect.group(0), "x")
    attrs, label = mt.group(1), mt.group(2)
    w = _attr(attrs, "textLength") or len(label) * 13.0
    y = _attr(attrs, "y") or 0.0
    tx = bx + 14
    attrs = re.sub(r'\bx="-?[\d.]+"', 'x="%.1f"' % tx, attrs, count=1)
    attrs = re.sub(r'\btext-anchor="[^"]*"', "", attrs)
    attrs += ' text-anchor="start"'
    group = ('<g id="cluster_title"><rect x="%.1f" y="%.1f" width="%.1f" height="17" fill="#FFFFFF"/>'
             '<text %s>%s</text></g>' % (tx - 3, y - 13, w + 6, attrs, label))
    svg = svg.replace(m.group(0), m.group(1) + m.group(2).replace(mt.group(0), "") + m.group(3), 1)
    return svg, group


def straighten_text(svg: str) -> str:
    nodes = _parse_nodes(svg)
    svg = layout_nodes(svg, nodes)
    svg = spread_top(svg, nodes)
    svg, title = _take_title(svg)
    labels, segs = [], []
    svg = LINK_RE.sub(lambda m: _one_link(m, nodes, labels, segs), svg)
    tail = ""
    if labels:
        rects, texts = _place_labels(labels, nodes, segs)
        tail = '<g id="label_bg">%s</g><g id="label_text">%s</g>' % (rects, texts)
    return svg.replace("</svg>", tail + title + MARKER + "</svg>", 1)


def straighten_file(p: Path, backup: bool = False) -> bool:
    """处理一个 SVG；已经处理过的返回 False（避免二次拆虚线）。"""
    p = Path(p)
    svg = p.read_text(encoding="utf-8")
    if MARKER in svg:
        return False
    if backup:
        p.with_suffix(".orig.svg").write_text(svg, encoding="utf-8")
    p.write_text(straighten_text(svg), encoding="utf-8")
    return True


def main() -> None:
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not files:
        sys.exit("usage: python straighten_svg.py 图.svg [...]")
    backup = "--no-backup" not in sys.argv
    for name in files:
        done = straighten_file(Path(name), backup=backup)
        print(("straightened " if done else "skipped (already straightened) ") + Path(name).name)


if __name__ == "__main__":
    main()
