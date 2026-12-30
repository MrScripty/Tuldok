"""Check the separate initial-weight swaps, score every forecast and test both recovery rules."""
import argparse
import hashlib
import json
from math import isfinite
from pathlib import Path
from statistics import mean

import numpy as np
import torch

from prepare_initial_parts import design
from verify import JEPA, products, read, require
from verify_components import check_subject
from verify_teacher import check_data, check_fit, same_arrays


def contrasts(gaps, focal):
    """Estimate changes in full-minus-center error, holding all training windows fixed."""
    others = sorted({e for e, _ in gaps if e != focal})
    expected = {(focal, focal)} | {(e, p) for k in others for e, p in [(k, focal), (focal, k), (k, k)]}
    require(others and set(gaps) == expected and all(isfinite(g) for g in gaps.values()), 'Incomplete swap panel.')
    base = gaps[focal, focal]
    rows = []
    for k in others:
        encoder = gaps[k, focal] - base
        predictor = gaps[focal, k] - base
        joint = gaps[k, k] - base
        rows.append(dict(seed=k, encoder=encoder, predictor=predictor, both=joint,
                         interaction=joint-encoder-predictor))

    def average(items):
        return {key: mean(row[key] for row in items) for key in ('encoder', 'predictor', 'both', 'interaction')}

    effect = average(rows)
    omitted = {str(k): average([r for r in rows if r['seed'] != k]) for k in others} if len(others) > 1 else {}
    sufficient = {key: all(r[key] > 0 for r in rows) and all(r['both'] > 0 and r[key] > r['both']/2
                  for r in (effect, *omitted.values())) for key in ('encoder', 'predictor')}
    return dict(base=base, changes=rows, mean=effect, omissions=omitted, sufficient=sufficient if omitted else None)


def initial_digest(encoder, predictor):
    # Reconstruct the parameter vector from separate intact networks, without initialize().
    digest = hashlib.sha256()
    for part, seed in [('context', encoder), ('target', encoder), ('predictor', predictor)]:
        torch.manual_seed(seed)
        for parameter in getattr(JEPA(16), part).parameters():
            digest.update(parameter.detach().numpy().tobytes())
    return digest.hexdigest()


def match(runs, name, other, control):
    recipe = 'recipes/'+name, ''
    reference = 'recipes/'+control, ''
    check_fit(runs[recipe], other[reference], False)
    current, old = runs['benchmarks/test', name], other['benchmarks/test', control]
    with np.load(current/'fields.npz') as fields:
        same_arrays(fields, old/'fields.npz')
    require(read(current/'results.json')['values'] == read(old/'results.json')['values'], 'Score rows differ.')


@torch.no_grad()
def verify(directory, quick=False, parent=None, replay=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    focal, pairs = design(quick)
    runs = products(directory)
    require(len(runs) == 1+4*len(pairs), 'Unexpected intervention inventory.')
    data = runs['datasets/plumes', '']
    check_data(data, 'quick' if quick else 'six', None)
    original = products(parent) if parent else None
    repeat = products(replay) if replay else None
    if replay:
        require(read(directory/'products.json')['project_id'] == read(replay/'products.json')['project_id']
                and repeat.keys() == runs.keys() and {p.name for p in runs.values()}.isdisjoint(
                    p.name for p in repeat.values()), 'Expected the same project and fresh replay runs.')
    for reference in (original, repeat):
        if reference is not None:
            for split in ('train', 'validation', 'test'):
                with np.load(data/(split+'.npz')) as arrays:
                    same_arrays(arrays, reference['datasets/plumes', '']/(split+'.npz'))

    steps = 8 if quick else 687
    with np.load(data/'train.npz') as train:
        scenes, branches, frames = train['frames'].shape[:3]
    generator = torch.Generator().manual_seed(focal+1)
    windows = hashlib.sha256()
    for _ in range(steps):
        indices = torch.randint(scenes*branches*(frames-8), (8,), generator=generator)
        windows.update(indices.numpy().astype('<i8').tobytes())
    cells = []
    with np.load(data/'validation.npz') as cal, np.load(data/'test.npz') as test:
        for e, p in pairs:
            row = dict(encoder=e, predictor=p)
            digest = initial_digest(e, p)
            for arm in ('jepa', 'center'):
                name = f'{arm}-e{e}-p{p}'
                recipe = runs['recipes/'+name, '']
                report = read(recipe/'fit.json')
                cfg = report['config']
                expected = dict(encoder_seed=e, predictor_seed=p, seed=focal, stream=focal, objective=arm,
                                order='original', width=16, batch=8, conditioned=True, paired_steps=steps)
                require(expected.items() <= cfg.items() and report['steps'] == steps
                        and report['windows_sha256'] == report['prefix_sha256'] == windows.hexdigest()
                        and report['initial_sha256'] == digest, 'Changed training inputs for '+name)
                if original:
                    key = f'{arm}-i{e}-w{focal}'
                    prior = read(original['recipes/'+key, '']/'fit.json')
                    require(report['flops_per_step'] == prior['flops_per_step']
                            and cfg == dict(prior['config'], seed=focal, encoder_seed=e, predictor_seed=p),
                            'Training settings changed.')
                    if e == p:
                        match(runs, name, original, key)
                if repeat:
                    match(runs, name, repeat, name)
                    require(report == read(repeat['recipes/'+name, '']/'fit.json'), 'Different training reports.')
                row[arm] = check_subject(recipe, runs['benchmarks/test', name], name, cal, test, score_field=True)
            cells.append(row)
    effects = {}
    for metric in ('sharp_field', 'ordinary_field', 'sharp_raw', 'ordinary_raw'):
        gaps = {(r['encoder'], r['predictor']): 100*(r['jepa'][metric]-r['center'][metric]) for r in cells}
        effects[metric] = contrasts(gaps, focal)
    return dict(cells=cells, effects=effects, checked_parent=bool(parent), replayed=bool(replay))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--parent', type=Path, help='Matching exported W63 control runs')
    parser.add_argument('--replay', type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2, allow_nan=False))
