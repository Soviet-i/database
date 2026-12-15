# -*- coding: utf-8 -*-
"""试探：把连线端点吸附到表框边，看 PD 是否就不再重算折线。"""
import re
from pathlib import Path

SOURCE = Path('模型/教务系统物理模型.pdm')
TARGET = Path('build/试/v_snap.pdm')
text = SOURCE.read_text(encoding='utf-8')

rects = {}
for m in re.finditer(r'<o:TableSymbol Id="(\w+)">(.*?)</o:TableSymbol>', text, re.S):
    body = m.group(2)
    x1, y1, x2, y2 = (int(v) for v in re.search(
        r'<a:Rect>\(\((-?\d+),(-?\d+)\),\s*\((-?\d+),(-?\d+)\)\)</a:Rect>', body).groups())
    ref = re.search(r'<c:Object>\s*<o:Table Ref="(\w+)"', body).group(1)
    rects[m.group(1)] = (ref, min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))


def snap(point, other, rect):
    """point 贴到 rect 边上；other 是相邻折点，保证首段与边垂直。"""
    _, x0, y0, x1, y1 = rect
    px, py = point
    ox, oy = other
    if oy == py:                       # 首段水平 → 左右边
        if ox > px:
            return (x1, min(max(py, y0 + 2), y1 - 2))
        return (x0, min(max(py, y0 + 2), y1 - 2))
    if ox == px:                       # 首段竖直 → 上下边
        if oy > py:
            return (min(max(px, x0 + 2), x1 - 2), y1)
        return (min(max(px, x0 + 2), x1 - 2), y0)
    return point


def fix(match):
    body = match.group(0)
    pts = [(int(x), int(y)) for x, y in re.findall(
        r'\((-?\d+),(-?\d+)\)', re.search(r'<a:ListOfPoints>(.*?)</a:ListOfPoints>', body, re.S).group(1))]
    src = re.search(r'<c:SourceSymbol>\s*<o:TableSymbol Ref="(\w+)"', body).group(1)
    dst = re.search(r'<c:DestinationSymbol>\s*<o:TableSymbol Ref="(\w+)"', body).group(1)
    if len(pts) >= 2:
        pts[0] = snap(pts[0], pts[1], rects[src])
        pts[-1] = snap(pts[-1], pts[-2], rects[dst])
    new = '((%d,%d)' % pts[0] + ''.join(',(%d,%d)' % p for p in pts[1:]) + ')'
    return re.sub(r'<a:ListOfPoints>.*?</a:ListOfPoints>',
                  f'<a:ListOfPoints>{new}</a:ListOfPoints>', body, flags=re.S)


text = re.sub(r'<o:ReferenceSymbol.*?</o:ReferenceSymbol>', fix, text, flags=re.S)
TARGET.write_text(text, encoding='utf-8', newline='')
print('written', TARGET)
