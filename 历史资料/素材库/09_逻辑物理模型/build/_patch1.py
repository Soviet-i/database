# -*- coding: utf-8 -*-
"""一次性修补 emit.py：PI 的 ID 与模型 ObjectID 取同一个 GUID；时间戳用真实值。"""
from pathlib import Path

path = Path(__file__).resolve().parent / 'emit.py'
text = path.read_text(encoding='utf-8')
text = text.replace("'CreationDate', 0)", "'CreationDate', STAMP)")
text = text.replace("'ModificationDate', 0)", "'ModificationDate', STAMP)")
text = text.replace("FONT = 'Microsoft YaHei,9,N'", "FONT = 'Microsoft YaHei,9,N'\nSTAMP = 1730000000")
text = text.replace("ID=\"{{{guid(\"pdm\")}}}\"", "ID=\"{{{guid('pdm-model')}}}\"")
text = text.replace("ID=\"{{{guid(\"ldm\")}}}\"", "ID=\"{{{guid('ldm-model')}}}\"")
path.write_text(text, encoding='utf-8')
print('patched', text.count('STAMP'))
