#!/usr/bin/env python3
"""Ringkasan kualitas peta: persentase free/occupied/unknown dan ukuran dalam meter."""
import os
import sys

import numpy as np
import yaml
from PIL import Image

yml = sys.argv[1] if len(sys.argv) > 1 else 'maps/map.yaml'
with open(yml) as f:
    m = yaml.safe_load(f)
img = np.array(Image.open(os.path.join(os.path.dirname(yml), m['image'])).convert('L'))
res = float(m['resolution'])
occ = (255 - img) / 255.0
free = occ < float(m.get('free_thresh', 0.196))
occupied = occ > float(m.get('occupied_thresh', 0.65))
unknown = ~free & ~occupied
n = img.size
h, w = img.shape
print('berkas      :', m['image'])
print('ukuran      : %d x %d px = %.1f x %.1f m (res %.3f m/px)' % (w, h, w * res, h * res, res))
print('origin      :', m['origin'])
print('free        : %.1f %%' % (100.0 * free.sum() / n))
print('occupied    : %.1f %%' % (100.0 * occupied.sum() / n))
print('unknown     : %.1f %%' % (100.0 * unknown.sum() / n))
ys, xs = np.where(free | occupied)
print('area terpetakan (bounding box): %.1f x %.1f m' % ((xs.max() - xs.min()) * res,
                                                         (ys.max() - ys.min()) * res))
