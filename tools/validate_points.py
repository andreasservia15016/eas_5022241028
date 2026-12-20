#!/usr/bin/env python3
"""Validasi titik patroli terhadap peta: apakah di area free dan punya ruang bebas di sekitarnya.
Pakai: python3 tools/validate_points.py maps/map.yaml config/patrol_points.yaml [radius_m=0.30]"""
import os
import sys

import numpy as np
import yaml
from PIL import Image

map_yml, pts_yml = sys.argv[1], sys.argv[2]
radius = float(sys.argv[3]) if len(sys.argv) > 3 else 0.30
with open(map_yml) as f:
    m = yaml.safe_load(f)
with open(pts_yml) as f:
    cfg = yaml.safe_load(f)

img = np.array(Image.open(os.path.join(os.path.dirname(map_yml), m['image'])).convert('L'))
res = float(m['resolution'])
ox, oy = float(m['origin'][0]), float(m['origin'][1])
h, w = img.shape
free = ((255 - img) / 255.0) < float(m.get('free_thresh', 0.196))


def check(p):
    col = int(round((p['x'] - ox) / res))
    row = h - 1 - int(round((p['y'] - oy) / res))
    if not (0 <= col < w and 0 <= row < h):
        return False, 'di luar peta'
    r = int(np.ceil(radius / res))
    r0, r1, c0, c1 = max(row - r, 0), min(row + r + 1, h), max(col - r, 0), min(col + r + 1, w)
    yy, xx = np.ogrid[r0:r1, c0:c1]
    disk = (yy - row) ** 2 + (xx - col) ** 2 <= r * r
    if not free[row, col]:
        return False, 'bukan area free'
    if not free[r0:r1, c0:c1][disk].all():
        return False, 'ada dinding/unknown dalam radius %.2f m' % radius
    return True, 'ok'


bad = 0
pts = [cfg['home']] + cfg['patrol_points']
for p in pts:
    ok, why = check(p)
    bad += (not ok)
    print('%-6s %-14s (%6.2f, %6.2f)  %s' % (p['name'], p.get('room', ''), p['x'], p['y'],
                                             'OK' if ok else 'GAGAL: ' + why))
rooms = {p.get('room') for p in cfg['patrol_points']}
print('jumlah titik patroli :', len(cfg['patrol_points']), '(min 4)')
print('jumlah ruangan unik  :', len(rooms), '(min 3)', sorted(map(str, rooms)))
if any('TODO' in str(r) for r in rooms):
    print('PERINGATAN: masih ada TODO pada nama ruangan')
sys.exit(1 if bad or len(cfg['patrol_points']) < 4 or len(rooms) < 3 else 0)
