# -*- coding: utf-8 -*-
"""DBMS 三态试验：完全不设、空 Target、以及一致的 MySQL。"""
import io
import re
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parent
BASE = BUILD / '试' / 't1_diagram.pdm'
MINE = BUILD / '试' / 'measure.pdm'
TARGET = BUILD / '试'


def main() -> int:
    base = BASE.read_text(encoding='utf-8')
    mine = MINE.read_text(encoding='utf-8')
    my_dbms = re.search(r'<c:DBMS>.*?</c:DBMS>', mine, re.S).group(0)

    def write(name, text):
        (TARGET / name).write_text(text, encoding='utf-8', newline='')
        print('written', name)

    no_dbms = re.sub(r'<c:DBMS>.*?</c:DBMS>', '', base, count=1, flags=re.S)
    write('q1_no_dbms.pdm', re.sub(r'Target="[^"]*" ', '', no_dbms, count=1))
    write('q2_empty_target.pdm', re.sub(r'Target="[^"]*"', 'Target=""', no_dbms, count=1))
    consistent = base.replace(re.search(r'<c:DBMS>.*?</c:DBMS>', base, re.S).group(0), my_dbms)
    consistent = re.sub(r'Target="[^"]*"', 'Target="MySQL 5.0"', consistent, count=1)
    write('q3_mysql.pdm', consistent)
    return 0


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    raise SystemExit(main())
