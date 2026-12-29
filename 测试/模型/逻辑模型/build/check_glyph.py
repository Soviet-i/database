# -*- coding: utf-8 -*-
"""查连线端头的两处毛病：线没搭在框边、出框直段太短。

PowerDesigner 把圆圈、短线、鸦脚画在离框边约 1200 单位处，方向按端头那一段摆正。
出框后直段短于这个距离时，记号就落到拐角外或另一条边上，看上去横线歪在一边，
或者圆圈、鸦脚离框很远。

用法：python check_glyph.py [模型.ldm|模型.pdm ...]（缺省查 模型/ 下的两个）
结果写到同目录 check_glyph.txt；有问题时退出码为 1。
"""
import re
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

BUILD = Path(__file__).resolve().parent
A, C, O = '{attribute}', '{collection}', '{object}'

GLYPH = 1200          # 记号离框边的距离
NEED = 1600           # 直段下限：短于这个数，记号一定压到拐角上
GOOD = 2000           # 直段到了这个长度才算留有余量
KIND = (('EntitySymbol', 'Entity'), ('TableSymbol', 'Table'))


def rect_of(text):
    nums = [int(v) for v in re.findall(r'-?\d+', text)]
    x0, y0, x1, y1 = nums[:4]
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


def points_of(text):
    nums = [int(v) for v in re.findall(r'-?\d+', text)]
    return list(zip(nums[0::2], nums[1::2]))


def trim(points):
    """去掉重复点与共线的中间点，只留下真正的拐角。"""
    out = [points[0]]
    for p in points[1:]:
        if p != out[-1]:
            out.append(p)
    keep = [out[0]]
    for a, b, c in zip(out, out[1:], out[2:]):
        if a[0] == b[0] == c[0] or a[1] == b[1] == c[1]:
            continue
        keep.append(b)
    keep.append(out[-1])
    return keep


def side_of(box, p):
    x0, y0, x1, y1 = box
    return min(((abs(p[0] - x0), 'left'), (abs(p[0] - x1), 'right'),
                (abs(p[1] - y0), 'top'), (abs(p[1] - y1), 'bottom')))[1]


def gap_of(box, p):
    x0, y0, x1, y1 = box
    if x0 <= p[0] <= x1 and y0 <= p[1] <= y1:
        return 0
    return min(abs(p[0] - x0), abs(p[0] - x1), abs(p[1] - y0), abs(p[1] - y1))


def squared(box, p, q):
    """端头第一段是否垂直于框边（贴边平着跑会让记号转了方向）。"""
    side = side_of(box, p)
    if side in ('left', 'right'):
        return p[1] == q[1]
    return p[0] == q[0]


def scan(path):
    root = ET.fromstring(Path(path).read_text(encoding='utf-8', errors='replace').encode('utf-8'))
    names = {}
    for _, object_tag in KIND:
        for item in root.iter(O + object_tag):
            names[item.get('Id')] = item.findtext(A + 'Name') or ''
    boxes = {}
    for symbol_tag, object_tag in KIND:
        for symbol in root.iter(O + symbol_tag):
            ident, rect = symbol.get('Id'), symbol.find(A + 'Rect')
            ref = symbol.find(f'{C}Object/{O}{object_tag}')
            if ident and rect is not None and ref is not None:
                boxes[ident] = (rect_of(rect.text), names.get(ref.get('Ref'), ref.get('Ref')))
    ends = []
    for symbol_tag in ('RelationshipSymbol', 'ReferenceSymbol'):
        for symbol in root.iter(O + symbol_tag):
            pts = symbol.find(A + 'ListOfPoints')
            src = symbol.find(f'{C}SourceSymbol/*')
            dst = symbol.find(f'{C}DestinationSymbol/*')
            if pts is None or src is None or dst is None:
                continue
            chain = trim(points_of(pts.text))
            if len(chain) == 2:
                continue
            label = symbol.get('Id')
            for end, key in ((0, src.get('Ref')), (-1, dst.get('Ref'))):
                if key not in boxes:
                    continue
                box, name = boxes[key]
                p = chain[end]
                q = chain[1] if end == 0 else chain[-2]
                run = abs(p[0] - q[0]) + abs(p[1] - q[1])
                ends.append(dict(label=label, table=name, end='源' if end == 0 else '汇',
                                 gap=gap_of(box, p), run=run, square=squared(box, p, q)))
    return ends


def main(argv):
    targets = [Path(p) for p in argv[1:]]
    if not targets:
        targets = sorted((BUILD.parent / '模型').glob('*.ldm')) + \
                  sorted((BUILD.parent / '模型').glob('*.pdm'))
    out, bad = [], 0
    for target in targets:
        ends = scan(target)
        short = sorted((e for e in ends if e['run'] < NEED), key=lambda e: e['run'])
        tight = [e for e in ends if NEED <= e['run'] < GOOD]
        gaps = [e for e in ends if e['gap'] > 1]
        skew = [e for e in ends if not e['square']]
        bad += len(short) + len(gaps) + len(skew)
        out.append(f'== {target.name}  {len(ends)} 个端头'
                   f'（记号离框边约 {GLYPH}，直段下限 {NEED}）')
        out.append(f'   离框 {len(gaps)}，贴边跑 {len(skew)}，直段不足 {len(short)}'
                   f'  分布 {sorted(Counter(e["run"] for e in short).items())}'
                   f'；{NEED}～{GOOD} 的 {len(tight)} 个')
        for e in short:
            out.append(f'   {e["table"]:<14}{e["end"]}段 {e["run"]:>5}  {e["label"]}')
        for e in gaps + skew:
            out.append(f'   !! {e["table"]:<14}{e["end"]} 离框 {e["gap"]} 贴边 {not e["square"]}  {e["label"]}')
    report = BUILD / 'check_glyph.txt'
    report.write_text('\n'.join(out) + '\n', encoding='utf-8')
    print(f'{bad} problems, report -> {report}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
