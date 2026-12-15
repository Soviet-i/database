# -*- coding: utf-8 -*-
"""生成若干变体，用来定位 PD 打开后重算连线的原因。"""
import re
from pathlib import Path

SOURCE = Path('模型/教务系统物理模型.pdm')
OUT = Path('build/试')
text = SOURCE.read_text(encoding='utf-8')


def pad_rect(match):
    body = match.group(0)
    rect = re.search(r'<a:Rect>\(\((-?\d+),(-?\d+)\),\s*\((-?\d+),(-?\d+)\)\)</a:Rect>', body)
    x1, y1, x2, y2 = (int(v) for v in rect.groups())
    new = (f'<a:Rect>(({x1 - 110},{y1 + 110}), ({x2 + 110},{y2 - 110}))</a:Rect>')
    return body.replace(rect.group(0), new)


def variant(name, transform):
    path = OUT / f'{name}.pdm'
    path.write_text(transform(text), encoding='utf-8', newline='')
    print(name, path)


def drop_arrow(t):
    return t.replace('<a:ArrowStyle>1</a:ArrowStyle>', '')


def drop_objectid(t):
    return re.sub(r'(<o:ReferenceSymbol[^>]*>)\s*<a:ObjectID>[^<]*</a:ObjectID>', r'\1', t)


def auto_route(t):
    return t.replace('Activate automatic link routing=No', 'Activate automatic link routing=Yes')


def corner3(t):
    return re.sub(r'<a:CornerStyle>2</a:CornerStyle>', '<a:CornerStyle>3</a:CornerStyle>', t)


variant('v_pad', lambda t: re.sub(r'<o:ReferenceSymbol.*?</o:ReferenceSymbol>', pad_rect, t, flags=re.S))
variant('v_noarrow', drop_arrow)
variant('v_noid', drop_objectid)
variant('v_auto', auto_route)
variant('v_corner3', corner3)
