# -*- coding: utf-8 -*-
"""补上 PD 可能要求的空集合与 History，看是否就能打开。"""
import io
import re
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parent
TEMPLATE = Path(r'D:\233\PowerDesigner\Examples\project.pdm')
MINE = BUILD / '试' / 'measure.pdm'
TARGET = BUILD / '试'

EMPTY = ('<c:BusinessRules></c:BusinessRules>'
         '<c:Domains></c:Domains>'
         '<c:DefaultGroups></c:DefaultGroups>'
         '<c:TargetModels></c:TargetModels>')


def main() -> int:
    template = TEMPLATE.read_text(encoding='utf-8')
    mine = MINE.read_text(encoding='utf-8')
    history = re.search(r'<a:History>.*?</a:History>', template, re.S).group(0)
    description = re.search(r'<a:Description>.*?</a:Description>', template, re.S).group(0)
    extended = re.search(r'<a:ExtendedAttributesText>.*?</a:ExtendedAttributesText>', template, re.S).group(0)

    anchor = '<c:DefaultDiagram>'
    x1 = mine.replace('<c:DefaultDiagram>', EMPTY + '<c:DefaultDiagram>', 1)
    (TARGET / 'x1_empty_collections.pdm').write_text(x1, encoding='utf-8', newline='')
    print('written x1')

    anchor_model = '<a:GenerationOrigins/>'
    x2 = mine.replace(anchor_model, history + anchor_model, 1)
    (TARGET / 'x2_history.pdm').write_text(x2, encoding='utf-8', newline='')
    print('written x2')

    x3 = mine.replace(anchor_model, history + description + extended + anchor_model, 1)
    x3 = x3.replace('<c:DefaultDiagram>', EMPTY + '<c:DefaultDiagram>', 1)
    (TARGET / 'x3_all.pdm').write_text(x3, encoding='utf-8', newline='')
    print('written x3')
    return 0


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    raise SystemExit(main())
