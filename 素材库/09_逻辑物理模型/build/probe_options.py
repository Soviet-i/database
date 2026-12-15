# -*- coding: utf-8 -*-
"""把模板里的 PackageOptionsText / ModelOptionsText 灌进我的模型，验证是不是空壳选项文本的问题。"""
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

    options = re.search(r'<a:PackageOptionsText>.*?</a:PackageOptionsText>', template, re.S).group(0)
    model_options = re.search(r'<a:ModelOptionsText>.*?</a:ModelOptionsText>', template, re.S).group(0)

    filled = mine.replace('<a:PackageOptionsText>[FolderOptions]</a:PackageOptionsText>', options)
    filled = filled.replace('<a:ModelOptionsText>[ModelOptions]</a:ModelOptionsText>', model_options)
    (TARGET / 'u1_options.pdm').write_text(filled, encoding='utf-8', newline='')
    print('written u1_options.pdm')

    # u2：只灌 PackageOptionsText
    only_package = mine.replace('<a:PackageOptionsText>[FolderOptions]</a:PackageOptionsText>', options)
    (TARGET / 'u2_package.pdm').write_text(only_package, encoding='utf-8', newline='')
    print('written u2_package.pdm')

    # u3：只灌 ModelOptionsText
    only_model = mine.replace('<a:ModelOptionsText>[ModelOptions]</a:ModelOptionsText>', model_options)
    (TARGET / 'u3_model.pdm').write_text(only_model, encoding='utf-8', newline='')
    print('written u3_model.pdm')
    return 0


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    raise SystemExit(main())
