# -*- coding: utf-8 -*-
"""按 model.json 出 PowerDesigner 的 LDM 与 PDM（XML），并算版面。

两段式：measure 段把所有框摆成稀疏网格、置 Adjust to text=Yes，由 PD 打开后报回真实尺寸；
final 段读回尺寸，按面板排版再写一遍，并把 Adjust to text=No 固定下来。
"""
import argparse
import io
import json
import re
import sys
import uuid
from pathlib import Path

import layout as L
import route2 as R2

BUILD = Path(__file__).resolve().parent
NS = uuid.UUID('8b0a7c2e-3f55-4c31-9a70-2d0f6a1b9c55')

PDM_TYPE = '{CDE44E21-9669-11D1-9914-006097355D9B}'
LDM_TYPE = '{5F45F978-C4F3-4E35-A3FC-AF3318663A0F}'
DBMS_ID = '{F4F16ECD-F2F1-4006-AF6F-638D5C65F35E}'
DBMS_CLASS = '{4BA9F647-DAB1-11D1-9944-006097355D9B}'
DBMS_NAME = 'MySQL 5.0'
DBMS_CODE = 'MYSQL50'
FONT = 'Microsoft YaHei,9,N'
STAMP = 1730000000
CORNER = 1            # 连线的拐角样式：1 直角，2 圆角，3 大圆角


def guid(text: str) -> str:
    return str(uuid.uuid5(NS, text)).upper()


def escape(text: str) -> str:
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def bgr(color: str) -> str:
    return str(int(color[5:7] + color[3:5] + color[1:3], 16))


class Counter:
    def __init__(self, start=1000):
        self.id = start
        self.objects = 0
        self.symbols = 0

    def next_id(self) -> str:
        self.id += 1
        return f'o{self.id}'


class Sink:
    def __init__(self, counter: Counter):
        self.counter = counter
        self.lines: list[str] = []

    def next_id(self) -> str:
        return self.counter.next_id()

    def add(self, depth: int, text: str):
        self.lines.append('  ' * depth + text)

    def value(self, depth: int, tag: str, text):
        if tag == 'ObjectID':
            self.counter.objects += 1
        self.add(depth, f'<a:{tag}>{escape(str(text))}</a:{tag}>')


class Geometry:
    """版面坐标 y 向下，写 XML 时翻成 PowerDesigner 的 y 向上。"""

    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height

    def rect(self, x1, y1, x2, y2) -> str:
        return f'(({int(x1)},{int(self.height - y1)}), ({int(x2)},{int(self.height - y2)}))'

    def points(self, path) -> str:
        return '(' + ','.join(f'({int(x)},{int(self.height - y)})' for x, y in path) + ')'

    def bounds(self, path) -> str:
        xs = [p[0] for p in path]
        ys = [p[1] for p in path]
        return self.rect(min(xs), min(ys), max(xs), max(ys))


def font_list(kind: str) -> str:
    if kind == 'link':
        return '\n'.join(f'{name} 0 Microsoft YaHei,8,N' for name in ('CENTER', 'SOURCE', 'DESTINATION'))
    if kind == 'pdm':
        names = ('STRN', 'DISPNAME', 'OWNRDISPNAME', 'Columns', 'TablePkColumns', 'TableFkColumns',
                 'Keys', 'Indexes', 'Triggers', 'LABL')
    else:
        names = ('STRN', 'DISPNAME', 'Attributes', 'EntityPrimaryAttribute',
                 'EntityForeignAttribute', 'Identifiers', 'LABL')
    return '\n'.join(f'{name} 0 {FONT}' for name in names)


def prefs(tag: str, adjust: bool) -> str:
    text = (BUILD / f'{tag}_prefs.txt').read_text(encoding='utf-8')
    text = text.replace('Adjust to text=Yes', 'Adjust to text=Yes' if adjust else 'Adjust to text=No')
    text = text.replace('Activate automatic link routing=Yes', 'Activate automatic link routing=No')
    text = text.replace('Show Page Delimiter=Yes', 'Show Page Delimiter=No')
    text = text.replace('Arial,8,N', 'Microsoft YaHei,8,N')
    text = text.replace('Arial,8,U', 'Microsoft YaHei,8,U')
    text = text.replace('Arial,10,N', 'Microsoft YaHei,10,N')
    if tag == 'pdm':
        text = text.replace('Table.Columns._Columns=Stereotype DataType KeyIndicator\n',
                            'Table.Columns._Columns=DataType KeyIndicator\n')
        text = text.replace('Table.Keys=Yes', 'Table.Keys=No')
        text = text.replace('Table.Comment=Yes', 'Table.Comment=No')
        text = text.replace('Reference.ParentRole=Yes', 'Reference.ParentRole=No')
        text = text.replace('Reference.ChildRole=Yes', 'Reference.ChildRole=No')
    else:
        text = text.replace('Entity.Identifiers=Yes', 'Entity.Identifiers=No')
        text = text.replace('Entity.Attributes._Columns=Stereotype IdentifierIndicator DomainOrDataType NullIndicator',
                            'Entity.Attributes._Columns=IdentifierIndicator')
        text = text.replace('Relationship.Entity1ToEntity2Role=Yes', 'Relationship.Entity1ToEntity2Role=No')
        text = text.replace('Relationship.Entity2ToEntity1Role=Yes', 'Relationship.Entity2ToEntity1Role=No')
        text = text.replace('Relationship.DisplayName=Yes', 'Relationship.DisplayName=No')
    return text


def write_panel(writer: Sink, geometry: Geometry, panel):
    x, y, x2, y2 = panel['rect']
    fill, border = panel['fill'], panel['border']
    for kind, text, box, text_fill, font in (
            ('bg', '', (x, y, x2, y2), '#ffffff', 'Microsoft YaHei,11,B'),
            ('title', panel['title'], (x + 160, y + 120, x2 - 160, y + 1540), fill,
             'Microsoft YaHei,12,B')):
        writer.counter.symbols += 1
        writer.add(2, f'<o:RectangleSymbol Id="{writer.next_id()}">')
        writer.value(3, 'ObjectID', guid(f"panel:{panel['code']}:{kind}"))
        if text:
            writer.value(3, 'Text', text)
        writer.value(3, 'Rect', geometry.rect(*box))
        if text:
            writer.value(3, 'TextStyle', 4130)
        writer.value(3, 'AutoAdjustToText', 0)
        writer.value(3, 'LineColor', bgr(border))
        writer.value(3, 'LineWidth', 3 if kind == 'bg' else 1)
        writer.value(3, 'FillColor', bgr(text_fill))
        writer.value(3, 'ShadowColor', 16777215)
        writer.value(3, 'BrushStyle', 4 if kind == 'bg' else 0)
        writer.value(3, 'FontName', font)
        if kind == 'bg':
            writer.value(3, 'BaseSymbol.Flags', 4)
        writer.add(2, '</o:RectangleSymbol>')


# --------------------------------------------------------------------------- PDM

def emit_pdm(spec, geometry, sizes, panels, title, path, adjust, limit=None):
    tables = spec['tables'] if limit is None else spec['tables'][:limit]
    by_code = {table['code']: table for table in spec['tables']}
    counter = Counter()
    prelude, tables_part, refs_part, diagram_part = (Sink(counter) for _ in range(4))

    prelude.add(1, '<o:Model Id="o2">')
    prelude.value(1, 'ObjectID', guid('pdm-model'))
    prelude.value(1, 'Name', '教务系统物理数据模型')
    prelude.value(1, 'Code', 'EDU_GLOBAL_PDM')
    prelude.value(1, 'CreationDate', STAMP)
    prelude.add(1, '<a:Creator/>')
    prelude.value(1, 'ModificationDate', STAMP)
    prelude.add(1, '<a:Modifier/>')
    prelude.value(1, 'Comment', f'全库 {len(tables)} 张表的物理结构，按九个域分面板')
    prelude.add(1, '<a:PackageOptionsText>[FolderOptions]</a:PackageOptionsText>')
    prelude.add(1, '<a:ModelOptionsText>[ModelOptions]</a:ModelOptionsText>')
    # MySQL 5.0 的 DBMS 定义整段内嵌（PD 只在模型里认内嵌的 DBMS，快捷方式解析不到）
    for line in (BUILD / 'mysql_dbms.txt').read_text(encoding='utf-8').splitlines():
        prelude.add(1, line)

    table_ids, column_ids, key_ids = {}, {}, {}
    tables_part.add(1, '<c:Tables>')
    for table in tables:
        table_id = tables_part.next_id()
        table_ids[table['code']] = table_id
        tables_part.add(1, f'<o:Table Id="{table_id}">')
        tables_part.value(2, 'ObjectID', guid('table:' + table['code']))
        tables_part.value(2, 'Name', table['name'])
        tables_part.value(2, 'Code', table['code'])
        tables_part.value(2, 'CreationDate', STAMP)
        tables_part.add(2, '<a:Creator/>')
        tables_part.value(2, 'ModificationDate', STAMP)
        tables_part.add(2, '<a:Modifier/>')
        tables_part.add(2, '<c:Columns>')
        for column in table['columns']:
            column_id = tables_part.next_id()
            column_ids[(table['code'], column['code'])] = column_id
            tables_part.add(2, f'<o:Column Id="{column_id}">')
            tables_part.value(3, 'ObjectID', guid(f"column:{table['code']}.{column['code']}"))
            tables_part.value(3, 'Name', column['code'])
            tables_part.value(3, 'Code', column['code'])
            tables_part.value(3, 'CreationDate', STAMP)
            tables_part.add(3, '<a:Creator/>')
            tables_part.value(3, 'ModificationDate', STAMP)
            tables_part.add(3, '<a:Modifier/>')
            tables_part.value(3, 'DataType', column['type'].lower())
            if column['length'] is not None:
                tables_part.value(3, 'Length', column['length'])
            if not column['nullable']:
                tables_part.value(3, 'Column.Mandatory', 1)
            if (column['pk'] and column['base'] == 'INT' and not column['fk']
                    and len(table['pk']) == 1):
                tables_part.value(3, 'Identity', 1)
            tables_part.add(2, '</o:Column>')
        tables_part.add(2, '</c:Columns>')

        key_id = tables_part.next_id()
        key_ids[table['code']] = key_id
        tables_part.add(2, '<c:Keys>')
        tables_part.add(2, f'<o:Key Id="{key_id}">')
        tables_part.value(3, 'ObjectID', guid('key:' + table['code']))
        tables_part.value(3, 'Name', f"{table['code']}_PK")
        tables_part.value(3, 'Code', f"{table['code'].upper()}_PK")
        tables_part.value(3, 'CreationDate', STAMP)
        tables_part.add(3, '<a:Creator/>')
        tables_part.value(3, 'ModificationDate', STAMP)
        tables_part.add(3, '<a:Modifier/>')
        tables_part.add(3, '<c:Key.Columns>')
        for col in table['pk']:
            tables_part.add(3, f'<o:Column Ref="{column_ids[(table["code"], col)]}"/>')
        tables_part.add(3, '</c:Key.Columns>')
        tables_part.add(2, '</o:Key>')
        # 候选键：表 C-1 里登记的候选键在物理模型落成唯一键，建表时生成 UNIQUE 约束
        for number, group in enumerate(table['unique'], 1):
            columns = [col for col in group if (table['code'], col) in column_ids]
            if not columns or set(columns) == set(table['pk']):
                continue
            alternate_id = tables_part.next_id()
            tables_part.add(2, f'<o:Key Id="{alternate_id}">')
            tables_part.value(3, 'ObjectID', guid(f"key:{table['code']}:uk{number}"))
            tables_part.value(3, 'Name', f"{table['code']}_UK{number}")
            tables_part.value(3, 'Code', f"{table['code'].upper()}_UK{number}")
            tables_part.value(3, 'CreationDate', STAMP)
            tables_part.add(3, '<a:Creator/>')
            tables_part.value(3, 'ModificationDate', STAMP)
            tables_part.add(3, '<a:Modifier/>')
            tables_part.add(3, '<c:Key.Columns>')
            for col in columns:
                tables_part.add(3, f'<o:Column Ref="{column_ids[(table["code"], col)]}"/>')
            tables_part.add(3, '</c:Key.Columns>')
            tables_part.add(2, '</o:Key>')
        tables_part.add(2, '</c:Keys>')
        tables_part.add(2, '<c:PrimaryKey>')
        tables_part.add(2, f'<o:Key Ref="{key_id}"/>')
        tables_part.add(2, '</c:PrimaryKey>')

        indexes = spec['indexes'].get(table['code'], [])
        if indexes:
            tables_part.add(2, '<c:Indexes>')
            for number, item in enumerate(indexes, 1):
                index_id = tables_part.next_id()
                tables_part.add(2, f'<o:Index Id="{index_id}">')
                tables_part.value(3, 'ObjectID', guid(f"index:{table['code']}:{number}"))
                tables_part.value(3, 'Name', f"{table['code']}_{number}")
                tables_part.value(3, 'Code', f"{table['code'].upper()}_{number}")
                tables_part.value(3, 'CreationDate', STAMP)
                tables_part.add(3, '<a:Creator/>')
                tables_part.value(3, 'ModificationDate', STAMP)
                tables_part.add(3, '<a:Modifier/>')
                if item['kind'] == '唯一':
                    tables_part.value(3, 'Unique', 1)
                tables_part.add(3, '<c:IndexColumns>')
                for col in item['cols']:
                    reference = column_ids.get((table['code'], col))
                    if reference is None:
                        raise RuntimeError(f"{table['code']} 索引列 {col} 不存在")
                    tables_part.add(3, f'<o:IndexColumn Id="{tables_part.next_id()}">')
                    tables_part.value(4, 'ObjectID', guid(f"indexcol:{table['code']}:{number}:{col}"))
                    tables_part.value(4, 'CreationDate', STAMP)
                    tables_part.add(4, '<a:Creator/>')
                    tables_part.value(4, 'ModificationDate', STAMP)
                    tables_part.add(4, '<a:Modifier/>')
                    tables_part.add(4, f'<c:Column><o:Column Ref="{reference}"/></c:Column>')
                    tables_part.add(3, '</o:IndexColumn>')
                tables_part.add(3, '</c:IndexColumns>')
                tables_part.add(2, '</o:Index>')
            tables_part.add(2, '</c:Indexes>')
        tables_part.add(1, '</o:Table>')
    tables_part.add(1, '</c:Tables>')

    refs_part.add(1, '<c:References>')
    reference_ids = {}
    reference_names = {}
    for table in tables:
        for number, ref in enumerate(table['references']):
            if ref['ref'] not in table_ids:
                continue
            parent = by_code[ref['ref']]
            reference_id = refs_part.next_id()
            reference_ids[(table['code'], number)] = reference_id
            base_name = f"FK_{table['code'].upper()}_{parent['code'].upper()}"
            # 同一子表两次指向同一父表时，第二条加序号，与建表脚本的约束名一致
            if base_name in reference_names:
                reference_names[base_name] += 1
                base_name = f"{base_name}_{reference_names[base_name]}"
            else:
                reference_names[base_name] = 1
            refs_part.add(1, f'<o:Reference Id="{reference_id}">')
            refs_part.value(2, 'ObjectID', guid(f"ref:{table['code']}:{number}"))
            refs_part.value(2, 'Name', base_name)
            refs_part.value(2, 'Code', base_name)
            refs_part.value(2, 'CreationDate', STAMP)
            refs_part.add(2, '<a:Creator/>')
            refs_part.value(2, 'ModificationDate', STAMP)
            refs_part.add(2, '<a:Modifier/>')
            refs_part.value(2, 'Cardinality', '0..n')
            refs_part.value(2, 'UpdateConstraint', 1)
            refs_part.value(2, 'DeleteConstraint', 1)
            refs_part.add(2, '<c:ParentTable>')
            refs_part.add(2, f'<o:Table Ref="{table_ids[parent["code"]]}"/>')
            refs_part.add(2, '</c:ParentTable>')
            refs_part.add(2, '<c:ChildTable>')
            refs_part.add(2, f'<o:Table Ref="{table_ids[table["code"]]}"/>')
            refs_part.add(2, '</c:ChildTable>')
            refs_part.add(2, '<c:ParentKey>')
            refs_part.add(2, f'<o:Key Ref="{key_ids[parent["code"]]}"/>')
            refs_part.add(2, '</c:ParentKey>')
            refs_part.add(2, '<c:Joins>')
            for child_col, parent_col in ref['joins']:
                refs_part.add(2, f'<o:ReferenceJoin Id="{refs_part.next_id()}">')
                refs_part.value(3, 'ObjectID', guid(f"join:{table['code']}:{number}:{child_col}"))
                refs_part.value(3, 'CreationDate', STAMP)
                refs_part.add(3, '<a:Creator/>')
                refs_part.value(3, 'ModificationDate', STAMP)
                refs_part.add(3, '<a:Modifier/>')
                refs_part.add(3, '<c:Object1>')
                refs_part.add(3, f'<o:Column Ref="{column_ids[(parent["code"], parent_col)]}"/>')
                refs_part.add(3, '</c:Object1>')
                refs_part.add(3, '<c:Object2>')
                refs_part.add(3, f'<o:Column Ref="{column_ids[(table["code"], child_col)]}"/>')
                refs_part.add(3, '</c:Object2>')
                refs_part.add(2, '</o:ReferenceJoin>')
            refs_part.add(2, '</c:Joins>')
            refs_part.add(1, '</o:Reference>')
    refs_part.add(1, '</c:References>')

    diagram_part.add(1, '<c:PhysicalDiagrams>')
    diagram_id = diagram_part.next_id()
    diagram_part.add(1, f'<o:PhysicalDiagram Id="{diagram_id}">')
    diagram_part.value(2, 'ObjectID', guid('pdm-diagram'))
    diagram_part.value(2, 'Name', title)
    diagram_part.value(2, 'Code', 'GLOBAL')
    diagram_part.value(2, 'CreationDate', STAMP)
    diagram_part.add(2, '<a:Creator/>')
    diagram_part.value(2, 'ModificationDate', STAMP)
    diagram_part.add(2, '<a:Modifier/>')
    diagram_part.value(2, 'DisplayPreferences', prefs('pdm', adjust))
    diagram_part.value(2, 'PaperSize', f'({int(geometry.width)},{int(geometry.height)})')
    diagram_part.add(2, '<c:Symbols>')
    for panel in panels:
        write_panel(diagram_part, geometry, panel)
    refs = [((t['code'], index), t['code'], ref['ref']) for t in tables
            for index, ref in enumerate(t['references']) if ref['ref'] in table_ids]
    paths = R2.route_all(sizes, [panel['rect'] for panel in panels],
                         (geometry.width, geometry.height), refs)
    symbol_ids = {}
    for table in tables:
        symbol_ids[table['code']] = diagram_part.next_id()
        diagram_part.counter.symbols += 1
    # 连线先写、框后写，PD 按集合顺序叠放：框盖住扎进框内的鸦脚
    for table in tables:
        for number, ref in enumerate(table['references']):
            if (table['code'], number) not in reference_ids:
                continue
            path_points = paths[(table['code'], number)]
            symbol_id = diagram_part.next_id()
            diagram_part.counter.symbols += 1
            diagram_part.add(2, f'<o:ReferenceSymbol Id="{symbol_id}">')
            diagram_part.value(3, 'ObjectID', guid(f"pdm-refsymbol:{table['code']}:{number}"))
            diagram_part.value(3, 'Rect', geometry.bounds(path_points))
            diagram_part.value(3, 'ListOfPoints', geometry.points(path_points[::-1]))
            diagram_part.value(3, 'CornerStyle', CORNER)
            diagram_part.value(3, 'ArrowStyle', 1)
            diagram_part.value(3, 'LineColor', bgr('#5a6b7a'))
            diagram_part.value(3, 'ShadowColor', 8421504)
            diagram_part.add(3, '<c:SourceSymbol>')
            diagram_part.add(3, f'<o:TableSymbol Ref="{symbol_ids[ref["ref"]]}"/>')
            diagram_part.add(3, '</c:SourceSymbol>')
            diagram_part.add(3, '<c:DestinationSymbol>')
            diagram_part.add(3, f'<o:TableSymbol Ref="{symbol_ids[table["code"]]}"/>')
            diagram_part.add(3, '</c:DestinationSymbol>')
            diagram_part.add(3, '<c:Object>')
            diagram_part.add(3, f'<o:Reference Ref="{reference_ids[(table["code"], number)]}"/>')
            diagram_part.add(3, '</c:Object>')
            diagram_part.add(2, '</o:ReferenceSymbol>')
    for table in tables:
        symbol_id = symbol_ids[table['code']]
        x, y, w, h = sizes[table['code']]
        diagram_part.add(2, f'<o:TableSymbol Id="{symbol_id}">')
        diagram_part.value(3, 'ObjectID', guid('pdm-symbol:' + table['code']))
        diagram_part.value(3, 'IconMode', -1)
        diagram_part.value(3, 'Rect', geometry.rect(x, y, x + w, y + h))
        diagram_part.value(3, 'ShadowStyle', 0)
        diagram_part.value(3, 'LineColor', bgr(L.DOMAIN_BORDER[table['domain']]))
        diagram_part.value(3, 'FillColor', bgr(L.DOMAIN_FILL[table['domain']]))
        diagram_part.value(3, 'ShadowColor', 8421504)
        diagram_part.value(3, 'FontList', font_list('pdm'))
        diagram_part.add(3, '<c:Object>')
        diagram_part.add(3, f'<o:Table Ref="{table_ids[table["code"]]}"/>')
        diagram_part.add(3, '</c:Object>')
        diagram_part.add(2, '</o:TableSymbol>')
    diagram_part.add(2, '</c:Symbols>')
    diagram_part.add(1, '</o:PhysicalDiagram>')
    diagram_part.add(1, '</c:PhysicalDiagrams>')
    diagram_part.add(1, '<c:DefaultDiagram>')
    diagram_part.add(1, f'<o:PhysicalDiagram Ref="{diagram_id}"/>')
    diagram_part.add(1, '</c:DefaultDiagram>')

    header = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<?PowerDesigner AppLocale="UTF16" ID="{{{guid("pdm-model")}}}" Label="教务系统物理模型" '
        f'LastModificationDate="0" Name="教务系统物理模型" Objects="{counter.objects}" '
        f'Symbols="{counter.symbols}" Target="{DBMS_NAME}" Type="{PDM_TYPE}" '
        f'signature="PDM_DATA_MODEL_XML" version="16.5.0.3982"?>',
        '<!-- do not edit this file -->',
        '',
        '<Model xmlns:a="attribute" xmlns:c="collection" xmlns:o="object">',
        '<o:RootObject Id="o1">',
        '<c:Children>',
    ]
    tail = ['</o:Model>', '</c:Children>', '</o:RootObject>', '</Model>']
    lines = header + prelude.lines + diagram_part.lines + tables_part.lines + refs_part.lines + tail
    Path(path).write_text('\r\n'.join(lines) + '\r\n', encoding='utf-8', newline='')
    return len(lines)


# --------------------------------------------------------------------------- LDM

def emit_ldm(spec, geometry, sizes, panels, title, path, adjust, limit=None):
    tables = spec['tables'] if limit is None else spec['tables'][:limit]
    by_code = {table['code']: table for table in spec['tables']}
    counter = Counter()
    prelude, entities_part, rels_part, diagram_part = (Sink(counter) for _ in range(4))
    # 属性编号先一次分配好：标识符、属性列表、联系两端的列都必须引同一批编号，
    # 否则标识符指向不存在的属性，PowerDesigner 就不认主标识符，图上也就没有 <pk>
    attr_ids = {(table['code'], column['code']): entities_part.next_id()
                for table in tables for column in table['columns']}

    prelude.add(1, '<o:Model Id="o2">')
    prelude.value(1, 'ObjectID', guid('ldm-model'))
    prelude.value(1, 'Name', '教务系统逻辑数据模型')
    prelude.value(1, 'Code', 'EDU_GLOBAL_LDM')
    prelude.value(1, 'CreationDate', STAMP)
    prelude.add(1, '<a:Creator/>')
    prelude.value(1, 'ModificationDate', STAMP)
    prelude.add(1, '<a:Modifier/>')
    prelude.value(1, 'Comment', f"关系模式投影：{len(tables)} 个实体、主键与外键列、{sum(len(t['references']) for t in tables)} 条引用")
    prelude.add(1, '<a:PackageOptionsText>[FolderOptions]</a:PackageOptionsText>')
    prelude.add(1, '<a:ModelOptionsText>[ModelOptions]</a:ModelOptionsText>')

    entity_ids, identifier_ids = {}, {}
    entities_part.add(1, '<c:Entities>')
    for table in tables:
        entity_id = entities_part.next_id()
        entity_ids[table['code']] = entity_id
        entities_part.add(1, f'<o:Entity Id="{entity_id}">')
        entities_part.value(2, 'ObjectID', guid('entity:' + table['code']))
        entities_part.value(2, 'Name', table['name'])
        entities_part.value(2, 'Code', table['code'].upper())
        entities_part.value(2, 'CreationDate', STAMP)
        entities_part.add(2, '<a:Creator/>')
        entities_part.value(2, 'ModificationDate', STAMP)
        entities_part.add(2, '<a:Modifier/>')
        identifier_id = entities_part.next_id()
        identifier_ids[table['code']] = identifier_id
        entities_part.add(2, '<c:Identifiers>')
        entities_part.add(2, f'<o:Identifier Id="{identifier_id}">')
        entities_part.value(3, 'ObjectID', guid('identifier:' + table['code']))
        entities_part.value(3, 'Name', f"{table['code']}_PK")
        entities_part.value(3, 'Code', f"{table['code'].upper()}_PK")
        entities_part.value(3, 'CreationDate', STAMP)
        entities_part.add(3, '<a:Creator/>')
        entities_part.value(3, 'ModificationDate', STAMP)
        entities_part.add(3, '<a:Modifier/>')
        entities_part.add(3, '<c:Identifier.Attributes>')
        for column in table['columns']:
            if not column['pk']:
                continue
            entities_part.add(3, f'<o:EntityAttribute Ref="{attr_ids[(table["code"], column["code"])]}"/>')
        entities_part.add(3, '</c:Identifier.Attributes>')
        entities_part.add(2, '</o:Identifier>')
        entities_part.add(2, '</c:Identifiers>')
        entities_part.add(2, '<c:PrimaryIdentifier>')
        entities_part.add(2, f'<o:Identifier Ref="{identifier_id}"/>')
        entities_part.add(2, '</c:PrimaryIdentifier>')
        entities_part.add(2, '<c:Attributes>')
        for column in table['columns']:
            attr_id = attr_ids[(table['code'], column['code'])]
            entities_part.add(2, f'<o:EntityAttribute Id="{attr_id}">')
            entities_part.value(3, 'ObjectID', guid(f"attr:{table['code']}.{column['code']}"))
            entities_part.value(3, 'Name', column['code'])
            entities_part.value(3, 'Code', column['code'].upper())
            entities_part.value(3, 'CreationDate', STAMP)
            entities_part.add(3, '<a:Creator/>')
            entities_part.value(3, 'ModificationDate', STAMP)
            entities_part.add(3, '<a:Modifier/>')
            entities_part.value(3, 'DataType', column['logical'])
            if column['length'] is not None:
                entities_part.value(3, 'Length', column['length'])
            if not column['nullable']:
                entities_part.value(3, 'LogicalAttribute.Mandatory', 1)
            entities_part.add(2, '</o:EntityAttribute>')
        entities_part.add(2, '</c:Attributes>')
        entities_part.add(1, '</o:Entity>')
    entities_part.add(1, '</c:Entities>')

    rels_part.add(1, '<c:Relationships>')
    relationship_ids = {}
    for table in tables:
        for number, ref in enumerate(table['references']):
            if ref['ref'] not in entity_ids:
                continue
            parent = by_code[ref['ref']]
            relationship_id = rels_part.next_id()
            relationship_ids[(table['code'], number)] = relationship_id
            identifying = all(col in table['pk'] for col in ref['cols'])
            rels_part.add(1, f'<o:Relationship Id="{relationship_id}">')
            rels_part.value(2, 'ObjectID', guid(f"rel:{table['code']}:{number}"))
            rels_part.value(2, 'Name', f"{parent['code']} → {table['code']}")
            rels_part.value(2, 'Code', f"R_{table['code'].upper()}_{parent['code'].upper()}")
            rels_part.value(2, 'CreationDate', STAMP)
            rels_part.add(2, '<a:Creator/>')
            rels_part.value(2, 'ModificationDate', STAMP)
            rels_part.add(2, '<a:Modifier/>')
            rels_part.value(2, 'Entity1ToEntity2RoleCardinality', '0..n')
            rels_part.value(2, 'Entity2ToEntity1RoleCardinality', '1..1')
            rels_part.add(2, '<c:Object1>')
            rels_part.add(2, f'<o:Entity Ref="{entity_ids[parent["code"]]}"/>')
            rels_part.add(2, '</c:Object1>')
            rels_part.add(2, '<c:Object2>')
            rels_part.add(2, f'<o:Entity Ref="{entity_ids[table["code"]]}"/>')
            rels_part.add(2, '</c:Object2>')
            rels_part.add(2, '<c:Joins>')
            for child_col, parent_col in ref['joins']:
                rels_part.add(2, f'<o:RelationshipJoin Id="{rels_part.next_id()}">')
                rels_part.value(3, 'ObjectID', guid(f"reljoin:{table['code']}:{number}:{child_col}"))
                rels_part.value(3, 'CreationDate', STAMP)
                rels_part.add(3, '<a:Creator/>')
                rels_part.value(3, 'ModificationDate', STAMP)
                rels_part.add(3, '<a:Modifier/>')
                rels_part.add(3, '<c:Object1>')
                rels_part.add(3, f'<o:EntityAttribute Ref="{attr_ids[(parent["code"], parent_col)]}"/>')
                rels_part.add(3, '</c:Object1>')
                rels_part.add(3, '<c:Object2>')
                rels_part.add(3, f'<o:EntityAttribute Ref="{attr_ids[(table["code"], child_col)]}"/>')
                rels_part.add(3, '</c:Object2>')
                rels_part.add(2, '</o:RelationshipJoin>')
            rels_part.add(2, '</c:Joins>')
            if identifying:
                rels_part.add(2, '<c:ParentIdentifier>')
                rels_part.add(2, f'<o:Identifier Ref="{identifier_ids[parent["code"]]}"/>')
                rels_part.add(2, '</c:ParentIdentifier>')
            rels_part.add(1, '</o:Relationship>')
    rels_part.add(1, '</c:Relationships>')

    diagram_part.add(1, '<c:LogicalDiagrams>')
    diagram_id = diagram_part.next_id()
    diagram_part.add(1, f'<o:LogicalDiagram Id="{diagram_id}">')
    diagram_part.value(2, 'ObjectID', guid('ldm-diagram'))
    diagram_part.value(2, 'Name', title)
    diagram_part.value(2, 'Code', 'GLOBAL')
    diagram_part.value(2, 'CreationDate', STAMP)
    diagram_part.add(2, '<a:Creator/>')
    diagram_part.value(2, 'ModificationDate', STAMP)
    diagram_part.add(2, '<a:Modifier/>')
    diagram_part.value(2, 'DisplayPreferences', prefs('ldm', adjust))
    diagram_part.value(2, 'PaperSize', f'({int(geometry.width)},{int(geometry.height)})')
    diagram_part.add(2, '<c:Symbols>')
    for panel in panels:
        write_panel(diagram_part, geometry, panel)
    refs = [((t['code'], index), t['code'], ref['ref']) for t in tables
            for index, ref in enumerate(t['references']) if ref['ref'] in entity_ids]
    paths = R2.route_all(sizes, [panel['rect'] for panel in panels],
                         (geometry.width, geometry.height), refs)
    symbol_ids = {}
    for table in tables:
        symbol_ids[table['code']] = diagram_part.next_id()
        diagram_part.counter.symbols += 1
    # 连线先写、框后写，PD 按集合顺序叠放：框盖住扎进框内的鸦脚
    for table in tables:
        for number, ref in enumerate(table['references']):
            if (table['code'], number) not in relationship_ids:
                continue
            path_points = paths[(table['code'], number)]
            symbol_id = diagram_part.next_id()
            diagram_part.counter.symbols += 1
            diagram_part.add(2, f'<o:RelationshipSymbol Id="{symbol_id}">')
            diagram_part.value(3, 'ObjectID', guid(f"ldm-relsymbol:{table['code']}:{number}"))
            diagram_part.value(3, 'Rect', geometry.bounds(path_points))
            diagram_part.value(3, 'ListOfPoints', geometry.points(path_points[::-1]))
            diagram_part.value(3, 'CornerStyle', CORNER)
            diagram_part.value(3, 'LineColor', bgr('#5a6b7a'))
            diagram_part.value(3, 'ShadowColor', 8421504)
            diagram_part.add(3, '<c:SourceSymbol>')
            diagram_part.add(3, f'<o:EntitySymbol Ref="{symbol_ids[ref["ref"]]}"/>')
            diagram_part.add(3, '</c:SourceSymbol>')
            diagram_part.add(3, '<c:DestinationSymbol>')
            diagram_part.add(3, f'<o:EntitySymbol Ref="{symbol_ids[table["code"]]}"/>')
            diagram_part.add(3, '</c:DestinationSymbol>')
            diagram_part.add(3, '<c:Object>')
            diagram_part.add(3, f'<o:Relationship Ref="{relationship_ids[(table["code"], number)]}"/>')
            diagram_part.add(3, '</c:Object>')
            diagram_part.add(2, '</o:RelationshipSymbol>')
    for table in tables:
        symbol_id = symbol_ids[table['code']]
        x, y, w, h = sizes[table['code']]
        diagram_part.add(2, f'<o:EntitySymbol Id="{symbol_id}">')
        diagram_part.value(3, 'ObjectID', guid('ldm-symbol:' + table['code']))
        diagram_part.value(3, 'IconMode', -1)
        diagram_part.value(3, 'Rect', geometry.rect(x, y, x + w, y + h))
        diagram_part.value(3, 'ShadowStyle', 0)
        diagram_part.value(3, 'LineColor', bgr(L.DOMAIN_BORDER[table['domain']]))
        diagram_part.value(3, 'FillColor', bgr(L.DOMAIN_FILL[table['domain']]))
        diagram_part.value(3, 'ShadowColor', 8421504)
        diagram_part.value(3, 'FontList', font_list('ldm'))
        diagram_part.add(3, '<c:Object>')
        diagram_part.add(3, f'<o:Entity Ref="{entity_ids[table["code"]]}"/>')
        diagram_part.add(3, '</c:Object>')
        diagram_part.add(2, '</o:EntitySymbol>')
    diagram_part.add(2, '</c:Symbols>')
    diagram_part.add(1, '</o:LogicalDiagram>')
    diagram_part.add(1, '</c:LogicalDiagrams>')
    diagram_part.add(1, '<c:DefaultDiagram>')
    diagram_part.add(1, f'<o:LogicalDiagram Ref="{diagram_id}"/>')
    diagram_part.add(1, '</c:DefaultDiagram>')

    header = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<?PowerDesigner AppLocale="UTF16" ID="{{{guid("ldm-model")}}}" Label="教务系统逻辑模型" '
        f'LastModificationDate="0" Name="教务系统逻辑模型" Objects="{counter.objects}" '
        f'Symbols="{counter.symbols}" Type="{LDM_TYPE}" signature="LDM_DATA_MODEL_XML" '
        f'version="16.5.0.3982"?>',
        '<!-- do not edit this file -->',
        '',
        '<Model xmlns:a="attribute" xmlns:c="collection" xmlns:o="object">',
        '<o:RootObject Id="o1">',
        '<c:Children>',
    ]
    tail = ['</o:Model>', '</c:Children>', '</o:RootObject>', '</Model>']
    lines = header + prelude.lines + diagram_part.lines + entities_part.lines + rels_part.lines + tail
    Path(path).write_text('\r\n'.join(lines) + '\r\n', encoding='utf-8', newline='')
    return len(lines)


# --------------------------------------------------------------------------- driver

def measure_grid(tables):
    sizes = {}
    for index, table in enumerate(tables):
        column, row = index % 12, index // 12
        height = 1400 + 500 * len(table['columns'])
        sizes[table['code']] = (6000 + column * 14000, 6000 + row * 20000, 7000, height)
    return sizes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', choices=('measure', 'final'), default='measure')
    parser.add_argument('--layout', type=Path)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--adjust', action='store_true',
                        help='final 段也置 Adjust to text=Yes，让 PD 重新适配符号尺寸')
    parser.add_argument('--out', type=Path, default=BUILD.parent / '模型')
    options = parser.parse_args()

    spec = json.loads((BUILD / 'model.json').read_text(encoding='utf-8'))
    tables = spec['tables']
    options.out.mkdir(parents=True, exist_ok=True)

    if options.phase == 'measure':
        sizes = measure_grid(tables)
        geometry = Geometry(180000, 200000)
        title = '尺寸探测稿'
        emit_pdm(spec, geometry, sizes, [], title, options.out / 'measure.pdm', True, options.limit)
        emit_ldm(spec, geometry, sizes, [], title, options.out / 'measure.ldm', True, options.limit)
        print('measure models written')
        return 0

    plan = json.loads(options.layout.read_text(encoding='utf-8'))
    width, height = plan['pdm_shape']
    emit_pdm(spec, Geometry(width, height), plan['pdm_sizes'], plan['pdm_panels'],
             plan['pdm_title'], options.out / '教务系统物理模型.pdm', options.adjust, options.limit)
    width, height = plan['ldm_shape']
    emit_ldm(spec, Geometry(width, height), plan['ldm_sizes'], plan['ldm_panels'],
             plan['ldm_title'], options.out / '教务系统逻辑模型.ldm', options.adjust, options.limit)
    print('models written', plan['pdm_shape'], plan['ldm_shape'], 'adjust', options.adjust)
    return 0


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    raise SystemExit(main())
