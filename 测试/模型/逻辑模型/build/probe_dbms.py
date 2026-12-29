# -*- coding: utf-8 -*-
"""验证 DBMS 快捷方式与文件头 Target 属性的搭配。"""
import io
import re
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parent
TEMPLATE = Path(r'D:\233\PowerDesigner\Examples\project.pdm')
MINE = BUILD / '试' / 'measure.pdm'
TARGET = BUILD / '试'


def main() -> int:
    template = TEMPLATE.read_text(encoding='utf-8')
    mine = MINE.read_text(encoding='utf-8')
    sybase = re.search(r'<c:DBMS>.*?</c:DBMS>', template, re.S).group(0)
    my_dbms = re.search(r'<c:DBMS>.*?</c:DBMS>', mine, re.S).group(0)

    def set_target(text, value):
        return re.sub(r'Target="[^"]*"', f'Target="{value}"', text, count=1)

    y1 = mine.replace(my_dbms, sybase)
    (TARGET / 'y1_sybase_dbms.pdm').write_text(y1, encoding='utf-8', newline='')
    (TARGET / 'y2_target_sybase.pdm').write_text(
        set_target(mine, 'Sybase SQL Anywhere 11'), encoding='utf-8', newline='')
    y3 = set_target(mine.replace(my_dbms, ''), 'Sybase SQL Anywhere 11')
    (TARGET / 'y3_nodbms.pdm').write_text(y3, encoding='utf-8', newline='')
    (TARGET / 'y4_target_none.pdm').write_text(
        set_target(mine, ''), encoding='utf-8', newline='')
    print('written y1..y4')
    return 0


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    raise SystemExit(main())
