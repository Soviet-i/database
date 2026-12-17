
from pathlib import Path
import json
import math
import os
import sys

work = Path(sys.argv[1])
from PIL import ImageFont
import route_new as route

model = route.engine.normalize(route.engine.load_model_module(route.MODEL_SPEC), [])
previous = json.loads((route.SOURCE_DIR / 'inputs' / 'previous-layout.json').read_text('utf8'))
previous['rects'] = {code: bounds for code, bounds in previous['rects'].items() if code in model.entities}
columns = (('CJ', 'ZY', 'KS'), ('PJ', 'KC', 'HUB'), ('XJ', 'ORG', 'BS'))
width = int(os.environ.get('ER_WIDTH', 139))
pad = 7
header = 12
row_gap = int(os.environ.get('ER_ROW_GAP', 8))
column_gap = int(os.environ.get('ER_COL_GAP', 15))
font = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 13)
grids = {}
for domain, panel in previous['panels'].items():
    tiers = {}
    min_x = min(b[0] for code, b in previous['rects'].items() if model.entities[code].domain == domain)
    for code, bounds in previous['rects'].items():
        if model.entities[code].domain != domain:
            continue
        cells = tiers.setdefault(bounds[1], {})
        cells[round((bounds[0] - min_x) / 27)] = code
    size = max(i for cells in tiers.values() for i in cells) + 1
    grids[domain] = [tuple(cells.get(i) for i in range(size)) for y, cells in sorted(tiers.items())]

# 两条开课主线在中心，按数据依赖布置新增的四个对象。
grids['KC'] = [
    ('CLASS_SESSION', 'TEACHING_CLASS', 'PLAN', 'ASSESSMENT_TYPE'),
    ('ENROLLMENT', 'TERM', 'PROGRAM_ITEM', 'COURSE'),
    ('ENROLLMENT_WINDOW', 'SCHEDULE_CHANGE', 'PROGRAM', 'STUDY_REQUIREMENT'),
    ('EXEMPTION_APPLY', 'ATTACHMENT', None, None),
]
grids['CJ'] = [
    ('GPA_RULE_BAND', 'GPA_RULE', None, 'GRADING_SCHEME'),
    (None, None, 'GRADE_RECORD', 'GRADING_ITEM'),
    ('PAPER_ANALYSIS', None, 'GRADE_CHANGE', 'GRADE_ITEM_SCORE'),
    ('GRADE_CHECK', 'GRADE_REVIEW', None, None),
]
grids['HUB'] = [
    ('COURSE_APPROVAL_STEP', 'GRADE_APPROVAL_STEP'),
    ('EXAM_APPROVAL_STEP', 'STATUS_APPROVAL_STEP'),
    ('RESOURCE_APPROVAL_STEP', 'THESIS_APPROVAL_STEP'),
    ('AUDIT_LOG', None),
]
grids['ZY'] = [('BUILDING', 'ROOM', 'TIMESLOT'), ('ROOM_TYPE', 'ROOM_BOOKING', None)]
grids['KS'] = [('EXAM_ROOM', 'EXAM_SCHEDULE'), ('EXAM_ASSIGNMENT', 'EXAM_DEFERRAL')]
grids['PJ'] = [('REVIEW_BATCH', 'REVIEW_ITEM'), ('REVIEW_RESULT',)]

def compact_grid(rows):
    n = max(len(row) for row in rows)
    keep = [i for i in range(n) if any(i < len(row) and row[i] for row in rows)]
    return [tuple(row[i] if i < len(row) else None for i in keep) for row in rows]

grids = {domain: compact_grid(rows) for domain, rows in grids.items()}

def sizes(line_step):
    result = {}
    for code, entity in model.entities.items():
        words = [entity.name] + [a.name for a in entity.attrs]
        word_width = max(font.getlength(word) for word in words)
        w = max(20, math.ceil((word_width + 21) / (16 / 3)))
        result[code] = (w, math.ceil(6 + line_step * len(entity.attrs)))
    return result

def layout(line_step, inner_y, thesis_option, expand_sparse):
    local = dict(grids)
    dimensions = sizes(line_step)
    needed = {d: header + pad + inner_y * (len(g)-1) +
              sum(max(dimensions[c][1] for c in row if c) for row in g) for d, g in local.items()}
    band = max(needed.values())
    panels, boxes = {}, {}
    for col, stack in enumerate(columns):
        x = route.MARGIN + col * (width + column_gap)
        for r, domain in enumerate(stack):
            y = 12 + r * (band + row_gap)
            panels[domain] = (x, y, x + width, y + band)
            tiers = local[domain]
            slots = max(len(row) for row in tiers)
            slot_widths = [max(dimensions[row[i]][0] for row in tiers if i < len(row) and row[i]) for i in range(slots)]
            gap = 11 if slots == 4 else (14 if slots == 3 else 21)
            x_origin = x + (width - sum(slot_widths) - gap * (slots-1)) // 2
            slot_left = [x_origin + sum(slot_widths[:i]) + i * gap for i in range(slots)]
            row_heights = [max(dimensions[c][1] for c in row if c) for row in tiers]
            spare = band - needed[domain]
            row_offset = min(2, spare // 2) if domain in {'KC', 'ZY'} else spare // (len(tiers)+1)
            gap_bonus = (spare - 2*row_offset) // max(1,len(tiers)-1)
            if domain in {'ZY','KS','HUB'}:
                gap_bonus = min(expand_sparse, gap_bonus)
                if domain != 'ZY':
                    row_offset = (spare - gap_bonus * (len(tiers)-1)) // 2
            if domain in {'KC','ZY'}:
                row_offset=0
            for i, row in enumerate(tiers):
                y_start = y + header + row_offset + sum(row_heights[:i]) + (inner_y + gap_bonus) * i
                for s, code in enumerate(row):
                    if code is None:
                        continue
                    w, h = dimensions[code]
                    x_start = slot_left[s] + (slot_widths[s] - w) // 2
                    boxes[code] = (x_start, y_start, x_start + w, y_start + h)
    return boxes, panels, (2*route.MARGIN + 3*width + 2*column_gap, 12 + 3*band + 2*row_gap + route.MARGIN)

def search(configs):
    results = []
    for step, gap, thesis, s, seed, turn, cross in configs:
        rects, panels, shape = layout(step, gap, thesis, s)
        try:
            paths, hard = route.routes_for(rects, panels, shape, model, seed, turn, cross)
        except RuntimeError as exc:
            print('reject', (gap,thesis,seed,turn,cross), exc, flush=True)
            continue
        stats = route.compare_geometry(rects, paths)
        if any(stats[k] for k in ('box_hits','shared_segment')):
            print('reject geometry', (gap,thesis,seed,turn,cross), stats, flush=True)
            continue
        score = stats['crossings'] * 27 + stats['bends'] * 2.2 + stats['length'] * .12 + shape[1]*1.7
        config = [step,gap,thesis,s,seed,turn,cross]
        print(config, shape, stats, 'score', round(score), flush=True)
        results.append(dict(config=config, rects=rects, panels=panels, shape=shape, paths=paths, stats=stats, score=score))
        results.sort(key=lambda r:r['score'])
        (work/'candidates.json').write_text(json.dumps(results[:12],ensure_ascii=False),'utf8')
        (work/'chosen.json').write_text(json.dumps(results[0],ensure_ascii=False),'utf8')
    return results


if __name__ == '__main__':
    grids_ = [(3.25, gap, thesis, s, seed, turn, cross)
              for gap in (9, 11) for thesis in (1,) for s in (22,)
              for seed in (18,58) for turn,cross in ((28,35),(25,47))]
    assert search(grids_)

