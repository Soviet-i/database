# -*- coding: utf-8 -*-
"""从设计说明书正文里解析关系模式清单、核心表字段、关键字段与索引，落地成 JSON。

用法：python spec_doc.py <设计说明书.md> <输出 JSON>
解析是逐字取表格，不做推断；表结构以外的判断放在 build_model.py。
"""
import io
import json
import re
import sys
from pathlib import Path

CODE = re.compile(r'`([^`]+)`')
CAPTION = re.compile(r'^\*\*附?表 (6-\d+|C-\d+|D-\d+)　(.*)\*\*$')


def cells(line: str) -> list[str]:
    body = line.strip()
    if body.startswith('|'):
        body = body[1:]
    if body.endswith('|'):
        body = body[:-1]
    return [part.strip() for part in body.split('|')]


def read_tables(path: Path) -> dict[str, tuple[str, list[str], list[list[str]]]]:
    """返回 {表号: (标题, 表头, 数据行)}，表号形如 6-1、C-1、D-1。"""
    result = {}
    lines = path.read_text(encoding='utf-8').splitlines()
    index = 0
    while index < len(lines):
        found = CAPTION.match(lines[index].strip())
        if not found:
            index += 1
            continue
        number, title = found.group(1), found.group(2)
        index += 1
        while index < len(lines) and not lines[index].strip():
            index += 1
        rows = []
        while index < len(lines) and lines[index].strip().startswith('|'):
            rows.append(cells(lines[index]))
            index += 1
        if len(rows) < 2:
            raise RuntimeError(f'表 {number} 表格为空')
        result[number] = (title, rows[0], rows[2:])
    return result


def split_fk(cell: str, pk: list[str]) -> list[dict]:
    """把外键单元格拆成若干条引用。"""
    text = cell.strip()
    if not text or text in ('—', '-', '—（申请人为逻辑引用）'):
        return []
    refs = []
    for part in re.split(r'[；;]', text):
        part = part.strip().rstrip('。')
        if '→' not in part:
            continue
        head, tail = part.split('→', 1)
        preset = pk if '两列均' in head else None
        refs.append((head, tail, part, preset))
    result = []
    for head, tail, part, preset in refs:
        names = CODE.findall(tail)
        if not names:
            raise RuntimeError(f'外键单元格缺少被引用表：{part}')
        ref = names[0]
        groups = re.findall(r'[(（]([^)）]*)[)）]', head)
        if preset:
            # 「两列均 → 父表」是两条独立引用，不是一条复合引用
            columns = [[col] for col in preset]
        elif groups:
            columns = [[code for code in CODE.findall(group)] for group in groups]
        else:
            columns = [[code] for code in CODE.findall(head)]
        if not columns:
            raise RuntimeError(f'外键单元格缺少列：{part}')
        nullable = '可空' in part
        logical = '逻辑引用' in part
        for group in columns:
            result.append(dict(cols=group, ref=ref, nullable=nullable, logical=logical))
    return result


def split_list(cell: str) -> list[str]:
    text = cell.strip()
    if not text or text in ('—', '-'):
        return []
    return [code for code in CODE.findall(text)]


def main() -> int:
    doc = Path(sys.argv[1])
    out = Path(sys.argv[2])
    tables = read_tables(doc)
    tables.update(read_tables(doc.parent / '设计说明书-附录/附录C_关系模式与表结构明细.md'))

    schema = []
    for row in tables['C-1'][2]:
        if len(row) < 7:
            raise RuntimeError(f'表 C-1 行不完整：{row}')
        number, name, cn, pk, uk, fk, domain = row[:7]
        uk_text = uk.replace('`', '').strip()
        pk_columns = split_list(pk)
        schema.append(dict(
            no=int(number),
            code=CODE.findall(name)[0],
            name=cn,
            pk=pk_columns,
            uk=[] if uk_text in ('—', '-', '') else [split_list(part) for part in re.split(r'[；;]', uk)],
            fk=split_fk(fk, pk_columns),
            domain=domain.strip(),
        ))

    columns = {}
    for number in [*range(2, 22), *range(28, 38)]:
        title, header, rows = tables[f'C-{number}']
        code = CODE.findall(title)[0]
        items = []
        for row in rows:
            if len(row) < 7:
                raise RuntimeError(f'表 C-{number} 行不完整：{row}')
            _, cn, col, kind, nullable, key, note = row[:7]
            items.append(dict(
                code=CODE.findall(col)[0],
                name=cn,
                type=kind,
                nullable=nullable == '是',
                key=key.strip(),
                note=note,
            ))
        columns[code] = items

    key_fields = {}
    for number in range(22, 27):
        _, _, rows = tables[f'C-{number}']
        for row in rows:
            if len(row) < 6:
                raise RuntimeError(f'表 C-{number} 行不完整：{row}')
            _, name, cn, pk, keys, _note = row[:6]
            key_fields[CODE.findall(name)[0]] = split_list(keys)

    indexes = []
    for row in tables['6-8'][2]:
        if len(row) < 6:
            raise RuntimeError(f'表 6-8 行不完整：{row}')
        _, source, table, cols, kind, reason = row[:6]
        indexes.append(dict(source=source, table=CODE.findall(table)[0],
                            cols=split_list(cols) or [cols.strip()], kind=kind.strip(),
                            reason=reason))

    payload = dict(schema=schema, columns=columns, key_fields=key_fields, indexes=indexes)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')

    print('tables', len(schema), 'core column sets', len(columns),
          'key-field sets', len(key_fields), 'indexes', len(indexes))
    missing = [row['code'] for row in schema if row['code'] not in columns and row['code'] not in key_fields]
    print('no field detail:', missing)
    print('fk entries', sum(len(row['fk']) for row in schema))
    print('domain counts:')
    for domain in sorted({row['domain'] for row in schema}):
        print('  ', domain, sum(1 for row in schema if row['domain'] == domain))
    return 0


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    raise SystemExit(main())
