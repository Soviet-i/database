# -*- coding: utf-8 -*-
"""单独跑一遍走线并自检，不落模型。"""
import json
import sys
import time
from pathlib import Path

import route2

BUILD = Path(__file__).resolve().parent
plan = json.loads((BUILD / 'layout.json').read_text(encoding='utf-8'))
spec = json.loads((BUILD / 'model.json').read_text(encoding='utf-8'))


def links_for(members):
    known = {table['code'] for table in spec['tables']}
    links = []
    for table in spec['tables']:
        if table['code'] not in members:
            continue
        for index, ref in enumerate(table['references']):
            if ref['ref'] in members:
                links.append(((table['code'], index), table['code'], ref['ref']))
    return links


for kind in ('pdm', 'ldm'):
    sizes = plan[f'{kind}_sizes']
    panels = [p['rect'] for p in plan[f'{kind}_panels']]
    shape = plan[f'{kind}_shape']
    links = links_for(set(sizes))
    started = time.time()
    paths = route2.route_all(sizes, panels, shape, links)
    print(kind, 'links', len(links), 'routed', len(paths), f'{time.time() - started:.1f}s',
          route2.audit(sizes, paths, links))
