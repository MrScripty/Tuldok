"""Verify original, crossed and replayed JEPA teachers offline using exported Tuldok products."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch

from seed_grid import contrasts
from verify import products, read, require
from verify_components import check_subject
from verify_teacher import SEEDS, check_data, check_fit, same_arrays


def match(runs, name, source, old):
    check_fit(runs['recipes/'+name, ''], source['recipes/'+old, ''], False)
    out = runs['benchmarks/test', name]
    other = source['benchmarks/test', old]
    with np.load(out/'fields.npz') as fields:
        same_arrays(fields, other/'fields.npz')
    require(read(out/'results.json')['values'] == read(other/'results.json')['values'], 'Scores differ.')


@torch.no_grad()
def verify(directory, original, quick=False, replay=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    cohort = 'quick' if quick else 'six'
    seeds = SEEDS[cohort]
    runs, parent = products(directory), products(original)
    repeat = products(replay) if replay else None
    require(len(runs) == 1 + 4*len(seeds)**2, 'Unexpected grid size.')
    if replay:
        require(read(directory/'products.json')['project_id'] == read(replay/'products.json')['project_id'],
                'The replay must use the same project.')
        require({p.name for p in runs.values()}.isdisjoint(p.name for p in repeat.values()),
                'Expected fresh replay runs.')
    data = runs['datasets/plumes', '']
    check_data(data, cohort, None)
    for reference in [parent] + ([repeat] if replay else []):
        if reference is repeat:
            require(reference.keys() == runs.keys(), 'Replay inventory differs.')
        for split in ('train', 'validation', 'test'):
            with np.load(data/(split+'.npz')) as arrays:
                same_arrays(arrays, reference['datasets/plumes', '']/(split+'.npz'))

    def historical(arm, seed):
        return read(parent[f'recipes/{arm}-s{seed}', '']/'fit.json')

    for field in ('initial_sha256', 'windows_sha256'):
        require(len({historical('jepa', s)[field] for s in seeds}) == len(seeds), 'Repeated teacher seed.')
    cells = []
    with np.load(data/'validation.npz') as cal, np.load(data/'test.npz') as panel:
        for i in seeds:
            for w in seeds:
                row = dict(init=i, stream=w)
                for arm in ('jepa', 'center'):
                    name = f'{arm}-i{i}-w{w}'
                    recipe = runs['recipes/'+name, '']
                    report = read(recipe/'fit.json')
                    start = historical(arm, i)
                    require(report['config'] == dict(start['config'], stream=w, order='original')
                            and report['steps'] == (8 if quick else 687)
                            and report['flops_per_step'] == start['flops_per_step']
                            and report['initial_sha256'] == historical('jepa', i)['initial_sha256']
                            and report['prefix_sha256'] == report['windows_sha256']
                            == historical('jepa', w)['windows_sha256'], 'Changed training inputs for '+name)
                    if i == w:
                        match(runs, name, parent, f'{arm}-s{i}')
                    if replay:
                        match(runs, name, repeat, name)
                        require(report == read(repeat['recipes/'+name, '']/'fit.json'), 'Training report differs.')
                    row[arm] = check_subject(recipe, runs['benchmarks/test', name], name, cal, panel, score_field=True)
                cells.append(row)
    results = {}
    for metric in ('sharp_field', 'ordinary_field', 'sharp_raw', 'ordinary_raw'):
        grid = {(r['init'], r['stream']): 100*(r['jepa'][metric]-r['center'][metric]) for r in cells}
        results[metric] = contrasts(grid, seeds[0] if quick else 97)
    return dict(cells=cells, results=results, replayed=bool(replay))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('original', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--replay', type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2, allow_nan=False))
