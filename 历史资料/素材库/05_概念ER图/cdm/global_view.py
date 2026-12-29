
"""把 global-draft 的全局视图换成选定的布局，保留 PowerDesigner 原生记号。

用法：python global_view.py <工作目录> [源 CDM]
工作目录里需有 chosen.json（layout_attributes.py 的产物）。
"""
from pathlib import Path
from xml.etree import ElementTree as ET
import json
import re
import sys

import route_new as L

TEMP = Path(sys.argv[1])
SOURCE = Path(sys.argv[2]) if len(sys.argv) > 2 else TEMP / 'rebuilt.cdm'
A, C, O, NS = L.A, L.C, L.O, L.NS
M = L.engine.normalize(L.engine.load_model_module(L.MODEL_SPEC), [])
DRAW = json.loads((TEMP / 'chosen.json').read_text('utf8'))
DRAW['paths'] = {int(key): value for key, value in DRAW['paths'].items()}
W, H = DRAW['shape']
NAME = '图 7-1 全局概念数据模型（全属性）'
TEXT = '教务系统概念模型 · 全属性 E-R 图'


def block(diagram, sub_id):
    for key, uri in NS.items():
        ET.register_namespace(key, uri)
    content = ET.tostring(diagram, encoding='unicode').rstrip()
    content = re.sub(r'^<o:ConceptualDiagram[^>]*>',
                     f'<o:ConceptualDiagram Id="{sub_id}">', content, count=1)
    return content.replace('\n', '\r\n').encode('utf8')


def add_rect(parent, id_, region, fill, line, width=1, name=None, face=None):
    symbol = ET.SubElement(parent, O + 'RectangleSymbol', {'Id': id_})
    if name is not None:
        L.put(symbol, 'Text', name)
    L.put(symbol, 'Rect', L.native_rect(region))
    if name is not None:
        L.put(symbol, 'TextStyle', 4130)
    L.put(symbol, 'AutoAdjustToText', 0)
    L.put(symbol, 'LineColor', L.bgr(line))
    L.put(symbol, 'LineWidth', width)
    L.put(symbol, 'FillColor', L.bgr(fill))
    L.put(symbol, 'ShadowColor', 16777215)
    L.put(symbol, 'BrushStyle', 0)
    if face:
        L.put(symbol, 'FontName', face)
    return symbol


def main():
    # 原生符号（圆圈／短线／鸦脚）由排版引擎按选定坐标重写一遍。
    native_file = TEMP / 'layout-native.cdm'
    L.write_native(SOURCE, native_file, DRAW, M)
    root = ET.parse(native_file).getroot()
    native = root.find('.//o:ConceptualDiagram[@Id="oDG_GLOBAL"]', NS)
    if native is None:
        raise RuntimeError('The source model has no oDG_GLOBAL diagram.')
    L.SHEET_Y = H * L.UNIT
    prefs = native.findtext(A + 'DisplayPreferences')
    prefs = prefs.replace('Entity.Attributes=No', 'Entity.Attributes=Yes')
    prefs = prefs.replace('"Primary attributes" CDMPENTPK', '"All attributes" CDMPENTALL')
    assert 'Entity.Attributes=Yes' in prefs
    assert 'Entity.Attributes._Filter="All attributes" CDMPENTALL' in prefs
    L.put(native, 'DisplayPreferences', prefs)
    L.put(native, 'Name', NAME)
    symbols = native.find(C + 'Symbols')
    for element in list(symbols):
        if element.get('Id') in ('oGLOBAL_TITLE', 'oGLOBAL_LEGEND'):
            symbols.remove(element)
    add_rect(symbols, 'oGLOBAL_TITLE2', (L.MARGIN, 2, L.MARGIN + 100, 8), '#ffffff', '#203a56',
             name=TEXT, face='Microsoft YaHei,18,B')
    for link in symbols.findall(O + 'RelationshipSymbol'):
        L.put(link, 'CornerStyle', 1)

    raw = SOURCE.read_bytes()
    pattern = rb'<o:ConceptualDiagram Id="oDG_GLOBAL">.*?</o:ConceptualDiagram>'
    data, count = re.subn(pattern, lambda _: block(native, 'oDG_GLOBAL'), raw, flags=re.S, count=1)
    assert count == 1

    diagrams = ET.fromstring(data).findall('.//c:ConceptualDiagrams/o:ConceptualDiagram', NS)
    total = sum(len(d.find(C + 'Symbols')) for d in diagrams)
    data = re.sub(rb'Symbols="(\d+)"', lambda m: f'Symbols="{total}"'.encode(), data, count=1)
    data = re.sub(rb'\d+(?=' + re.escape(' 张图。'.encode('utf8')) + rb')',
                  str(len(diagrams)).encode(), data, count=1)
    out = TEMP / 'global-draft.cdm'
    out.write_bytes(data)
    print('draft', out, len(data), 'symbols', total, 'diagrams', len(diagrams), flush=True)


if __name__ == '__main__':
    main()
