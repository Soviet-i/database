# -*- coding: utf-8 -*-
"""手工排版之后，按模型里当前的表框位置重排外键连线。

两种用法：
  --free   去掉所有折线。PowerDesigner 打开后自己算线，拖框时线跟着走（会横穿别的框），
           这是手工排版时的状态。
  默认     把每个框吸附到 400 单位网格，用 route2 的 A* 重新走线：只从框边出入、不穿框、
           允许互相交叉，然后把折线写回模型。这是出图时的状态。

用法：
  python build/reroute.py 模型/教务系统逻辑模型-人工排版.ldm --free
  python build/reroute.py 模型/教务系统逻辑模型-人工排版.ldm
  python build/reroute.py 模型/教务系统逻辑模型-人工排版.ldm --out build/试/out.ldm

只处理模型里的第一张图；一张图里放全部表是本目录的惯例。
"""
import argparse
import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import route2 as R2

CELL = R2.CELL
RECT = (r'<a:Rect>\(\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s*,\s*'
        r'\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s*\)\s*</a:Rect>')
PTS = r'<a:ListOfPoints>(.*?)</a:ListOfPoints>'
# 逻辑模型是实体＋联系，物理模型是表＋引用，两者的符号结构一样
KINDS = (('EntitySymbol', 'RelationshipSymbol', 'Entity'), ('TableSymbol', 'ReferenceSymbol', 'Table'))


def snap(value):
    """吸附到 CELL 网格。"""
    return int(round(value / CELL)) * CELL


def read_text(path):
    with path.open(encoding='utf-8', newline='') as handle:
        return handle.read()


def write_text(path, text):
    with path.open('w', encoding='utf-8', newline='') as handle:
        handle.write(text)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('model', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--free', action='store_true',
                        help='只去掉折线，让 PowerDesigner 跟着框重新画（手工排版时用）')
    parser.add_argument('--seed', type=int, default=7)
    parser.add_argument('--crosscost', type=int, default=28, help='走线穿过别的线要付的代价，越大越绕开交叉')
    parser.add_argument('--turncost', type=int, default=29, help='拐弯的代价，越大越少拐弯')
    options = parser.parse_args()

    extension = options.model.suffix.lower()
    if extension not in ('.ldm', '.pdm'):
        raise SystemExit(f'只能处理 .ldm 与 .pdm，收到的是 {options.model.name}')
    kind = KINDS[0] if extension == '.ldm' else KINDS[1]
    boxes, rels, objects = kind

    text = read_text(options.model)
    if options.free:
        text, count = re.subn(r'[ \t]*<a:ListOfPoints>.*?</a:ListOfPoints>(?:\r?\n)?',
                              '', text, flags=re.S)
        # 打开 PD 自己的自动布线：拖框时它会重算连线，线才会跟着走
        text = text.replace('Activate automatic link routing=No', 'Activate automatic link routing=Yes')
        target = options.out or options.model
        write_text(target, text)
        print(f'去掉 {count} 条折线、打开 PowerDesigner 自动布线 -> {target}')
        print('打开后拖框，线会跟着重排；排完再跑一次本脚本（不加 --free）换成脚本算的走线')
        return 0

    out = options.out or options.model.with_name(options.model.stem + '-出图' + extension)

    paper = re.search(r'<a:PaperSize>\((\d+),\s*(\d+)\)</a:PaperSize>', text)
    paper_w, paper_h = (int(paper.group(1)), int(paper.group(2))) if paper else (180000, 200000)

    if not re.search(r'<o:' + boxes, text):
        raise SystemExit(f'模型里没有 {boxes}')

    # 符号 -> 显示名，报错时用得上（PD 图上看到的是名字，不是 o1805）
    names = {}
    for match in re.finditer(r'<o:' + objects + r' Id="(\w+)">(.*?)</o:' + objects + '>', text, re.S):
        name = re.search(r'<a:Name>([^<]*)</a:Name>', match.group(2))
        if name:
            names[match.group(1)] = name.group(1)

    symbols, symbol_names = {}, {}
    for match in re.finditer(r'<o:' + boxes + r' Id="(\w+)">(.*?)</o:' + boxes + '>', text, re.S):
        sid, body = match.group(1), match.group(2)
        backend = re.search(r'<c:Object>\s*<o:' + objects + r' Ref="(\w+)"', body)
        symbol_names[sid] = names.get(backend.group(1), sid) if backend else sid
        rect = re.search(RECT, body)
        if not rect:
            raise SystemExit(f'{symbol_names[sid]} 没有 Rect，先让 PowerDesigner 存一次盘')
        symbols[sid] = tuple(int(v) for v in rect.groups())
    if not symbols:
        raise SystemExit('模型里没有表框')

    panels, panel_rects = {}, []
    for match in re.finditer(r'<o:RectangleSymbol Id="(\w+)">(.*?)</o:RectangleSymbol>', text, re.S):
        rect = re.search(RECT, match.group(2))
        if rect:
            panels[match.group(1)] = tuple(int(v) for v in rect.groups())
            panel_rects.append(panels[match.group(1)])

    # 面板标题条被大框包住，传给 route2 只会重复挡掉一格；只留极大矩形
    boxes_all = list(symbols.values()) + panel_rects
    panels_for_route = [r for r in panel_rects
                        if not any(r is not other and contains(other, r) for other in panel_rects)]

    # 版面坐标 y 向下：保证所有框的 y 不为负，顶部还留出钩子的余量
    flip = max(paper_h, max(max(r[1], r[3]) for r in boxes_all) + 4 * CELL)
    # x 只平移不翻转，让最左边的框离画布左边也有余量；写回时减掉，文件里的坐标不变
    shift = max(0, 8 * CELL - min(min(r[0], r[2]) for r in boxes_all))
    width = max(paper_w, max(max(r[0], r[2]) for r in boxes_all) + shift + 8 * CELL)

    rects, moved = {}, 0
    for sid, (x1, y1, x2, y2) in symbols.items():
        left, right = sorted((x1, x2))
        bottom, top = sorted((y1, y2))
        x, y = snap(left) + shift, snap(flip - top)
        w, h = snap(right) - snap(left), snap(flip - bottom) - y
        if w < CELL or h < CELL:
            raise SystemExit(f'{symbol_names[sid]} 吸附到网格后没有面积了，把它拉大一点')
        if (x - shift, y, w, h) != (left, flip - top, right - left, top - bottom):
            moved += 1
        rects[sid] = (x, y, w, h)

    keys = sorted(rects)
    for index, a in enumerate(keys):
        ax, ay, aw, ah = rects[a]
        for b in keys[index + 1:]:
            bx, by, bw, bh = rects[b]
            if ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
                raise SystemExit(f'{symbol_names[a]} 与 {symbol_names[b]} 的框重叠了，先把它们错开再重排')

    links, missing = [], []
    total = 0
    for match in re.finditer(r'<o:' + rels + r' Id="(\w+)">(.*?)</o:' + rels + '>', text, re.S):
        total += 1
        body = match.group(2)
        source = re.search(r'<c:SourceSymbol>\s*<o:' + boxes + r' Ref="(\w+)"', body)
        dest = re.search(r'<c:DestinationSymbol>\s*<o:' + boxes + r' Ref="(\w+)"', body)
        if not source or not dest or source.group(1) not in rects or dest.group(1) not in rects:
            missing.append(match.group(1))
            continue
        links.append((match.group(1), dest.group(1), source.group(1)))
    if missing:
        raise SystemExit(f'{len(missing)} 条连线找不到两端的框（{", ".join(missing[:3])}…），'
                         f'先让 PowerDesigner 打开并存一次盘再重排')
    if len(links) != total or not links:
        raise SystemExit(f'连线数对不上：模型里 {total} 条，认出 {len(links)} 条')

    panel_boxes = [(min(r[0], r[2]) + shift, flip - max(r[1], r[3]),
                    max(r[0], r[2]) + shift, flip - min(r[1], r[3]))
                   for r in panels_for_route]

    shape = (width, max(y + h for _, y, _, h in rects.values()) + 8 * CELL)
    print(f'{len(rects)} 个框（{moved} 个吸附到网格）、{len(links)} 条连线，画布 {shape[0]}x{shape[1]}')
    paths = R2.route_all(rects, panel_boxes, shape, links, seed=options.seed,
                         turncost=options.turncost, crosscost=options.crosscost)
    report = R2.audit(rects, paths, links)
    print('自检 穿框={through} 斜段={skew} 端点离框={far}'.format(**report))

    def rewrite_link(match):
        sid, body = match.group(1), match.group(2)
        if sid not in paths:
            return match.group(0)
        points = [(x - shift, flip - y) for x, y in reversed(paths[sid])]
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        rect = f'<a:Rect>(({min(xs)},{max(ys)}), ({max(xs)},{min(ys)}))</a:Rect>'
        pts = '(' + ','.join(f'({x},{y})' for x, y in points) + ')'
        body = re.sub(RECT, lambda _m: rect, body, count=1)
        if '<a:ListOfPoints>' in body:
            body = re.sub(PTS, lambda _m: f'<a:ListOfPoints>{pts}</a:ListOfPoints>', body, count=1, flags=re.S)
        else:
            # 手工排版时折线被 --free 取掉了，这里补在框后面
            body = re.sub(r'(<a:Rect>[^<]*</a:Rect>)',
                          lambda m: m.group(1) + f'\r\n      <a:ListOfPoints>{pts}</a:ListOfPoints>',
                          body, count=1)
        return f'<o:{rels} Id="{sid}">' + body + f'</o:{rels}>'

    text = re.sub(r'<o:' + rels + r' Id="(\w+)">(.*?)</o:' + rels + '>', rewrite_link, text, flags=re.S)

    def rewrite_box(match):
        sid, body = match.group(1), match.group(2)
        if sid not in rects:
            return match.group(0)
        x, y, w, h = rects[sid]
        rect = f'<a:Rect>(({x - shift},{flip - y}), ({x - shift + w},{flip - y - h}))</a:Rect>'
        body = re.sub(RECT, lambda _m: rect, body, count=1)
        return f'<o:{boxes} Id="{sid}">' + body + f'</o:{boxes}>'

    text = re.sub(r'<o:' + boxes + r' Id="(\w+)">(.*?)</o:' + boxes + '>', rewrite_box, text, flags=re.S)

    # 页面只按内容的最大坐标扩，不加余量：余量已经在 layout.py 定版面时留过了
    paper_w = max(paper_w, max(max(r[0], r[2]) for r in boxes_all))
    paper_h = max(paper_h, max(max(r[1], r[3]) for r in boxes_all))
    text = re.sub(r'<a:PaperSize>\([^)]*\)</a:PaperSize>',
                  lambda _m: f'<a:PaperSize>({paper_w},{paper_h})</a:PaperSize>', text)
    # 出图这份关掉 PD 的自动布线，否则它可能把脚本算好的折线重算掉
    text = text.replace('Activate automatic link routing=Yes', 'Activate automatic link routing=No')

    problems = [(name, value) for name, value in report.items() if value]
    if problems:
        print('自检没通过（' + '、'.join(f'{name}={value}' for name, value in problems) + '），没有写出成品。'
              '常见原因是框挤得太近、留不出过道，把框错开一点再跑')
        return 1

    # 写完回读一遍，确认每条线都有折线、每个框都落在算好的位置
    out.parent.mkdir(parents=True, exist_ok=True)
    staged = out.with_name(out.name + '.tmp')
    write_text(staged, text)
    check = verify(read_text(staged), boxes, rels, rects, shift, flip, total)
    if check:
        staged.unlink(missing_ok=True)
        print('写出的文件自检失败：' + check + '，没有覆盖旧的成品')
        return 1
    staged.replace(out)
    print(f'写好 {out}')
    return 0


def contains(outer, inner):
    """outer 是否包住 inner（面板外框包住标题条）。"""
    return (min(outer[0], outer[2]) <= min(inner[0], inner[2])
            and min(outer[1], outer[3]) <= min(inner[1], inner[3])
            and max(outer[0], outer[2]) >= max(inner[0], inner[2])
            and max(outer[1], outer[3]) >= max(inner[1], inner[3]))


def verify(text, boxes, rels, rects, shift, flip, expected):
    """回读写出的文件：每条连线都要有折线，每个框都要落在算好的位置。"""
    count = 0
    for match in re.finditer(r'<o:' + rels + r' Id="(\w+)">(.*?)</o:' + rels + '>', text, re.S):
        count += 1
        if '<a:ListOfPoints>' not in match.group(2):
            return f'{match.group(1)} 没有写进折线'
    if count != expected:
        return f'连线数不对：应有 {expected} 条，写出 {count} 条'
    for match in re.finditer(r'<o:' + boxes + r' Id="(\w+)">(.*?)</o:' + boxes + '>', text, re.S):
        if match.group(1) not in rects:
            continue
        rect = re.search(RECT, match.group(2))
        got = tuple(int(v) for v in rect.groups())
        x, y, w, h = rects[match.group(1)]
        want = (x - shift, flip - y, x - shift + w, flip - y - h)
        if got != want:
            return f'{match.group(1)} 的框位置不对：{got} != {want}'
    return ''


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    raise SystemExit(main())
