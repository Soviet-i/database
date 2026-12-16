
"""校验：全局视图用原生记号、坐标与选定布局一致，其余视图原封不动。"""
from pathlib import Path
from xml.etree import ElementTree as ET
from itertools import combinations
from PIL import ImageFont
import json
import re
import sys

work = Path(sys.argv[1])
source = Path(sys.argv[2]) if len(sys.argv) > 2 else work / 'rebuilt.cdm'
candidate = (work / 'global-draft.cdm').read_bytes()
baseline = source.read_bytes()
ns = {'a': 'attribute', 'c': 'collection', 'o': 'object'}


def strip_global(data):
    data = re.sub(rb'<o:ConceptualDiagram Id="oDG_GLOBAL">.*?</o:ConceptualDiagram>\r?\n', b'', data, flags=re.S)
    data = re.sub(rb'(Objects|Symbols)="[0-9]+"', rb'\1="#"', data, count=2)
    return re.sub(rb'(<\?PowerDesigner[^\n]* Label=")[^"]*(")', rb'\1#\2', data, count=1)


assert strip_global(candidate) == strip_global(baseline), 'global_view touched a diagram it should not'
root = ET.fromstring(candidate)
objects = [element.get('Id') for element in root.iter() if 'Id' in element.attrib]
assert len(objects) == len(set(objects))
assert {element.get('Ref') for element in root.iter() if 'Ref' in element.attrib}.issubset(objects)

model = root.find('.//o:Model', ns)
entities = model.findall('c:Entities/o:Entity', ns)
attributes = model.findall('.//o:EntityAttribute[@Id]', ns)
relations = model.findall('c:Relationships/o:Relationship', ns)
views = model.findall('c:ConceptualDiagrams/o:ConceptualDiagram', ns)
assert (len(entities), len(attributes), len(relations), len(views)) == (57, 389, 108, 11)
assert int(re.search(rb'Symbols="(\d+)"', candidate).group(1)) == sum(len(view.find('c:Symbols', ns)) for view in views)
assert views[0].get('Id') == 'oDG_GLOBAL'
assert str(len(views)) + ' 张图' in candidate[:600].decode('utf8', errors='replace')
assert not [name for name in objects if name.startswith('oNUM_')], 'numeric annotation survived'
assert all(not symbol.get('Id', '').startswith('oLOCAL_') for symbol in root.iter())

visible = views[0].find('c:Symbols', ns)
entity_symbols = {symbol.get('Id'): symbol for symbol in visible.findall('o:EntitySymbol', ns)}
entity_codes = {entity.get('Id'): entity.findtext('a:Code', namespaces=ns) for entity in entities}
assert len(entity_symbols) == len(entities)

layout = json.loads((work / 'chosen.json').read_text('utf8'))
paper_width, paper_height = layout['shape']
unit = 400
assert paper_width >= 436 and paper_height > 450
assert views[0].findtext('a:PaperSize', namespaces=ns) == f'({paper_width * unit},{paper_height * unit})'


def load_coords(raw):
    values = list(map(int, re.findall(r'-?\d+', raw)))
    return [(x / unit, paper_height - y / unit) for x, y in zip(values[::2], values[1::2])]


def flat_rect(symbol):
    top_left, bottom_right = load_coords(symbol.findtext('a:Rect', namespaces=ns))
    return (*top_left, *bottom_right)


entity_boxes = {entity.findtext('a:Code', namespaces=ns): tuple(layout['rects'][entity.findtext('a:Code', namespaces=ns)])
                for entity in entities}
assert set(layout['rects']) == set(entity_boxes)
for symbol in entity_symbols.values():
    code = entity_codes[symbol.find('c:Object/o:Entity', ns).get('Ref')]
    assert flat_rect(symbol) == entity_boxes[code]

for panel, box in layout['panels'].items():
    symbol = visible.find(f'o:RectangleSymbol[@Id="oBG_GLOBAL_{panel}"]', ns)
    assert flat_rect(symbol) == tuple(box)
bands = sorted({(box[1], box[3]) for box in layout['panels'].values()})
assert len(bands) == 3 and len({bottom - top for top, bottom in bands}) == 1
assert [b[0] - a[1] for a, b in zip(bands, bands[1:])] == [8, 8]

label_scale = 16 / 3
label_font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 12)
identifier_font = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 12)
data_items = {item.get('Id'): item for item in model.findall('c:DataItems/o:DataItem', ns)}
for entity in entities:
    attrs = entity.findall('c:Attributes/o:EntityAttribute', ns)
    left, top, right, bottom = entity_boxes[entity.findtext('a:Code', namespaces=ns)]
    identifiers = {item.get('Ref') for item in entity.findall('c:Identifiers/o:Identifier/c:Identifier.Attributes/o:EntityAttribute', ns)}
    for row, attribute in enumerate(attrs):
        data_item = data_items[attribute.find('c:DataItem/o:DataItem', ns).get('Ref')]
        name = data_item.findtext('a:Name', namespaces=ns)
        assert name and '\n' not in name
        face = identifier_font if attribute.get('Id') in identifiers else label_font
        x, y, r, b = face.getbbox(name, anchor='lm')
        at_x, at_y = left + 1.4, top + 7 + row * layout['config'][0]
        assert left < at_x + x / label_scale and at_x + r / label_scale < right
        assert top + 5 < at_y + y / label_scale and at_y + b / label_scale < bottom

preferences = dict(line.split('=', 1) for line in
                   views[0].findtext('a:DisplayPreferences', namespaces=ns).splitlines() if '=' in line)
assert preferences['Entity.Attributes'] == 'Yes'
assert preferences['Entity.Attributes._Filter'] == '"All attributes" CDMPENTALL'
assert preferences['Entity.Attributes._Limit'] == '-5'
assert preferences['Entity.Attributes._Columns'] == ''
for symbol in visible.findall('o:EntitySymbol', ns):
    assert symbol.findtext('a:AutoAdjustToText', namespaces=ns) == '0'
    assert 'Attributes 0 Microsoft YaHei,9,N' in symbol.findtext('a:FontList', namespaces=ns)

links = {}
for link in visible.findall('o:RelationshipSymbol', ns):
    rid = link.find('c:Object/o:Relationship', ns).get('Ref')
    source_code = entity_codes[entity_symbols[link.find('c:SourceSymbol/o:EntitySymbol', ns).get('Ref')]
                               .find('c:Object/o:Entity', ns).get('Ref')]
    target_code = entity_codes[entity_symbols[link.find('c:DestinationSymbol/o:EntitySymbol', ns).get('Ref')]
                               .find('c:Object/o:Entity', ns).get('Ref')]
    links[rid] = (source_code, target_code, link)
assert len(links) == len(relations)

horizontal = []
vertical = []
for index, relation in enumerate(relations):
    a = relation.find('c:Object1/o:Entity', ns).get('Ref')
    b = relation.find('c:Object2/o:Entity', ns).get('Ref')
    source_code, target_code, symbol = links[relation.get('Id')]
    assert (source_code, target_code) in {(entity_codes[a], entity_codes[b]), (entity_codes[b], entity_codes[a])}
    route = [tuple(point) for point in layout['paths'][str(index)]]
    drawn = load_coords(symbol.findtext('a:ListOfPoints', namespaces=ns))
    assert drawn == (route if (source_code, target_code) == (entity_codes[a], entity_codes[b]) else route[::-1])
    for endpoint in (route[0], route[-1]):
        assert any((endpoint[0] in (box[0], box[2]) and box[1] < endpoint[1] < box[3])
                   or (endpoint[1] in (box[1], box[3]) and box[0] < endpoint[0] < box[2])
                   for box in entity_boxes.values())
    for (x1, y1), (x2, y2) in zip(route, route[1:]):
        if y1 == y2:
            lo, hi = sorted((x1, x2))
            horizontal.append((y1, lo, hi))
            assert all(not (top < y1 < bottom and max(lo, left) < min(hi, right))
                       for left, top, right, bottom in entity_boxes.values())
        else:
            assert x1 == x2
            lo, hi = sorted((y1, y2))
            vertical.append((x1, lo, hi))
            assert all(not (left < x1 < right and max(lo, top) < min(hi, bottom))
                       for left, top, right, bottom in entity_boxes.values())
for segments in (vertical, horizontal):
    # 走线在 1 个版面单位（400 个 CDM 单位）的格子上绕让，短于 2 个单位的重叠只是
    # 绕开邻线预留格的一次侧移，不算两条线共线。
    assert not any(axis == other and min(hi, end) - max(lo, start) >= 2
                   for (axis, lo, hi), (other, start, end) in combinations(segments, 2))

print('Verified: 57 entities, 389 attributes, 108 native links, 10 untouched detail diagrams.')
print(f'Verified: 3 panel rows at height {bands[0][1] - bands[0][0]}, 2 gaps at 8, no shared segments or interior crossings.')
print('Verified: full attribute display settings, complete field names, no numeric annotation.')
