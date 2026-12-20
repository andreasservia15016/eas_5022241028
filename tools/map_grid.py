#!/usr/bin/env python3
"""Gambar peta dengan grid 1 m berlabel koordinat 'map' agar mudah memilih titik patroli.
Pakai: python3 tools/map_grid.py maps/map.yaml figures/map_grid.png"""
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import yaml
from PIL import Image

yml = sys.argv[1] if len(sys.argv) > 1 else 'maps/map.yaml'
out = sys.argv[2] if len(sys.argv) > 2 else 'figures/map_grid.png'
with open(yml) as f:
    m = yaml.safe_load(f)
img = np.array(Image.open(os.path.join(os.path.dirname(yml), m['image'])).convert('L'))
res = float(m['resolution'])
ox, oy = float(m['origin'][0]), float(m['origin'][1])
h, w = img.shape

ys, xs = np.where(img < 250)           # crop ke area terpetakan
pad = 10
c0, c1 = max(xs.min() - pad, 0), min(xs.max() + pad, w)
r0, r1 = max(ys.min() - pad, 0), min(ys.max() + pad, h)

fig, ax = plt.subplots(figsize=(11, 9), dpi=120)
ax.imshow(img, cmap='gray', origin='upper', extent=[ox, ox + w * res, oy, oy + h * res])
ax.set_xlim(ox + c0 * res, ox + c1 * res)
ax.set_ylim(oy + (h - r1) * res, oy + (h - r0) * res)
ax.set_xticks(np.arange(np.floor(ax.get_xlim()[0]), ax.get_xlim()[1] + 1, 1.0))
ax.set_yticks(np.arange(np.floor(ax.get_ylim()[0]), ax.get_ylim()[1] + 1, 1.0))
ax.grid(True, color='tab:blue', alpha=0.35, linewidth=0.6)
ax.plot([0], [0], 'r*', ms=14, label='titik awal (0,0)')
ax.set_xlabel('x [m] (frame map)')
ax.set_ylabel('y [m] (frame map)')
ax.legend(loc='upper right')
fig.tight_layout()
os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
fig.savefig(out)
print('tersimpan:', out)
