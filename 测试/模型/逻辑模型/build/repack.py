# -*- coding: utf-8 -*-
"""把逻辑模型的实体框重排成一屏 16:9 的版面（去掉分域外框）。

规则：
  1. 画布按 16:9 定，实体框按列堆叠，尽量不留白；
  2. 同一个域的框连成一片，域从左到右排，最大的几个域落在中间；
  3. 域内按连接度从高到低排，联系多的框靠近图中心；
  4. 框与框留几格过道（`--gap`，默认 6 格 2400 单位），留宽了线更好走。

用法：python build/repack.py <源.ldm> <目标.ldm> [--gap 6]
"""
import argparse
import re
import sys
from pathlib import Path

CELL = 400
RECT = (r'<a:Rect>\(\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s*,\s*'
        r'\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s*\)\s*</a:Rect>')
# 九个域的填充色，按图上的出现顺序编号
DOMAIN = {
    '16181982': 1,   # ① 组织与人员
    '13431551': 2,   # ② 课程与选课
    '16247773': 3,   # ③ 成绩
    '15523812': 4,   # ④ 考试
    '14348258': 5,   # ⑤ 学籍
    '15592941': 6,   # ⑥ 教室与时间资源
    '14083324': 7,   # ⑦ 毕业设计
    '14869243': 8,   # ⑧ 评教
    '15921906': 9,   # ⑨ 审批与审计
}
# 域的左右顺序先空着，按各域的总连接度从中间向两边摆（见 main 里的排序）


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    parser.add_argument('--gap', type=int, default=6, help='框与框之间的过道，单位是 400')
    options = parser.parse_args()
    source, target, GAP = options.source, options.target, options.gap * CELL
    text = source.read_text(encoding='utf-8')

    names = {}
    for match in re.finditer(r'<o:Entity Id="(\w+)">(.*?)</o:Entity>', text, re.S):
        name = re.search(r'<a:Name>([^<]*)</a:Name>', match.group(2))
        if name:
            names[match.group(1)] = name.group(1)

    items = []
    for match in re.finditer(r'<o:EntitySymbol Id="(\w+)">(.*?)</o:EntitySymbol>', text, re.S):
        body = match.group(2)
        rect = re.search(RECT, body)
        if not rect:
            raise SystemExit(f'{match.group(1)} 没有 Rect')
        x1, y1, x2, y2 = (int(v) for v in rect.groups())
        fill = re.search(r'<a:FillColor>(\d+)</a:FillColor>', body)
        ref = re.search(r'<c:Object>\s*<o:Entity Ref="(\w+)"', body)
        items.append(dict(
            sid=match.group(1),
            name=names.get(ref.group(1), '?') if ref else '?',
            w=abs(x2 - x1), h=abs(y2 - y1),
            domain=DOMAIN.get(fill.group(1), 0) if fill else 0))

    degree = {item['sid']: 0 for item in items}
    domain_of = {item['sid']: item['domain'] for item in items}
    crossing = {}                     # 域与域之间的连线数
    for match in re.finditer(r'<o:RelationshipSymbol Id="\w+">(.*?)</o:RelationshipSymbol>', text, re.S):
        body = match.group(1)
        ends = []
        for tag in ('SourceSymbol', 'DestinationSymbol'):
            ref = re.search(r'<c:' + tag + r'>\s*<o:EntitySymbol Ref="(\w+)"', body)
            if ref and ref.group(1) in degree:
                degree[ref.group(1)] += 1
                ends.append(domain_of[ref.group(1)])
        if len(ends) == 2 and ends[0] != ends[1]:
            key = tuple(sorted(ends))
            crossing[key] = crossing.get(key, 0) + 1

    # 域内顺序：联系多的排前面，落位时更靠近中心
    for item in items:
        item['degree'] = degree[item['sid']]

    # 域的左右顺序：先从最"忙"的域起，再每次挑与本图联系最紧的域接在左端或右端，
    # 这样互相拉线的域挨在一起，图上的线不用横穿全图
    domains = sorted({item['domain'] for item in items})
    busy = {domain: 0 for domain in domains}
    for (first, second), count in crossing.items():
        busy[first] += count
        busy[second] += count
    slots = [max(domains, key=lambda domain: (busy[domain], -domain))]
    while len(slots) < len(domains):
        best = None
        for domain in domains:
            if domain in slots:
                continue
            to_left = sum(crossing.get(tuple(sorted((domain, other))), 0) for other in slots[:1])
            to_right = sum(crossing.get(tuple(sorted((domain, other))), 0) for other in slots[-1:])
            total = sum(crossing.get(tuple(sorted((domain, other))), 0) for other in slots)
            side = 0 if to_left >= to_right else 1
            if best is None or (total, busy[domain]) > (best[0], best[1]):
                best = (total, busy[domain], domain, side)
        _, _, domain, side = best
        if side:
            slots.append(domain)
        else:
            slots.insert(0, domain)
    rank = {domain: index for index, domain in enumerate(slots)}
    print('域顺序', ' '.join(str(d) for d in slots))
    items.sort(key=lambda it: (rank.get(it['domain'], 99), -it['degree'], -it['h']))

    # 逐列填充：每个框按顺序落到当前列，列高超过目标就另起一列。
    # 目标列高用二分法逼近，最后挑宽高比最接近 16:9 的那一档。
    def fill(target_h):
        stacks, current, height = [], [], 0
        for item in items:
            if current and height + item['h'] > target_h:
                stacks.append((current, height))
                current, height = [], 0
            current.append(item)
            height += item['h'] + GAP
        if current:
            stacks.append((current, height))
        return stacks

    def measure(stacks):
        width = sum(max(it['w'] for it in stack) for stack, _ in stacks) + GAP * (len(stacks) - 1)
        height = max(h for _, h in stacks)
        return width, height

    low, high = max(item['h'] for item in items), sum(item['h'] + GAP for item in items)
    best = None
    for _ in range(60):
        middle = (low + high) / 2
        stacks = fill(middle)
        width, height = measure(stacks)
        ratio = width / height
        score = abs(ratio - 16 / 9)
        if best is None or score < best[0]:
            best = (score, stacks, width, height, ratio)
        if ratio > 16 / 9:      # 太宽：每列多装一点，减少列数
            low = middle
        else:                   # 太高：把列压矮，多切几列
            high = middle

    _, stacks, width, height, ratio = best
    columns = len(stacks)

    # 宽高比定死到 16:9：高度不动，把差额摊到列与列的间距上，框本身不拉伸
    column_widths = [max(it['w'] for it in stack) for stack, _ in stacks]
    wanted = round(height * 16 / 9)
    spare = wanted - sum(column_widths)
    gap_x = max(GAP, int(round(spare / (columns - 1) / CELL)) * CELL) if columns > 1 else GAP
    width = sum(column_widths) + gap_x * (columns - 1)
    print(f'{len(items)} 个框、{columns} 列，列间距 {gap_x}，画布 {width}x{height}，'
          f'宽高比 {width / height:.3f}')

    # 落位：x 方向按列累加，y 方向在列内从上往下堆，整体竖直居中；
    # 列内宽的框和窄的框水平居中，左右留出对称的过道
    place = {}
    x = 0
    for stack, stack_h in stacks:
        column_w = max(it['w'] for it in stack)
        y = (height - stack_h) // 2
        for item in stack:
            left = x + (column_w - item['w']) // 2
            place[item['sid']] = (round(left / CELL) * CELL, round(y / CELL) * CELL,
                                  item['w'], item['h'])
            y += item['h'] + GAP
        x += column_w + gap_x

    paper_w = width + 4 * CELL
    paper_h = height + 4 * CELL
    flip = paper_h

    def rewrite(match):
        sid, body = match.group(1), match.group(2)
        if sid not in place:
            return match.group(0)
        x, y, w, h = place[sid]
        # 版面坐标 y 向下，写回时翻成 PD 的 y 向上
        rect = f'<a:Rect>(({x + 2 * CELL},{flip - y}), ({x + 2 * CELL + w},{flip - y - h}))</a:Rect>'
        body = re.sub(RECT, lambda _m: rect, body, count=1)
        return f'<o:EntitySymbol Id="{sid}">' + body + '</o:EntitySymbol>'

    text = re.sub(r'<o:EntitySymbol Id="(\w+)">(.*?)</o:EntitySymbol>', rewrite, text, flags=re.S)

    # 去掉分域外框与标题条
    panels = len(re.findall(r'<o:RectangleSymbol Id="\w+">', text))
    text = re.sub(r'[ \t]*<o:RectangleSymbol Id="\w+">.*?</o:RectangleSymbol>\r?\n?', '',
                  text, flags=re.S)
    print('去掉矩形框', panels)

    # 连线交给 PowerDesigner 现算，拖框时才跟着走
    text = re.sub(r'[ \t]*<a:ListOfPoints>.*?</a:ListOfPoints>(?:\r?\n)?', '', text, flags=re.S)
    text = text.replace('Activate automatic link routing=No', 'Activate automatic link routing=Yes')
    text = re.sub(r'<a:PaperSize>\([^)]*\)</a:PaperSize>',
                  lambda _m: f'<a:PaperSize>({paper_w},{paper_h})</a:PaperSize>', text)
    target.write_text(text, encoding='utf-8', newline='')
    print('写好', target)
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    raise SystemExit(main())
