"""Check the study offline from saved products, including the original and swapped futures."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project import saved_products

sys.path.append(str(Path(__file__).resolve().parents[1] / 'plume-world/code'))
from jepa import JEPA  # noqa: E402


def require(check, message):
    if not check:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def products(directory):
    rows = saved_products.verify(directory)['products']
    paths = {(p['reference'], p['subject']): directory / p['run_id'] for p in rows}
    require(len(paths) == len(rows), 'Expected one active product for each subject.')
    return paths


def error(x, y):
    # Compute the norm ratio independently from the evaluator.
    return np.sqrt(((x - y)**2).sum((-2, -1)) / (y**2).sum((-2, -1)))


@torch.no_grad()
def check_fields(data, folder, model, probe, bias, conditioned, subject, split):
    ids, frames, actions = data['ids'], data['frames'], data['actions']
    initial = frames[:, :, 8]
    truth = frames[:, :, 16].astype('f8')
    with np.load(folder / 'fields.npz') as fields:
        for key, expected in [('ids', ids), ('initial', initial), ('future', truth)]:
            np.testing.assert_array_equal(fields[key], expected)
        prediction = fields['predicted']
    np.testing.assert_array_equal(initial[:, 0], initial[:, 1])
    if not conditioned:
        np.testing.assert_array_equal(prediction[:, 0], prediction[:, 1])
    commands = torch.from_numpy(actions[:, :, 8:16])
    for order in ([0, 1], [1, 0]):
        encoded = model(torch.from_numpy(initial).flatten(0, 1), commands[:, order].flatten(0, 1), conditioned)
        result = encoded.movedim(1, -1).double() @ probe + bias
        np.testing.assert_array_equal(result.numpy().reshape(truth.shape), prediction[:, order])
    scores = dict(endpoint=error(prediction, truth).mean(1), swapped=error(prediction[:, ::-1], truth).mean(1),
                  response=error(np.diff(prediction, axis=1), np.diff(truth, axis=1)).ravel(),
                  persistence=error(initial, truth).mean(1))
    doc = read(folder / 'results.json')
    require(doc['subject'] == subject and doc['benchmark'] == folder_name(split), 'Wrong producer.')
    expected = {(f'{split}-scene-{scene}', k): v[i] for k, v in scores.items() for i, scene in enumerate(ids)}
    for row in doc['values']:
        np.testing.assert_allclose(row['value'], expected.pop((row['case'], row['metric'])), rtol=1e-12, atol=1e-14)
    require(not expected, 'Missing measurements.')
    return {k: float(v.mean()) for k, v in scores.items()}


def folder_name(split):
    return 'forecast-validation' if split == 'validation' else 'forecast-final'


def verify(directory, replay=None, viewer=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(directory)
    if replay:
        repeated = products(replay)
        require(runs.keys() == repeated.keys(), 'Replayed subjects differ.')
        require(not {p.name for p in runs.values()} & {p.name for p in repeated.values()}, 'Expected new runs.')
    dataset = runs['datasets/plumes', '']
    families = read(dataset / 'scenes.json')['splits']
    require([len(families[k]) for k in ('train', 'validation', 'test')] == [96, 12, 12] and
            len(set(sum(families.values(), []))) == 120, 'Scene families are missing or overlap.')
    seeds = [17, 29] if len(runs) == 13 else [17, 29, 43, 59]
    require(len(runs) == 1 + 6 * len(seeds), 'Expected the full paired project.')
    summary = {}
    for seed in seeds:
        draws = set()
        for arm in ('blind', 'action'):
            subject = f'forecast-{arm}-s{seed}'
            recipe = 'recipes/' + subject, ''
            fit = read(runs[recipe] / 'fit.json')
            draws.add(fit['windows_sha256'])
            require(fit['steps'] == (8 if len(seeds) == 2 else 512) and fit['flops_per_step'] == 205848576,
                    'Unexpected compute budget.')
            state = load_file(runs[recipe] / 'model.safetensors')
            if replay:
                require(fit == read(repeated[recipe] / 'fit.json'), 'Fit records differ.')
                other = load_file(repeated[recipe] / 'model.safetensors')
                require(state.keys() == other.keys() and all(torch.equal(v, other[k]) for k, v in state.items()),
                        'Replayed weights differ.')
            probe, bias, conditioned = (state.pop(k) for k in ('readout', 'bias', 'conditioned'))
            require(conditioned.item() == (arm == 'action') and fit['config']['seed'] == seed, 'Wrong fit.')
            model = JEPA(16)
            model.load_state_dict(state)
            summary[subject] = dict(target_std=fit['target_std'])
            for split in ('validation', 'test'):
                key = 'benchmarks/' + folder_name(split), subject
                with np.load(dataset / (split + '.npz')) as data:
                    np.testing.assert_array_equal(data['ids'], families[split])
                    summary[subject][split] = check_fields(data, runs[key], model.eval(), probe, bias,
                                                           conditioned.item(), subject, split)
                if replay:
                    require(read(runs[key] / 'results.json')['values'] == read(repeated[key] / 'results.json')['values'],
                            'Replayed measurements differ.')
        require(len(draws) == 1, 'The paired training windows differ.')
    if viewer:
        export(runs, seeds, viewer)
    return summary


def export(runs, seeds, destination):
    """Embed numeric fields only. Keep the unrounded arrays in the saved products."""
    panels = {}
    for seed in seeds:
        for arm in ('blind', 'action'):
            folder = runs['benchmarks/forecast-final', f'forecast-{arm}-s{seed}']
            with np.load(folder / 'fields.npz') as data:
                fields = data['initial'], data['future'], data['predicted']
                for i, scene in enumerate(data['ids']):
                    panel = panels.setdefault(int(scene), {})
                    for name, cube in zip(('start', 'truth', f'{arm}{seed}'), fields, strict=True):
                        panel[name] = cube[i].astype('f8').reshape(2, -1).round(7).tolist()
    data = json.dumps(dict(seeds=seeds, panels=panels), separators=(',', ':'), allow_nan=False)
    html = Path(__file__).with_name('viewer.html').read_text().replace('/*DATA*/null', data)
    with destination.open('x', encoding='utf-8') as stream:
        stream.write(html)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('--replay', type=Path)
    parser.add_argument('--viewer', type=Path, help='Write a new offline held-out scene viewer.')
    args = parser.parse_args()
    print(json.dumps(verify(args.outputs, args.replay, args.viewer), allow_nan=False, indent=2))
