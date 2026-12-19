
"""把全局 EMF 的 2 倍渲染图切成图 7-1 与九幅域面板图。

裁切范围按域自身的内容定，不按 3x3 等分格：左右以本域标题条为准留白（九幅因此等宽），
上沿压在标题条上一小段，下沿跟到本域最低实体框再留一段并让到空白行上，
既避免整格裁切带来的大片留白与邻格文字，也不会把字切一半。
版面单位到 CDM、CDM 到渲染像素这两段映射都由成品实测标定：前者用 63 个实体框，
后者用九个域标题条，不用整图墨迹外框（连线会越出版面，用它标定会整体偏移）。

用法：python crop_panels.py <渲染图.png> <selected-layout.json> <截图目录> [cdm 路径]
"""
from pathlib import Path
import json
import re
import sys

from PIL import Image

Image.MAX_IMAGE_PIXELS = None
PAD_X = 6.0        # 标题条左右留白（布局单位），九幅等宽
PAD_TOP = 1.5      # 标题条上沿留白
PAD_BOTTOM = 5.0   # 最低实体框下方留白，留给外连的连线与联系名
SNAP_BOTTOM = 60   # 下沿向外让到空白行的像素上限
NAMES = {
    'KC': '图7-2_课程与选课.png',
    'ZY': '图7-3_教室与借用.png',
    'ORG': '图7-4_组织与人员.png',
    'CJ': '图7-5_成绩.png',
    'KS': '图7-6_考试.png',
    'XJ': '图7-7_学籍.png',
    'BS': '图7-8_毕业设计.png',
    'PJ': '图7-9a_评教.png',
    'HUB': '图7-9b_审批与审计.png',
}
GLOBAL_NAME = '图7-1_全局ER_全属性版.png'


def rects(cdm_path):
    """实体框与域标题条的 CDM 矩形。"""
    text = Path(cdm_path).read_text('utf8')
    entity = {m.group(1): tuple(int(v) for v in m.group(2, 3, 4, 5))
              for m in re.finditer(
                  r'<o:EntitySymbol Id="oSE_GLOBAL_([A-Z_]+)">(?:(?!</o:EntitySymbol>)'
                  r'[\s\S])*?<a:Rect>\(\((\d+),(\d+)\),\((\d+),(\d+)\)\)', text)}
    bar = {m.group(1): tuple(int(v) for v in m.group(2, 3, 4, 5))
           for m in re.finditer(
               r'<o:RectangleSymbol Id="oTITLE_GLOBAL_([A-Z]+)"><a:Text>[^<]*</a:Text>'
               r'<a:Rect>\(\((\d+),(\d+)\),\((\d+),(\d+)\)\)', text)}
    assert len(entity) == 63 and len(bar) == 9, (len(entity), len(bar))
    return entity, bar


def bands(image, low=195, high=253):
    """在渲染图里找标题条的浅色填充带，返回各带上沿与左沿去重后的像素坐标。"""
    width, height = image.size
    run_low, run_high = int(width * 0.22), int(width * 0.34)
    pixels = image.convert('RGB').load()
    rows = []
    for y in range(height):
        run, start = 0, 0
        for x in range(width):
            r, g, b = pixels[x, y]
            if low < min(r, g, b) and max(r, g, b) < high:
                if not run:
                    start = x
                run += 1
            elif run:
                if run_low <= run <= run_high:
                    rows.append((y, start))
                run = 0
        if run_low <= run <= run_high:
            rows.append((y, start))
    rows.sort()
    bands = []
    for y, a in rows:
        if bands and y - bands[-1][-1][0] <= 60:
            bands[-1].append((y, a))
        else:
            bands.append([(y, a)])
    tops, lefts = set(), set()
    for band in bands:
        tops.add(min(y for y, _a in band))
        starts = sorted({a for _y, a in band})
        group = [starts[0]]
        for a in starts[1:]:
            if a - group[-1] < 200:
                group.append(a)
            else:
                lefts.add(min(group))
                group = [a]
        lefts.add(min(group))
    return sorted(tops), sorted(lefts)


def fit(source, target):
    """最小二乘直线，返回 target = 斜率 * source + 截距。"""
    assert len(source) == len(target) and len(source) >= 2, (source, target)
    n = len(source)
    mean_s, mean_t = sum(source) / n, sum(target) / n
    slope = sum((s - mean_s) * (t - mean_t) for s, t in zip(source, target)) / \
        sum((s - mean_s) ** 2 for s in source)
    return slope, mean_t - slope * mean_s


def main():
    source, layout_path, shot_dir = (Path(arg) for arg in sys.argv[1:4])
    cdm = Path(sys.argv[4]) if len(sys.argv) > 4 else \
        layout_path.resolve().parents[2] / '模型' / '教务系统概念模型.cdm'
    image = Image.open(source).convert('RGB')
    width, height = image.size
    layout = json.loads(layout_path.read_text('utf8'))

    entity, bars = rects(cdm)
    codes = sorted(set(entity) & set(layout['rects']))
    assert len(codes) == 63, len(codes)
    to_cdm_x = fit([layout['rects'][c][0] for c in codes],
                   [entity[c][0] for c in codes])
    to_cdm_y = fit([layout['rects'][c][1] for c in codes],
                   [entity[c][1] for c in codes])
    tops, lefts = bands(image)
    bar_x = fit(sorted({r[0] for r in bars.values()}), lefts)
    bar_y = fit(sorted({r[1] for r in bars.values()}, reverse=True), tops)
    print('unit->cdm x %.1f*u%+.1f  y %.1f*u%+.1f | cdm->px x %.6f%+.1f y %.6f%+.1f'
          % (to_cdm_x + to_cdm_y + bar_x + bar_y))
    column = lambda u: int(round(bar_x[0] * (to_cdm_x[0] * u + to_cdm_x[1]) + bar_x[1]))
    row = lambda u: int(round(bar_y[0] * (to_cdm_y[0] * u + to_cdm_y[1]) + bar_y[1]))
    unit_x = lambda cdm: (cdm - to_cdm_x[1]) / to_cdm_x[0]
    unit_y = lambda cdm: (cdm - to_cdm_y[1]) / to_cdm_y[0]

    ink = image.convert('L').point(lambda v: 255 if v < 250 else 0)
    mask = ink.load()
    boxes = list(layout['rects'].values())

    def blank_row(y, x0, x1):
        return not (0 <= y < height) or not any(mask[x, y] for x in range(x0, x1))

    def settle(edge, span, reach):
        """把下沿向外让到空白行上，免得把贴边的联系名切一半。"""
        for step in range(1, reach + 1):
            if blank_row(edge + step, *span):
                return edge + step
        return edge

    shot_dir.mkdir(parents=True, exist_ok=True)
    content = ink.getbbox()
    whole = image.crop((max(0, content[0] - 10), max(0, content[1] - 10),
                        min(width, content[2] + 10), min(height, content[3] + 10)))
    whole.save(shot_dir / GLOBAL_NAME)
    print(GLOBAL_NAME, whole.size)

    for code, name in NAMES.items():
        cell = layout['panels'][code]
        own = [r for r in boxes
               if cell[0] <= (r[0] + r[2]) / 2 <= cell[2]
               and cell[1] <= (r[1] + r[3]) / 2 <= cell[3]]
        assert own, code
        oy1 = max(r[3] for r in own)
        bx0, by0, bx1, _by1 = bars[code]
        left, right, top = unit_x(bx0), unit_x(bx1), unit_y(by0)
        assert min(r[0] for r in own) >= left and max(r[2] for r in own) <= right, code
        x0, x1 = column(left - PAD_X), column(right + PAD_X)
        y0, y1 = row(top - PAD_TOP), row(oy1 + PAD_BOTTOM)
        y1 = settle(y1, (x0, x1 + 1), SNAP_BOTTOM)
        y1 = min(height, y1 + 8)
        crop = image.crop((max(0, x0), max(0, y0), min(width, x1), min(height, y1)))
        crop.save(shot_dir / name)
        print('%-4s own=(%d,*)  bar=(%.1f,%.1f)-(%.1f) box=(%d,%d)-(%d,%d) -> %dx%d'
              % (code, oy1, left, top, right, x0, y0, x1, y1,
                 crop.size[0], crop.size[1]))


if __name__ == '__main__':
    main()
