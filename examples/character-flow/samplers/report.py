"""Check both sampling panels against their fits, raw draws and independent NumPy scores."""
import argparse
import json
from pathlib import Path
import statistics
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import torch

from tuldok_project import v1

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify import check_partitions, distance, load, panel, pool, read, require, squared  # noqa: E402


@torch.inference_mode()
def check(path, original, model, method, split, real, ids, bank):
    validation = split == 'validation'
    seed = 419 if validation else 2821
    labels = torch.arange(10).repeat_interleave(64)
    x = torch.randn(64, 784, generator=torch.Generator().manual_seed(seed)).repeat(10, 1)
    calls = 32 if method == 'euler32' else 8
    steps = 4 if method == 'midpoint4' else calls
    with np.load(path / 'observations.npz') as data, np.load(original / 'observations.npz') as prior:
        np.testing.assert_array_equal(data['labels'], labels.numpy())
        np.testing.assert_array_equal(data['ids'], ids)
        if validation:
            np.testing.assert_array_equal(ids, prior['ids'])
            if method == 'euler32':
                for key in ('generated', 'path', 'predicted'):
                    np.testing.assert_array_equal(data[key], prior[key])
        else:
            require(not np.intersect1d(ids, prior['ids']).size, 'Test examples were reused.')
        for i in range(steps + 1):
            if i % (steps // 4) == 0:
                np.testing.assert_array_equal(data['path'][4*i//steps], x[::64].numpy())
            if i < steps:
                t = torch.full((640,), i / steps)
                slope = model(x, t, labels)
                if calls == 2 * steps:
                    slope = model(x + (0.5 / steps) * slope, t + 0.5 / steps, labels)
                x = x + slope * (1 / steps)
        np.testing.assert_array_equal(data['generated'], x.numpy())
        generated = pool(np.clip((x.numpy() + 1) / 2, 0, 1))
        nearest = squared(generated, bank).argmin(axis=1) // 200
        np.testing.assert_array_equal(data['predicted'], nearest)

    rows = read(path / 'results.json')['values']
    scores = {(r['case'], r['metric']): r['value'] for r in rows}
    require(len(scores) == len(rows) == 30, 'Expected three metrics per class.')
    observations = []
    for k in range(10):
        s = slice(k*64, (k+1)*64)
        energy, spread = distance(generated[s], real[s])
        observations.append([scores[f'{split}-{k}', metric] for metric in ('energy', 'spread', 'agreement')])
        np.testing.assert_allclose(observations[-1], [energy, spread, (nearest[s] == k).mean()], rtol=0, atol=1e-6)
    timing = read(path / 'sampling.json')
    seconds = timing['seconds']
    require((timing['method'], timing['calls'], timing['seed'], timing['samples']) == (method, calls, seed, 640)
            and len(seconds) == 3 and all(0 < s < 600 for s in seconds)
            and timing['median_seconds'] == statistics.median(seconds), 'Inconsistent sampling measurements.')
    means = np.mean(observations, axis=0)
    return dict(timing, energy=means[0], spread=means[1], agreement=means[2]), np.array(observations)[:, 0]


def contrast(candidate, baseline, differences):
    change = float(candidate['energy'] - baseline['energy'])
    agreement = float(candidate['agreement'] - baseline['agreement'])
    ratio = candidate['median_seconds'] / baseline['median_seconds']
    return dict(energy_change=change, agreement_change=agreement, time_ratio=ratio,
                largest_increase_label=int(differences.argmax()), largest_change=float(differences.max()),
                passes=bool(change <= 0.002 and agreement >= -0.02 and ratio <= 0.5))


def producers(client, stage, name, fit, dataset):
    runs = {}
    for method in ('euler8', 'midpoint4'):
        page = client.compare('sampling-' + stage, name + '-' + method, name + '-euler32', 'energy')
        require(len(page['rows']) == page['total'] == 10 and not page['comparison'].get('reason'),
                'Build the complete sampler benchmark first.')
        for key, side in [(method, page), ('euler32', page['comparison'])]:
            lineage = side['lineage']
            require({fit, dataset} <= {row['run'] for row in lineage}, 'Unexpected fit or data in sampling history.')
            run = lineage[0]['run']
            require(runs.setdefault(key, run) == run, 'Baseline changed while comparing methods.')
    return runs


def comparison(paths, methods, destination):
    """First two draws for every class on the final additive seed-17 fit."""
    canvas = Image.new('RGB', (1088, 688), '#101824')
    draw = ImageDraw.Draw(canvas)

    def text(x, y, line, size=18, color='#f4f6ff'):
        draw.text((x, y), line, fill=color, font=ImageFont.load_default(size=size))

    text(32, 20, 'Sampling the same character model with three solvers', 30)
    text(32, 66, 'KMNIST    /    Additive EMA    /    Fit seed 17    /    Noise seed 2821    /    First two draws per class',
         18, '#adc2d4')
    for k in range(10):
        text(230 + 85*k, 110, str(k))
    for i, (method, title) in enumerate([('euler32', 'Euler 32'), ('euler8', 'Euler 8'), ('midpoint4', 'Midpoint 4')]):
        row = methods[method]
        y = 144 + 177*i
        text(32, y+22, title, 23)
        text(32, y+60, f"{row['calls']} evaluations", 17, '#69dacd')
        text(32, y+90, f"{row['energy']:.5f} energy", 17, '#adc2d4')
        with np.load(paths[row['run']] / 'observations.npz') as obs:
            images = obs['generated'].reshape(10, 64, 28, 28)[:, :2]
        for k, pair in enumerate(images):
            for j, pixels in enumerate(pair):
                data = np.rint(np.clip((pixels + 1) * 127.5, 0, 255)).astype('u1')
                canvas.paste(Image.fromarray(data).resize((80, 80), Image.Resampling.NEAREST), (194+85*k, y+82*j))
    with destination.open('xb') as stream:
        canvas.save(stream, format='PNG')


def report(root, grid=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    project = root / 'project'
    matrix = v1.matrix(project, read(root / 'design.json'), finalist='gate', report=True)
    require(matrix['complete'], 'Finish the original matrix first.')
    with v1.Project(project) as client:
        products = client.call('products')['products']
        paths = {p['run_id']: Path(p['directory']) for p in products}
        dataset, = [p['run_id'] for p in products if p['reference'] == 'datasets/characters']
        data = paths[dataset]
        check_partitions(root / 'code/source', data)
        bank, bank_ids = panel(data / 'bank.npz', 200)
        train, train_ids = panel(data / 'train.npz', 200)
        np.testing.assert_array_equal(bank_ids, train_ids)
        np.testing.assert_array_equal(bank, train)
        bank = pool(bank / 255)
        result = dict(matrix=matrix['matrix'], dataset=dataset, validation={}, test={})
        for stage, split, base in [('validation', 'validation', matrix['validation']), ('final', 'test', matrix)]:
            real, ids = panel(data / (split + '.npz'), 64 if split == 'validation' else 128)
            keep = np.arange(len(ids)).reshape(10, -1)[:, -64:].flatten()
            real = pool(real[keep] / 255)
            for name, fit in matrix['fits'].items():
                runs = producers(client, stage, name, fit['run'], dataset)
                model = load(paths[fit['run']] / 'ema.safetensors')
                original = paths[base['runs'][name]]
                rows = {}
                for method, run in runs.items():
                    summary, energy = check(paths[run], original, model, method, split, real, ids[keep], bank)
                    rows[method] = dict(summary, run=run, by_class=energy.tolist())
                for key in ('euler8', 'midpoint4'):
                    delta = np.subtract(rows[key]['by_class'], rows['euler32']['by_class'])
                    rows[key]['vs_euler32'] = contrast(rows[key], rows['euler32'], delta)
                result[split][name] = dict(fit=fit['run'], methods=rows)
        if grid is not None:
            comparison(paths, result['test']['chars-add-s17']['methods'], grid)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--grid', type=Path)
    args = parser.parse_args()
    print(json.dumps(report(args.root, args.grid), indent=2, allow_nan=False))
