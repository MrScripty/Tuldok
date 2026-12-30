"""Verify the teacher-start panel, regenerate every readout and check the intervention."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

import numpy as np
import torch

from seed_grid import contrasts
from verify import JEPA, products, read, require
from verify_components import check_subject
from verify_seed_grid import match
from verify_teacher import SEEDS, check_data, same_arrays


def initial_digest(student, teacher):
    """Rebuild the ordered parameter vector from two intact model draws."""
    torch.manual_seed(student)
    model = JEPA(16)
    torch.manual_seed(teacher)
    target = JEPA(16).context
    digest = hashlib.sha256()
    for part in (model.context, target, model.predictor):
        for param in part.parameters():
            digest.update(param.detach().numpy().tobytes())
    return digest.hexdigest()


def training_trace(recipe, steps):
    """Compare scientific measurements across processes, excluding wall clocks."""
    events = (recipe/'training/metrics.jsonl').read_text().splitlines()
    rows = [json.loads(line) for line in events]
    require([r['step'] for r in rows] == list(range(1, steps+1)), 'Incomplete training trace.')
    values = [(r['loss'], r['grad']) for r in rows]
    require(np.isfinite(values).all(), 'Invalid training trace.')
    return values


def summarize(rows, metric, focal):
    grid = {(r['student'], r['teacher']): 100*(r['jepa'][metric]-r['center'][metric]) for r in rows}
    require(len(grid) == len(rows), 'Repeated student and teacher combination.')
    result = contrasts(grid, focal, axes=('student', 'teacher'))
    for arm in ('jepa', 'center'):
        matched = mean(100*r[arm][metric] for r in rows if r['student'] == r['teacher'])
        crossed = mean(100*r[arm][metric] for r in rows if r['student'] != r['teacher'])
        result[arm] = dict(matched=matched, crossed=crossed, difference=crossed-matched)
    return result


@torch.no_grad()
def verify(directory, quick=False, parent=None, replay=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    profile = 'quick' if quick else 'six'
    seeds = SEEDS[profile]
    focal, steps = (307, 8) if quick else (97, 687)
    runs = products(directory)
    require(len(runs) == 1+4*len(seeds)**2, 'Unexpected intervention inventory.')
    data = runs['datasets/plumes', '']
    check_data(data, profile, None)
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

    with np.load(data/'train.npz') as train:
        scenes, branches, frames = train['frames'].shape[:3]
    generator = torch.Generator().manual_seed(focal+1)
    windows = hashlib.sha256()
    for _ in range(steps):
        indices = torch.randint(scenes*branches*(frames-8), (8,), generator=generator)
        windows.update(indices.numpy().astype('<i8').tobytes())
    rows = []
    with np.load(data/'validation.npz') as cal, np.load(data/'test.npz') as test:
        for student in seeds:
            for teacher in seeds:
                row = dict(student=student, teacher=teacher)
                digest = initial_digest(student, teacher)
                for arm in ('jepa', 'center'):
                    name = f'{arm}-s{student}-t{teacher}'
                    recipe = runs['recipes/'+name, '']
                    report = read(recipe/'fit.json')
                    cfg = report['config']
                    trace = training_trace(recipe, steps)
                    require(trace[-1][0] == report['last_loss'], 'Changed final loss.')
                    expected = dict(seed=student, teacher_seed=teacher, stream=focal, objective=arm,
                                    order='original', width=16, batch=8, conditioned=True, paired_steps=steps)
                    require(expected.items() <= cfg.items() and report['steps'] == steps
                            and report['windows_sha256'] == report['prefix_sha256'] == windows.hexdigest()
                            and report['initial_sha256'] == digest, 'Changed training inputs for '+name)
                    if original is not None:
                        key = f'{arm}-i{student}-w{focal}'
                        prior = read(original['recipes/'+key, '']/'fit.json')
                        require(report['flops_per_step'] == prior['flops_per_step']
                                and cfg == dict(prior['config'], teacher_seed=teacher), 'Training settings changed.')
                        if teacher == student:
                            match(runs, name, original, key)
                            require(trace == training_trace(original['recipes/'+key, ''], steps),
                                    'Changed training trace for '+key)
                    if repeat is not None:
                        match(runs, name, repeat, name)
                        require(trace == training_trace(repeat['recipes/'+name, ''], steps),
                                'Different training trace for '+name)
                        require(report == read(repeat['recipes/'+name, '']/'fit.json'), 'Different training reports.')
                    row[arm] = check_subject(recipe, runs['benchmarks/test', name], name, cal, test, score_field=True)
                rows.append(row)
    metrics = ('sharp_field', 'ordinary_field', 'sharp_raw', 'ordinary_raw')
    return dict(cells=rows, results={m: summarize(rows, m, focal) for m in metrics},
                replayed=bool(replay), controls=bool(parent))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--parent', type=Path)
    parser.add_argument('--replay', type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2, allow_nan=False))
