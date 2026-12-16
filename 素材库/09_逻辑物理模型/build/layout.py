# -*- coding: utf-8 -*-
"""LDM/PDM 的版面：按估算的字面尺寸排版，块内按列堆叠，算出每个框的坐标与整图纸尺寸。

框尺寸取上限估计（PD 打开后按 Adjust to text 收缩，只会留白不会挤坏），
输出 layout.json：
  pdm_sizes / ldm_sizes  每张表的 (x, y, w, h)
  pdm_panels / ldm_panels 面板矩形与标题，供裁分域图
"""
import io
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

BUILD = Path(__file__).resolve().parent
NS = {'a': 'attribute', 'c': 'collection', 'o': 'object'}
A, C, O = ('{' + NS[k] + '}' for k in ('a', 'c', 'o'))

# 九个域与概念模型一一对应：填色沿用图 7-1 的域色，边框取同色系的深色，供裁分域图标定
DOMAIN_FILL = {
    '组织与人员': '#deeaf6', '课程与选课': '#fff2cc', '成绩': '#ddebf7', '考试': '#e4dfec',
    '学籍': '#e2efda', '教室与时间资源': '#ededed', '毕业设计': '#fce4d6', '评教': '#fbe2e2',
    '审批与审计': '#f2f2f2',
}
DOMAIN_BORDER = {
    '组织与人员': '#4f6d91', '课程与选课': '#a68952', '成绩': '#6283a0', '考试': '#7a5f96',
    '学籍': '#709273', '教室与时间资源': '#788995', '毕业设计': '#b78268', '评教': '#ad758d',
    '审批与审计': '#679390',
}

# 编号是域号，格位与图 7-1 概念全局图逐格相同（三行三列），便于两图对照
PDM_PANELS = [
    ('B-1', 1, 2, '① 组织与人员', ['组织与人员']),
    ('B-2', 1, 1, '② 课程与选课', ['课程与选课']),
    ('B-3', 0, 0, '③ 成绩', ['成绩']),
    ('B-4', 2, 0, '④ 考试', ['考试']),
    ('B-5', 0, 2, '⑤ 学籍', ['学籍']),
    ('B-6', 1, 0, '⑥ 教室与时间资源', ['教室与时间资源']),
    ('B-7', 2, 2, '⑦ 毕业设计', ['毕业设计']),
    ('B-8', 0, 1, '⑧ 评教', ['评教']),
    ('B-9', 2, 1, '⑨ 审批与审计', ['审批与审计']),
]
LDM_PANELS = [
    ('L-1', 1, 2, '① 组织与人员', ['组织与人员']),
    ('L-2', 1, 1, '② 课程与选课', ['课程与选课']),
    ('L-3', 0, 0, '③ 成绩', ['成绩']),
    ('L-4', 2, 0, '④ 考试', ['考试']),
    ('L-5', 0, 2, '⑤ 学籍', ['学籍']),
    ('L-6', 1, 0, '⑥ 教室与时间资源', ['教室与时间资源']),
    ('L-7', 2, 2, '⑦ 毕业设计', ['毕业设计']),
    ('L-8', 0, 1, '⑧ 评教', ['评教']),
    ('L-9', 2, 1, '⑨ 审批与审计', ['审批与审计']),
]

CELL = 400           # 走线网格边长，也是所有框坐标的对齐单位
OUTER = 7200
PANEL_GAP = 3200
PANEL_PAD = 2400
TITLE_H = 1600
CELL_GAP = 2000
COL_GAP = 3200

ROW_H = 400          # 每列一行
HEADER_H = 760       # 表头
ASCII_W = 158        # 单个半角字符宽（估算，宁宽勿窄）
CJK_W = 316
SIDE_PAD = 620       # 左右留白（含主键图标）


def text_width(text: str) -> int:
    return sum(CJK_W if ord(char) > 0x2E80 else ASCII_W for char in text)


def grid_ceil(value: float) -> int:
    """向上取整到走线网格，保证框边落在网格线上。"""
    return int(-(-value // CELL) * CELL)


def estimate(spec, logical=False):
    sizes = {}
    for table in spec['tables']:
        columns = table['columns']
        if logical:
            lines = [c['code'] + ('  <pk>' if c['pk'] else '') + ('  <fk>' if c['fk'] else '')
                     for c in columns]
        else:
            lines = [f"{c['code']}  {c['type']}" for c in columns]
        widest = max([text_width(table['code']), text_width(table['name'])] + [text_width(line) for line in lines])
        width = grid_ceil(max(widest + SIDE_PAD, 3200))
        height = grid_ceil(HEADER_H + ROW_H * len(columns) + 140)
        sizes[table['code']] = (width, height)
    return sizes


def read_sizes(path: Path):
    """读回 PD 另存后的真实宽高：物理模型取 TableSymbol，逻辑模型取 EntitySymbol。"""
    root = ET.parse(path).getroot()
    model = root.find('.//o:Model', NS)
    result = {}
    for kind, container, diagram_tag, symbol_tag in (
            ('Table', 'c:Tables/o:Table', 'c:PhysicalDiagrams/o:PhysicalDiagram', 'TableSymbol'),
            ('Entity', 'c:Entities/o:Entity', 'c:LogicalDiagrams/o:LogicalDiagram', 'EntitySymbol')):
        elements = model.findall(container, NS)
        if not elements:
            continue
        codes = {item.get('Id'): item.findtext(A + 'Code', namespaces=NS) for item in elements}
        diagram = model.find(diagram_tag, NS)
        if diagram is None:
            continue
        for symbol in diagram.find(C + 'Symbols').findall(O + symbol_tag):
            code = codes[symbol.find(f'c:Object/o:{kind}', NS).get('Ref')]
            numbers = [float(v) for v in re.findall(r'-?\d+(?:\.\d+)?',
                                                    symbol.findtext(A + 'Rect', namespaces=NS))]
            x1, y1, x2, y2 = numbers
            result[code.lower()] = (abs(x2 - x1), abs(y2 - y1))
    return result


def pack_panel(members, sizes):
    """返回（列数、各列成员、内容宽、内容高）：宽高是内容的实际外接尺寸，不含列尾、行尾的间隔。"""
    best = None
    for columns in range(1, 7):
        stacks = [[] for _ in range(columns)]
        heights = [0.0] * columns
        for code in members:
            target = min(range(columns), key=lambda index: heights[index])
            stacks[target].append(code)
            heights[target] += sizes[code][1] + CELL_GAP
        used = [stack for stack in stacks if stack]
        width = (sum(max(sizes[code][0] for code in stack) for stack in used)
                 + COL_GAP * (len(used) - 1))
        height = max(sum(sizes[code][1] for code in stack) + CELL_GAP * (len(stack) - 1)
                     for stack in used)
        score = height + width * 1.35
        if best is None or score < best[0]:
            best = (score, columns, stacks, width, height)
    return best[1], best[2], best[3], best[4]


def place_panel(stacks, sizes, origin_x, origin_y):
    positions = {}
    column_x = origin_x
    bottom = origin_y
    for stack in stacks:
        if not stack:
            continue
        width = max(sizes[code][0] for code in stack)
        y = origin_y
        for code in stack:
            w, h = sizes[code]
            positions[code] = (column_x, y, w, h)
            y += h + CELL_GAP
        bottom = max(bottom, y)
        column_x += width + COL_GAP
    return positions, column_x - COL_GAP, bottom - CELL_GAP


def build(spec, sizes, panel_spec, tight=False):
    """tight=True 时面板框只包住本域内容；物理模型用它，九块里小域只有两三张表，撑满整行会留下大片空框。"""
    tables = {table['code']: table for table in spec['tables']}
    sizes = {code: (grid_ceil(w), grid_ceil(h)) for code, (w, h) in sizes.items()}
    cells = []
    for code, row, column, name, domains in panel_spec:
        members = [table['code'] for table in spec['tables'] if table['domain'] in domains]
        members.sort(key=lambda item: (domains.index(tables[item]['domain']), item))
        columns, stacks, content_w, content_h = pack_panel(members, sizes)
        # span_* 是含列尾、行尾间隔的占位尺寸，网格按它排；width/height 只包内容，tight 时用
        cells.append(dict(code=code, row=row, column=column, name=name, domains=domains,
                          members=members, stacks=stacks, columns=columns,
                          width=content_w + 2 * PANEL_PAD, height=content_h + 2 * PANEL_PAD + TITLE_H,
                          span_w=content_w + COL_GAP + 2 * PANEL_PAD,
                          span_h=content_h + CELL_GAP + 2 * PANEL_PAD + TITLE_H))
    rows = max(cell['row'] for cell in cells) + 1
    columns = max(cell['column'] for cell in cells) + 1
    row_height = [max(cell['span_h'] for cell in cells if cell['row'] == r) for r in range(rows)]
    column_width = [max(cell['span_w'] for cell in cells if cell['column'] == c) for c in range(columns)]

    positions = {}
    panel_rects = []
    y = OUTER
    for r in range(rows):
        x = OUTER
        for c in range(columns):
            cell = next((item for item in cells if item['row'] == r and item['column'] == c), None)
            if cell is not None:
                placed, _, _ = place_panel(cell['stacks'], sizes, x + PANEL_PAD, y + PANEL_PAD + TITLE_H)
                positions.update(placed)
                width, height = ((cell['width'], cell['height']) if tight
                                 else (column_width[c], row_height[r]))
                panel_rects.append(dict(
                    code=cell['code'], title=cell['name'],
                    rect=[x, y, x + width, y + height],
                    fill=DOMAIN_FILL[cell['domains'][0]], border=DOMAIN_BORDER[cell['domains'][0]],
                    domains=cell['domains']))
            x += column_width[c] + PANEL_GAP
        y += row_height[r] + PANEL_GAP
    shape = [x - PANEL_GAP + OUTER, y - PANEL_GAP + OUTER]
    return positions, panel_rects, shape


def main() -> int:
    spec = json.loads((BUILD / 'model.json').read_text(encoding='utf-8'))
    codes = {table['code'] for table in spec['tables']}
    previous = {}
    existing = BUILD / 'layout.json'
    if existing.exists():
        prior = json.loads(existing.read_text(encoding='utf-8'))
        previous = {
            'pdm_sizes': {k: tuple(v[2:]) for k, v in prior.get('pdm_sizes', {}).items() if k in codes},
            'ldm_sizes': {k: tuple(v[2:]) for k, v in prior.get('ldm_sizes', {}).items() if k in codes},
        }
    measured_pdm = BUILD / '试' / 'laidout.pdm'
    pdm_sizes = read_sizes(measured_pdm) if measured_pdm.exists() else {}
    pdm_sizes = {**estimate(spec), **previous.get('pdm_sizes', {}), **pdm_sizes}
    pdm_positions, pdm_panels, pdm_shape = build(spec, pdm_sizes, PDM_PANELS, tight=True)

    measured_ldm = BUILD / '试' / 'laidout.ldm'
    ldm_boxes = read_sizes(measured_ldm) if measured_ldm.exists() else {}
    ldm_boxes = {**estimate(spec, logical=True), **previous.get('ldm_sizes', {}), **ldm_boxes}
    ldm_positions, ldm_panels, ldm_shape = build(spec, ldm_boxes, LDM_PANELS)
    payload = dict(
        outer=OUTER,
        pdm_sizes=pdm_positions, pdm_shape=pdm_shape, pdm_panels=pdm_panels,
        pdm_title=f"教务系统物理数据模型（全库 {len(spec['tables'])} 张表）",
        ldm_sizes=ldm_positions, ldm_shape=ldm_shape, ldm_panels=ldm_panels,
        ldm_title=f"教务系统逻辑数据模型（{len(spec['tables'])} 个实体，全部属性，标识主键与外键）")
    (BUILD / 'layout.json').write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    print('pdm', [int(v) for v in pdm_shape],
          [(p['code'], int(p['rect'][2] - p['rect'][0]), int(p['rect'][3] - p['rect'][1])) for p in pdm_panels])
    print('ldm', [int(v) for v in ldm_shape])
    return 0


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    raise SystemExit(main())
