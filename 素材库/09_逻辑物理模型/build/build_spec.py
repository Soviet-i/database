# -*- coding: utf-8 -*-
"""把 spec_doc.json（正文表格）与概念模型（属性类型标记）合成建库规格。

产物：build/model.json —— 全部表的列、键、引用、索引，供 emit.py 出 LDM/PDM。

两遍走：先定每张表自己的列（主键、正文核心字段表、正文关键字段、概念层属性），
再按正文写明的外键把被引用表的主键列复制进来，列名与外键列名取被引用表的主键名。
"""
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parent
ROOT = BUILD.parent.parent.parent
DOC_SPEC = BUILD / 'spec_doc.json'
MODEL_MODULE = ROOT / '素材库/05_概念ER图/cdm/model/model.py'

# 概念层标记 → MySQL 类型（表 6-6）
def physical(marker: str) -> tuple[str, int | None, int | None]:
    text = (marker or '').strip().upper()
    if text == 'TXT':
        return 'TEXT', None, None
    if text == 'JSON':
        return 'JSON', None, None
    if text == 'I':
        return 'INT', None, None
    if text == 'TI':
        return 'TINYINT', None, None
    if text == 'D':
        return 'DATE', None, None
    if text == 'TM':
        return 'TIME', None, None
    if text == 'DT':
        return 'DATETIME', None, 3
    if text == 'BL':
        return 'TINYINT', 1, None
    found = re.match(r'^(VA|A|N)(\d+)(?:,(\d+))?$', text)
    if not found:
        raise ValueError(f'未知类型标记 {marker!r}')
    kind, size, scale = found.group(1), int(found.group(2)), found.group(3)
    if kind == 'A':
        return 'CHAR', size, None
    if kind == 'VA':
        return 'VARCHAR', size, None
    return 'DECIMAL', size, int(scale or 0)


def logical(base: str, length: int | None, scale: int | None) -> str:
    """物理类型 → 逻辑类型标记，只用于 LDM 的类型标注。"""
    if base == 'CHAR':
        return f'A{length}'
    if base == 'VARCHAR':
        return f'VA{length}'
    if base == 'DECIMAL':
        return f'N{length},{scale}' if scale else f'N{length}'
    if base == 'TINYINT':
        return 'BL' if length == 1 else 'TI'
    return {'INT': 'I', 'DATE': 'D', 'TIME': 'TM', 'DATETIME': 'DT', 'TEXT': 'TXT', 'JSON': 'JSON'}[base]


def type_text(base: str, length: int | None, scale: int | None) -> str:
    """物理类型 → PDM 里的类型写法，位数与小数位一律写全。"""
    if base == 'DATETIME':
        return f'DATETIME({scale})' if scale is not None else 'DATETIME'
    if base == 'TIME':
        return 'TIME'
    if base == 'TINYINT':
        return f'TINYINT({length})' if length is not None else 'TINYINT'
    if base == 'DECIMAL':
        return f'DECIMAL({length},{scale or 0})'
    if base in ('CHAR', 'VARCHAR'):
        return f'{base}({length})'
    return base


def parse_type(text: str) -> tuple[str, int | None, int | None]:
    found = re.match(r'^([A-Z]+)(?:\((\d+)(?:,(\d+))?\))?$', text.strip().upper())
    if not found:
        raise ValueError(f'无法解析类型 {text!r}')
    base = found.group(1)
    first = int(found.group(2)) if found.group(2) else None
    second = int(found.group(3)) if found.group(3) else None
    # DATETIME(3) 里的 3 是小数秒精度，不是长度
    if base == 'DATETIME':
        return base, None, first if first is not None else 0
    return base, first, second


# 正文没给类型、由设计口径补的列（M:N 关系表携带的联系属性，见 6.1.1 第 3 条）
EXTRA_TYPES = {
    'teach_role': 'A1',
    'assigned_hours': 'I',
    'is_primary': 'BL',
    'prereq_type': 'A1',
    'min_score': 'N5,1',
    'invigilator_role': 'A1',
    'granted_at': 'DT',
    'subject_type': 'A10',
    'subject_no': 'A20',
    'role': 'A10',
    'role_type': 'A10',
    # 代理键：概念层不出现，类型由正文口径补
    'req_no': 'I',
}

# 概念模型与正文的少数命名差异
RENAME = {
    ('STUDENT', 'ID_CARD'): ('id_card_hash', '证件号哈希', 'A64'),
    ('TEACHER', 'ID_CARD'): ('id_card_hash', '证件号哈希', 'A64'),
}

# 毕设课题与阶段提交可以先存在、后发起审批，这些关键字段允许为空
NULLABLE_KEY_FIELDS = {
    ('thesis_topic', 'apply_time'),
    ('thesis_topic', 'approval_no'),
    ('thesis_topic', 'current_step'),
    ('thesis_topic', 'approval_status'),
    ('thesis_material', 'approval_no'),
    ('thesis_material', 'current_step'),
    ('thesis_material', 'approval_status'),
}


def load_cdm() -> dict:
    spec = importlib.util.spec_from_file_location('cdm_model', MODEL_MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.MODEL


def make_column(code, name, base, length, scale, *, pk=False, fk=False, uk=False,
                nullable=True, note=''):
    return dict(code=code, name=name, pk=pk, fk=fk, uk=uk, nullable=nullable, note=note,
                base=base, length=length, scale=scale,
                logical=logical(base, length, scale),
                type=type_text(base, length, scale))


def main() -> int:
    doc = json.loads(DOC_SPEC.read_text(encoding='utf-8'))
    cdm = load_cdm()
    entities = {item['code']: item for item in cdm['entities']}
    marker_of = {(code, attr[1]): attr[2] for code, entity in entities.items() for attr in entity['attrs']}

    tables = []
    warnings = []
    pending = {}
    for row in doc['schema']:
        code, pk, entity = row['code'], row['pk'], row['code'].upper()
        columns: dict[str, dict] = {}
        pending[code] = list(pk)

        def own(col_code, **kwargs):
            if col_code in columns:
                current = columns[col_code]
                for flag in ('pk', 'fk', 'uk'):
                    if kwargs.get(flag):
                        current[flag] = True
                return current
            columns[col_code] = make_column(col_code, **kwargs)
            return columns[col_code]

        fk_cols = {col for item in row['fk'] for col in item['cols']}

        detail = doc['columns'].get(code)
        if detail:
            for item in detail:
                base, length, scale = parse_type(item['type'])
                own(item['code'], name=item['name'], base=base, length=length, scale=scale,
                    pk=item['key'] == 'PK', fk=item['key'] == 'FK', uk=item['key'] == 'UK',
                    nullable=item['nullable'], note=item['note'])
        else:
            for field in doc['key_fields'].get(code, []):
                if field in columns or field in fk_cols:
                    continue
                marker = marker_of.get((entity, field.upper())) or EXTRA_TYPES.get(field)
                if marker is None:
                    warnings.append(f'{code}.{field} 缺类型，按 VARCHAR(50) 处理')
                    marker = 'VA50'
                base, length, scale = physical(marker)
                own(field, name=field, base=base, length=length, scale=scale,
                    nullable=(code, field) in NULLABLE_KEY_FIELDS)

        if not detail and entity in entities:
            for attr in entities[entity]['attrs']:
                attr_code, flags = attr[1], (attr[3] if len(attr) > 3 else '')
                if attr_code in ('CODE', 'NO', 'ID') and 'PK' in flags:
                    continue
                if 'PK' in flags and attr_code.lower() not in pk:
                    # 自有标识在正文里改了名（PERIOD→period_no、VER_NO→rule_ver_no），留给主键列对号
                    continue
                if (entity, attr_code) in RENAME:
                    new_code, new_name, marker = RENAME[(entity, attr_code)]
                    base, length, scale = physical(marker)
                    own(new_code, name=new_name, base=base, length=length, scale=scale,
                        uk='UQ' in flags, nullable='NN' not in flags)
                    continue
                if attr_code.lower() in fk_cols:
                    continue
                base, length, scale = physical(attr[2])
                own(attr_code.lower(), name=attr[0], base=base, length=length, scale=scale,
                    uk='UQ' in flags, nullable='NN' not in flags)

        tables.append(dict(code=code, name=row['name'], domain=row['domain'], pk=pk,
                           columns=columns, fk=row['fk'], unique=row['uk']))

    by_code = {table['code']: table for table in tables}

    # 核心表给的列类型是准绳：非核心表里的键列取核心表的类型，外键连接不会类型错位。
    # 非键列各按自己的属性标记取类型——同名的非键列（结论、时刻、存储路径一类）语义不同，
    # 一律按核心表拉平会把 TEXT 式的自由文本塞给编码列。
    preferred = {}
    for row in doc['schema']:
        for item in doc['columns'].get(row['code'], []):
            preferred.setdefault(item['code'], parse_type(item['type']))

    key_columns = set()
    for row in doc['schema']:
        key_columns.update(row['pk'])
        for item in row['fk']:
            key_columns.update(item['cols'])

    def apply_type(column, base, length, scale):
        column['base'], column['length'], column['scale'] = base, length, scale
        column['logical'] = logical(base, length, scale)
        column['type'] = type_text(base, length, scale)
        return column

    for table in tables:
        if table['code'] in doc['columns']:
            continue
        for col, column in table['columns'].items():
            if col in preferred and col in key_columns:
                apply_type(column, *preferred[col])

    # 主键列（正文给的名字）分三轮取类型：继承自父表 → 自有标识 → 自有属性按名对照
    def inherited_source(table, col):
        """子列继承父表同位置主键列的类型；不能一律拿父表第一个主键列顶替。"""
        for item in table['fk']:
            parent = by_code[item['ref']]
            parent_pk = parent['pk']
            if not parent_pk or col not in item['cols']:
                continue
            if len(item['cols']) == len(parent_pk):
                pairs = dict(zip(item['cols'], parent_pk))
                return parent, pairs[col]
            if len(parent_pk) == 1:
                return parent, parent_pk[0]
        return None

    for _round in range(6):
        pool = {}
        for table in tables:
            for col, column in table['columns'].items():
                if column['pk']:
                    pool.setdefault(col, column)
        unresolved = 0
        for table in tables:
            entity = table['code'].upper()
            for col in table['pk']:
                if col in table['columns']:
                    table['columns'][col]['pk'] = True
                    table['columns'][col]['nullable'] = False
                    continue
                source = None
                if col in preferred:
                    source = make_column(col, col, *preferred[col])
                elif col in EXTRA_TYPES:
                    source = make_column(col, col, *physical(EXTRA_TYPES[col]))
                elif col in pool:
                    source = pool[col]
                else:
                    inherited = inherited_source(table, col)
                    if inherited and inherited[1] in pool:
                        source = pool[inherited[1]]
                if source is None:
                    unresolved += 1
                    continue
                table['columns'][col] = make_column(col, col, source['base'], source['length'],
                                                    source['scale'], pk=True, nullable=False)
        if not unresolved:
            break

    # 仍未定的：先用全库已解析的主键池，再按列名对照自有属性
    for _sweep in range(3):
        for _pass in range(4):
            pool = {}
            for table in tables:
                for col, column in table['columns'].items():
                    if column['pk']:
                        pool.setdefault(col, column)
            progress = 0
            for table in tables:
                entity = table['code'].upper()
                attrs = entities[entity]['attrs'] if entity in entities else []
                by_name = {attr[1].lower(): attr for attr in attrs}
                for col in table['pk']:
                    if col in table['columns']:
                        continue
                    source = None
                    if col in pool:
                        source = pool[col]
                    else:
                        inherited = inherited_source(table, col)
                        if inherited and inherited[1] in pool:
                            source = pool[inherited[1]]
                    if source is not None:
                        table['columns'][col] = make_column(col, col, source['base'], source['length'],
                                                            source['scale'], pk=True, nullable=False)
                        progress += 1
                        continue
                    attr = by_name.get(col)
                    if attr is None:
                        continue
                    table['columns'][col] = make_column(col, col, *physical(attr[2]), pk=True, nullable=False)
                    progress += 1
            if not progress:
                break

        # 正文改了名字的主键列，按自有属性顺序对号（如 PERIOD→period_no、VER_NO→rule_ver_no）
        for table in tables:
            entity = table['code'].upper()
            attrs = entities[entity]['attrs'] if entity in entities else []
            taken = {col.upper() for col in table['columns']}
            for col in table['pk']:
                if col in table['columns']:
                    continue
                leftover = [attr for attr in attrs if attr[1].upper() not in taken]
                if not leftover:
                    continue
                attr = leftover[0]
                taken.add(attr[1].upper())
                table['columns'][col] = make_column(col, col, *physical(attr[2]), pk=True, nullable=False)
        if all(col in table['columns'] for table in tables for col in table['pk']):
            break

    missing = [f"{table['code']}.{col}" for table in tables for col in table['pk']
               if col not in table['columns']]
    if missing:
        raise RuntimeError(f'主键缺类型：{missing}')

    for table in tables:
        ordered = {col: table['columns'][col] for col in table['pk']}
        for col, column in table['columns'].items():
            if col not in ordered:
                ordered[col] = column
        table['columns'] = ordered

    # 第二遍：外键列取被引用表的主键名与类型
    references = {}
    for table in tables:
        refs = []
        for item in table['fk']:
            parent = by_code[item['ref']]
            if item['logical']:
                # 逻辑引用不建外键：只留列与注释，列宽沿被引用表的同名列
                for child_col in item['cols']:
                    source = parent['columns'].get(child_col) or next(iter(parent['columns'].values()))
                    if child_col not in table['columns']:
                        table['columns'][child_col] = make_column(
                            child_col, source['name'], source['base'], source['length'], source['scale'],
                            fk=False, nullable=True, note='逻辑引用')
                    else:
                        current = table['columns'][child_col]
                        current['nullable'] = True
                        current['note'] = (current['note'] + '；逻辑引用').strip('；')
                continue
            if len(item['cols']) == len(parent['pk']):
                pairs = list(zip(item['cols'], parent['pk']))
            elif len(parent['pk']) == 1:
                pairs = [(child, parent['pk'][0]) for child in item['cols']]
            else:
                raise RuntimeError(f"{table['code']} 外键列 {item['cols']} 与 {parent['code']} 主键 {parent['pk']} 不对齐")
            joins = []
            for child_col, parent_col in pairs:
                source = parent['columns'][parent_col]
                if child_col not in table['columns']:
                    table['columns'][child_col] = make_column(
                        child_col, source['name'], source['base'], source['length'], source['scale'],
                        fk=not item['logical'], nullable=item['nullable'] or item['logical'],
                        note='逻辑引用' if item['logical'] else '')
                else:
                    current = table['columns'][child_col]
                    current['fk'] = current['fk'] or not item['logical']
                    if item['nullable'] or item['logical']:
                        current['nullable'] = True
                    if item['logical']:
                        current['note'] = (current['note'] + '；逻辑引用').strip('；')
                joins.append([child_col, parent_col])
            if not item['logical']:
                refs.append(dict(cols=item['cols'], ref=item['ref'], nullable=item['nullable'],
                                 joins=joins))
        references[table['code']] = refs
        for group in table['unique']:
            for col in group:
                if col in table['columns']:
                    table['columns'][col]['uk'] = True
        table['references'] = refs

    indexes = {}
    for item in doc['indexes']:
        indexes.setdefault(item['table'], []).append(item)

    # 同名列全库统一成主键列的类型，外键连接的两端类型必须一致
    canonical = {}
    for table in tables:
        for col in table['pk']:
            canonical.setdefault(col, table['columns'][col])
    for table in tables:
        for col, column in table['columns'].items():
            source = canonical.get(col)
            if source is not None and source is not column:
                apply_type(column, source['base'], source['length'], source['scale'])
    for table in tables:
        for ref in table['references']:
            parent = by_code[ref['ref']]
            for child_col, parent_col in ref['joins']:
                source = parent['columns'][parent_col]
                apply_type(table['columns'][child_col], source['base'], source['length'], source['scale'])

    payload = dict(tables=[dict(code=t['code'], name=t['name'], domain=t['domain'], pk=t['pk'],
                                columns=list(t['columns'].values()), references=t['references'],
                                unique=t['unique'])
                           for t in tables],
                   indexes=indexes)
    (BUILD / 'model.json').write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')

    total_columns = sum(len(t['columns']) for t in payload['tables'])
    total_refs = sum(len(t['references']) for t in payload['tables'])
    print('tables', len(payload['tables']), 'columns', total_columns, 'references', total_refs,
          'indexed tables', len(indexes))
    print('warnings', len(warnings))
    for line in warnings[:40]:
        print('  ', line)
    return 0


def fail(message: str):
    raise RuntimeError(message)


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    raise SystemExit(main())
