# -*- coding: utf-8 -*-
"""看概念模型现在有多少实体、属性、联系，以及校验脚本里写死的期望值。"""
import re
from pathlib import Path

base = Path(__file__).resolve().parent.parent

cdm = base / '模型' / '教务系统概念模型.cdm'
text = cdm.read_text(encoding='utf-8')
print('CDM 实体', len(re.findall(r'<o:Entity Id=', text)))
print('CDM 属性', len(re.findall(r'<o:EntityAttribute Id=', text)))
print('CDM 联系', len(re.findall(r'<o:Relationship Id=', text)))
print('CDM 视图', len(re.findall(r'<o:ConceptualDiagram Id=', text)))
print('CDM 头部', text.splitlines()[1][:220])

verify = (base / 'cdm' / 'verify_attributes.py').read_text(encoding='utf-8')
for line in verify.splitlines():
    if '== (54' in line or '== 54' in line or '== 96' in line or 'paper_width ==' in line:
        print('写死:', line.strip())

layout = base / 'cdm' / 'inputs' / 'selected-layout.json'
import json
plan = json.loads(layout.read_text('utf-8'))
print('布局 shape', plan.get('shape'), 'rects', len(plan.get('rects', {})), 'paths', len(plan.get('paths', {})))
print('布局面板', sorted(plan.get('panels', {})))
