import sys, tempfile, json
from pathlib import Path

work = Path(tempfile.mkdtemp(prefix='try-layout-'))
sys.argv = ['layout_attributes.py', str(work)]
import layout_attributes as L

combos = [(9, 8, 15), (9, 16, 22), (11, 20, 26), (9, 24, 30)]
for gap, rowg, colg in combos:
    L.row_gap, L.column_gap = rowg, colg
    print('=== gap', gap, 'row', rowg, 'col', colg, flush=True)
    res = L.search([(3.25, gap, 1, 22, 18, 28, 35)])
    print('got', len(res), flush=True)
    if res:
        out = Path('..') / 'reproduced'
        out.mkdir(exist_ok=True)
        (out / 'chosen.json').write_text(json.dumps(res[0], ensure_ascii=False), 'utf8')
        print('saved chosen.json', flush=True)
        break
