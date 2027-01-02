"""Exploratory split of the effect on unseen starts, in millionths of trip cost."""
import json
from pathlib import Path
import sys

import numpy as np

from assign import rows


def split(scores, digest, frozen):
    counts = {k: [] for k in ('reverse', 'near')}
    for seed, producer, _ in rows(scores, 'transfer', digest):
        if producer['weights'] != frozen['producers'][str(seed)]['weights']:
            raise ValueError('The controller changed.')
        assigned = 'reverse' if seed in frozen['reverse'] else 'near'
        with np.load(scores/producer['evaluation']/'episodes.npz', allow_pickle=False) as f:
            for i in range(720901, 720905):
                old, new = (f[f'{i}-{k}_reverse_extended'] for k in ('order', 'close'))
                effect = f[f'{i}-short_cost'] - f[f'{i}-deep_cost']
                gained, lost = new & ~old, old & ~new
                if gained.sum() != lost.sum():
                    raise ValueError('Changed request budget.')
                counts[assigned].append((gained.sum(), effect[gained].sum(), effect[lost].sum()))
    result = {}
    for group, panels in counts.items():
        n, added, removed = np.sum(panels, axis=0)
        total = len(panels)*512
        result[group] = dict(replacements=int(n), starts=total, net_per_trip=(added-removed)*1e6/total,
                             added=added*1e6/n if n else None, displaced=removed*1e6/n if n else None)
    return result


if __name__ == '__main__':
    folder, digest, choices = sys.argv[1:]
    print(json.dumps(split(Path(folder), digest, json.loads(Path(choices).read_bytes())), allow_nan=False))
