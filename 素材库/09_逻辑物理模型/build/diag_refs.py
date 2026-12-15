# -*- coding: utf-8 -*-
"""体检：连线穿框、斜段、端点离框。PDM 与 LDM 都支持。

用法：python build/diag_refs.py <model.pdm|model.ldm>
"""
import re
import sys
from pathlib import Path

NUM = r'-?\d+'


def parse_points(text):
    return [(int(x), int(y)) for x, y in re.findall(rf'\(({NUM}),({NUM})\)', text)]


def main():
    text = Path(sys.argv[1]).read_text(encoding='utf-8')
    ldm = '<c:LogicalDiagrams>' in text
    box_tag, link_tag = ('EntitySymbol', 'RelationshipSymbol') if ldm else ('TableSymbol', 'ReferenceSymbol')
    obj_tag = 'Entity' if ldm else 'Table'

    symbols = {}
    for m in re.finditer(rf'<o:{box_tag} Id="(\w+)">(.*?)</o:{box_tag}>', text, re.S):
        body = m.group(2)
        rect = [int(v) for v in re.findall(NUM, re.search(r'<a:Rect>(.*?)</a:Rect>', body, re.S).group(1))]
        ref = re.search(rf'<c:Object>\s*<o:{obj_tag} Ref="(\w+)"', body).group(1)
        x1, y1, x2, y2 = rect
        symbols[m.group(1)] = (ref, (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)))

    def inside(point, rect, pad=1):
        x, y = point
        x1, y1, x2, y2 = rect
        return x1 + pad < x < x2 - pad and y1 + pad < y < y2 - pad

    def seg_cross(a, b, rect):
        (x1, y1), (x2, y2) = a, b
        steps = max(2, int(max(abs(x2 - x1), abs(y2 - y1)) // 60) + 2)
        for i in range(1, steps):
            if inside((x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps), rect):
                return True
        return False

    crossing = skew = floating = total = 0
    worst = []
    for m in re.finditer(rf'<o:{link_tag} Id="(\w+)">(.*?)</o:{link_tag}>', text, re.S):
        body = m.group(2)
        total += 1
        pts = parse_points(re.search(r'<a:ListOfPoints>(.*?)</a:ListOfPoints>', body, re.S).group(1))
        src = re.search(rf'<c:SourceSymbol>\s*<o:{box_tag} Ref="(\w+)"', body).group(1)
        dst = re.search(rf'<c:DestinationSymbol>\s*<o:{box_tag} Ref="(\w+)"', body).group(1)
        own = {symbols[src][0], symbols[dst][0]}
        if any(p[0] != q[0] and p[1] != q[1] for p, q in zip(pts, pts[1:])):
            skew += 1
        for point, sym in ((pts[0], src), (pts[-1], dst)):
            x1, y1, x2, y2 = symbols[sym][1]
            near = min(abs(point[0] - x1), abs(point[0] - x2), abs(point[1] - y1), abs(point[1] - y2))
            if near > 400:
                floating += 1
        hits = []
        for p, q in zip(pts, pts[1:]):
            for sid, (ref, rect) in symbols.items():
                if ref in own:
                    continue
                if seg_cross(p, q, rect):
                    hits.append(ref)
                    break
        if hits:
            crossing += 1
            worst.append((m.group(1), len(hits), hits[:3]))
    print(f'{Path(sys.argv[1]).name}: refs={total} 穿框={crossing} 斜段={skew} 端点离框={floating}')
    for item in worst[:6]:
        print('   ', item)


if __name__ == '__main__':
    main()
