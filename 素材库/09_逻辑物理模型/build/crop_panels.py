# -*- coding: utf-8 -*-
"""把 PD 导出的 EMF 渲染成 PNG，并按面板矩形裁出全局图与分域图。

用法：python crop_panels.py <emf> <layout.json> <输出目录> [倍数] [pdm|ldm]
"""
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image

BUILD = Path(__file__).resolve().parent
NAMES = {'pdm': '图6-2_物理数据模型', 'ldm': '图6-1_逻辑数据模型'}


def render(emf: Path, scale: float) -> Image.Image:
    """调用 emf_to_png.ps1 渲染（32 位 PowerShell 与 GDI+ 的 EMF 解码）。"""
    import subprocess
    converter = BUILD.parent.parent / '05_概念ER图' / 'cdm' / 'emf_to_png.ps1'
    target = BUILD / '试' / f'render@{scale:g}.png'
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['C:/Windows/SysWOW64/WindowsPowerShell/v1.0/powershell.exe', '-NoProfile',
                    '-ExecutionPolicy', 'Bypass', '-File', str(converter),
                    '-EmfPath', str(emf), '-PngPath', str(target), '-Scale', str(scale)],
                   check=True, capture_output=True)
    return Image.open(target).convert('RGB')


def trim(image: Image.Image):
    gray = np.array(image.convert('L'))
    mask = gray < 250
    columns = np.where(mask.any(axis=0))[0]
    rows = np.where(mask.any(axis=1))[0]
    box = (int(columns.min()), int(rows.min()), int(columns.max()) + 1, int(rows.max()) + 1)
    return image.crop(box), box


def fit_mapping(image: Image.Image, panels):
    """用九块面板的边框色标定模型坐标到像素的换算，返回 (scale_x, scale_y, ox, oy)。

    面板边框是该颜色在最外层的唯一用途（框内表框的边都在面板以内），所以边框色的外接框
    就是面板矩形本身。单块标定会被一两个像素的取整误差放大成远端十几像素的偏移，这里把
    九块面板的左右上下边一起做最小二乘，比例与偏移都是拟合出来的。
    """
    array = np.array(image)
    xs, ys = [], []
    for panel in panels:
        rgb = tuple(int(panel['border'][i:i + 2], 16) for i in (1, 3, 5))
        rows, columns = np.where(np.all(array == rgb, axis=2))
        if not len(columns):
            continue
        x1, y1, x2, y2 = panel['rect']
        xs += [(int(columns.min()), x1), (int(columns.max()) + 1, x2)]
        ys += [(int(rows.min()), y1), (int(rows.max()) + 1, y2)]
    if not xs or not ys:
        raise SystemExit('找不到面板边框的颜色，无法标定裁切范围')
    scale_x, ox = np.polyfit([model for _, model in xs], [pixel for pixel, _ in xs], 1)
    scale_y, oy = np.polyfit([model for _, model in ys], [pixel for pixel, _ in ys], 1)
    return scale_x, scale_y, ox, oy


def main() -> int:
    emf = Path(sys.argv[1])
    plan = __import__('json').loads(Path(sys.argv[2]).read_text(encoding='utf-8'))
    out = Path(sys.argv[3])
    scale = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
    kind = sys.argv[5] if len(sys.argv) > 5 else 'pdm'
    out.mkdir(parents=True, exist_ok=True)

    image = render(emf, scale)
    trimmed, box = trim(image)
    trimmed.save(out / f'{NAMES[kind]}.png')
    print('global', trimmed.size, 'ink box', box)
    if kind == 'ldm':
        return 0

    panels = plan[f'{kind}_panels']
    scale_x, scale_y, ox, oy = fit_mapping(trimmed, panels)
    print('scale', round(scale_x, 6), round(scale_y, 6))
    pad = 12
    for panel in panels:
        x1, y1, x2, y2 = panel['rect']
        crop = (int(x1 * scale_x + ox) - pad, int(y1 * scale_y + oy) - pad,
                int(x2 * scale_x + ox) + pad, int(y2 * scale_y + oy) + pad)
        crop = (max(crop[0], 0), max(crop[1], 0),
                min(crop[2], trimmed.width), min(crop[3], trimmed.height))
        piece = trimmed.crop(crop)
        piece.save(out / f"图{panel['code']}_物理数据模型.png")
        print(panel['code'], piece.size)
    return 0


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    raise SystemExit(main())
