# -*- coding: utf-8 -*-
"""生成一份标定模型：5 张表各一列，列名长度递增，用来量出 PD 的字符宽度与行高。"""
import io
import json
import sys
from pathlib import Path

import emit
import layout as L

BUILD = Path(__file__).resolve().parent
TARGET = BUILD / '试'

NAMES = {5: 'aaaaa', 10: 'aaaaaaaaaa', 15: 'aaaaaaaaaaaaaaa', 20: 'aaaaaaaaaaaaaaaaaaaa',
         25: 'aaaaaaaaaaaaaaaaaaaaaaaaa'}


def main() -> int:
    tables = []
    sizes = {}
    x = 4000
    y = 4000
    for index, (length, name) in enumerate(NAMES.items()):
        code = f't{length}'
        tables.append(dict(code=code, name=code, domain='公共', pk=[name], references=[],
                           columns=[dict(code=name, name=name, type='int', length=None, scale=None,
                                         logical='I', pk=True, fk=False, uk=False, nullable=False,
                                         note='')]))
        sizes[code] = (x, y, 40000, 1400 + 500)
        x += 44000
    spec = dict(tables=tables, indexes={})
    geometry = emit.Geometry(40000, 14000)
    TARGET.mkdir(parents=True, exist_ok=True)
    emit.emit_pdm(spec, geometry, sizes, [], '标定', TARGET / 'calib.pdm', False)
    print('calib written')
    return 0


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    raise SystemExit(main())
