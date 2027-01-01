"""Explore depth choices on the earlier Steering cohort panels only."""
from pathlib import Path
import sys

import numpy as np

from tuldok_project import v1

directory = Path(sys.argv[1])
manifest = v1.verify_saved_benchmark_inputs(directory, 'cohort', expect=sys.argv[2])
rows = []
for run in manifest['roots']:
    with np.load(directory/run/'episodes.npz') as a:
        for panel in range(720301, 720305):
            k = str(panel)+'_'
            first = a[k+'deep_full_offer']
            gap = a[k+'deep_full_gap']
            gain = a[k+'short_full_cost']-a[k+'deep_full_cost']
            rows.append([first, gap, gain])
tick, gap, gain = np.array(rows).transpose(1, 0, 2)
weight = (8-tick).clip(0, 2)
assert weight.sum()*6 == 342132
for kind, mask in [('both', tick < 8), ('accept', gap > 0), ('refuse', gap <= 0)]:
    for threshold in (.00025, .0005, .001, .002, .003, .004, .006, .01, 1):
        take = mask & (np.abs(gap) <= threshold)
        print(kind, threshold, round(weight[take].sum()/weight.sum(), 4), round(gain[take].sum()/gain.sum(), 4),
              (gain[take] > 0).sum(), (gain[take] < 0).sum())
for t in range(8):
    print('tick', t, (tick == t).sum(), round(gain[tick == t].sum()/gain.sum(), 4))
