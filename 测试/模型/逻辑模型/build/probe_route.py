# -*- coding: utf-8 -*-
"""试验：去掉 ReferenceSymbol 的显式折线，让 PowerDesigner 自己布线。

用法：python build/probe_route.py <源.pdm> <目标.pdm> [auto] [corner]
auto=1 时把「Activate automatic link routing」设为 Yes；corner 给 0..3 覆盖拐角样式。
"""
import re
import sys
from pathlib import Path

source, target = Path(sys.argv[1]), Path(sys.argv[2])
auto = len(sys.argv) > 3 and sys.argv[3] == '1'
corner = sys.argv[4] if len(sys.argv) > 4 else None

text = source.read_text(encoding='utf-8')
count = text.count('<a:ListOfPoints>')
text = re.sub(r'<a:ListOfPoints>.*?</a:ListOfPoints>', '', text, flags=re.S)
if auto:
    text = text.replace('Activate automatic link routing=No', 'Activate automatic link routing=Yes')
if corner is not None:
    text = re.sub(r'<a:CornerStyle>\d</a:CornerStyle>',
                  f'<a:CornerStyle>{corner}</a:CornerStyle>', text)
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(text, encoding='utf-8', newline='')
print(f'stripped {count} point lists -> {target} auto={auto} corner={corner}')
