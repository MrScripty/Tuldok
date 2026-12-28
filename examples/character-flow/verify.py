"""Replay each EMA trajectory, recompute scores and compare with an optional direct CPU fit."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import numpy as np
from safetensors.numpy import load_file
import torch

from tuldok_project import v1

sys.path.insert(0, str(Path(__file__).resolve().parent / 'code'))
from evaluate import load  # noqa: E402
from data import partition, read as read_source  # noqa: E402


def read(path):
    return json.loads(path.read_bytes())


def require(equal, message):
    if not equal:
        raise ValueError(message)


def fingerprint(arrays):
    h = hashlib.sha256()
    for key in sorted(arrays):
        a = arrays[key]
        h.update(json.dumps([key, a.shape, a.dtype.str]).encode())
        h.update(a.tobytes())
    return h.hexdigest()


def pool(x):
    return x.astype(np.float64).reshape(-1, 14, 2, 14, 2).mean(axis=(2, 4)).reshape(-1, 196)


def squared(a, b):
    return np.maximum((a*a).sum(1)[:, None] + (b*b).sum(1)[None] - 2 * (a @ b.T), 0)


def distance(a, b):
    def rms(x, y):
        return np.sqrt(squared(x, y) / 196).mean()
    spread = rms(a, a)
    return 2 * rms(a, b) - spread - rms(b, b), spread


def panel(path, n):
    with np.load(path) as data:
        labels = data['labels']
        selected = np.concatenate([np.where(labels == i)[0][:n] for i in range(10)])
        np.testing.assert_array_equal(labels[selected], np.repeat(np.arange(10), n))
        return data['images'][selected].reshape(-1, 784), data['ids'][selected]


@torch.inference_mode()
def score(model, observed, real, ids, bank, split, saved):
    n = 64
    labels = torch.arange(10).repeat_interleave(n)
    np.testing.assert_array_equal(observed['labels'], labels.numpy())
    np.testing.assert_array_equal(observed['ids'], ids)
    generator = torch.Generator().manual_seed(419 if split == 'validation' else 821)
    noise = torch.randn(n, 784, generator=generator).repeat(10, 1)
    x = noise
    for step in range(33):
        if step % 8 == 0:
            np.testing.assert_array_equal(observed['path'][step // 8], x[::n].numpy())
        if step < 32:
            x = x + model(x, torch.full((len(x),), step / 32), labels) * (1 / 32)
    np.testing.assert_array_equal(observed['generated'], x.numpy())
    times = torch.rand(len(x), generator=generator)
    np.testing.assert_array_equal(observed['times'], times.numpy())
    eps = torch.randn(x.shape, generator=generator)
    target = torch.from_numpy(real).float() / 255 * 2 - 1
    field = model(torch.lerp(eps, target, times[:, None]), times, labels)
    errors = (field.double() - (target - eps)).square().mean(1).numpy()
    np.testing.assert_allclose(observed['error'], errors, rtol=1e-6, atol=1e-6)

    images, truth, prior = pool(np.clip((x.numpy()+1)/2, 0, 1)), pool(real/255), pool(np.clip((noise.numpy()+1)/2, 0, 1))
    nearest = squared(np.concatenate([images, truth, prior]), bank).argmin(axis=1) // 200
    predicted, reference, random = nearest.reshape(3, -1)
    np.testing.assert_array_equal(predicted, observed['predicted'])
    np.testing.assert_array_equal(reference, observed['reference'])
    table = {(row['case'], row['metric']): row['value'] for row in saved}
    require(len(table) == len(saved) == 70, 'Expected seven metrics per class.')
    rows, differences = [], []
    for k in range(10):
        i = slice(n*k, n*(k+1))
        energy, spread = distance(images[i], truth[i])
        metrics = dict(energy=energy, spread=spread, noise_energy=distance(prior[i], truth[i])[0],
                       mse=errors[i].mean(), agreement=(predicted[i] == k).mean(),
                       reference=(reference[i] == k).mean(), noise_agreement=(random[i] == k).mean())
        actual = {key: table[f'{split}-{k}', key] for key in metrics}
        for key, expected in metrics.items():
            differences.append(abs(expected - actual[key]))
        rows.append(actual)
    require(np.all(np.asarray(differences) <= 1e-6), 'Score mismatch or non-finite observation.')
    means = {key: float(np.mean([row[key] for row in rows])) for key in rows[0]}
    passed = means['energy'] < means['noise_energy'] and means['agreement'] > 0.1
    return dict(means=means, learning_check=passed, max_error=max(differences), by_class=rows,
                observations_sha256=fingerprint(observed))


def training(path, segments=()):
    raw, ema = [fingerprint(load_file(path / (key + '.safetensors'))) for key in ('raw', 'ema')]
    require(raw != ema, 'Raw and averaged parameters match unexpectedly.')
    digest = hashlib.sha256()
    schedule = hashlib.sha256()
    updates = 0
    total = sum(count for _, count in segments)
    repeated = {}
    for directory, count in segments or [(path, None)]:
        with (directory / 'trace.jsonl').open('rb') as stream:
            end = updates + count if count is not None else None
            while end is None or updates < end:
                line = stream.readline(16384)
                if not line and count is None:
                    break
                updates += 1
                require(line.endswith(b'\n'), 'Incomplete training trace.')
                row = json.loads(line)
                step, batch, rate = row['step'], row['batch'], row['lr']
                require(type(step) is int and step == updates, 'Incomplete training trace.')
                require(isinstance(batch, str) and re.fullmatch('[a-f0-9]{64}', batch)
                        and type(rate) in (int, float) and math.isfinite(rate) and rate > 0,
                        'Invalid batch digest or learning rate.')
                schedule.update(f'{batch} {rate}\n'.encode())
                if updates in repeated:
                    require(repeated.pop(updates) == hashlib.sha256(line).digest(),
                            f'Repeated update {updates} changed.')
                digest.update(line)
            if directory == path:
                require(not stream.read(1), 'Extra training updates.')
                continue
            # Compare every complete discarded row with the eventual retained
            # update, even when another interruption intervenes. A killed
            # writer may leave an incomplete last line.
            step = updates
            while line := stream.readline(16384):
                if not line.endswith(b'\n'):
                    require(not stream.read(1), 'Oversized training row.')
                    break
                step += 1
                require(step <= total, 'Extra training updates.')
                checksum = hashlib.sha256(line).digest()
                require(repeated.setdefault(step, checksum) == checksum, f'Repeated update {step} changed.')
    require(not repeated, 'Missing repeated training updates.')
    return dict(raw=raw, ema=ema, trace=digest.hexdigest(), updates=updates), schedule.hexdigest()


def paired_training(report, paths):
    """Check the retained training inputs before comparing model outputs."""
    fits = {}
    for name, fit in report['fits'].items():
        output = paths[fit['run']]
        segments = [(paths[a['run']], a['steps'] + a['warmup_steps'])
                    for a in fit.get('recovery', {}).get('attempts', [])]
        if not segments:
            window = fit['window']
            segments = [(output, window['steps'] + window['training']['warmup_steps'])]
        identity, schedule = training(output, segments)
        fits[name] = dict(identity=identity, schedule_sha256=schedule, run=fit['run'], **read(output / 'fit.json'))
    for seed in report['seeds']:
        left, right = (fits[f"{report['name']}-{side}-s{seed}"] for side in (report['control'], report['finalist']))
        require(left['schedule_sha256'] == right['schedule_sha256'],
                f'Training batches or learning rates differ for seed {seed}.')
    return fits


def outcomes(path):
    with np.load(path / 'observations.npz') as arrays:
        observed = fingerprint(arrays)
    return dict(observations=observed, values=read(path / 'results.json')['values'],
                samples=(path / 'samples.png').read_bytes(), trajectory=(path / 'trajectory.png').read_bytes())


def check_partitions(source, directory):
    panels = partition(read_source(source, 'train'), read_source(source, 'test'))
    for name, (images, labels, order) in panels.items():
        ids = order.flatten()
        with np.load(directory / (name + '.npz')) as panel:
            np.testing.assert_array_equal(panel['ids'], ids)
            np.testing.assert_array_equal(panel['labels'], labels[ids])
            np.testing.assert_array_equal(panel['images'], images[ids])


def check_replay(first, replay):
    require(first['matrix'] == replay['matrix'], 'The research designs differ.')
    for stage in ['training', 'validation', 'test']:
        previous, current = first[stage], replay[stage]
        require(previous.keys() == current.keys(), 'The subjects changed.')
        require({i['run'] for i in previous.values()}.isdisjoint(i['run'] for i in current.values()),
                'Expected fresh runs in the replay.')
        keys = ['identity'] if stage == 'training' else ['by_class', 'observations_sha256', 'grids']
        for name, row in previous.items():
            for key in keys:
                require(row[key] == current[name][key], f'{stage} {name} changed {key}.')


def verify(root, direct=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    project = root / 'project'
    report = v1.matrix(project, read(root / 'design.json'), finalist='gate', report=True)
    require(report['complete'], 'Complete both comparisons first.')
    with v1.Project(project) as client:
        products = client.call('products')['products']
        paths = {p['run_id']: Path(p['directory']) for p in products}
        for fit in report['fits'].values():
            for attempt in fit.get('recovery', {}).get('attempts', [])[:-1]:
                run = attempt['run']
                paths[run] = Path(client.call('run', run=run)['directory']) / 'output'
    data, = [paths[p['run_id']] for p in products if p['reference'] == 'datasets/characters']
    check_partitions(root / 'code/source', data)
    bank, bank_ids = panel(data / 'bank.npz', 200)
    with np.load(data / 'train.npz') as train, np.load(data / 'validation.npz') as validation:
        ids = train['ids']
        require(len(np.union1d(ids, validation['ids'])) == 60000, 'Training and validation overlap.')
        np.testing.assert_array_equal(bank_ids, ids.reshape(10, -1)[:, :200].flatten())
        np.testing.assert_array_equal(bank, train['images'].reshape(10, -1, 784)[:, :200].reshape(-1, 784))
    result = dict(matrix=report['matrix'], training=paired_training(report, paths),
                  original_runs=report['selection']['same_runs'])
    for split, stage in [('validation', report['validation']), ('test', report)]:
        real, ids = panel(data / (split + '.npz'), 64)
        result[split] = {}
        for name, fit in stage['fits'].items():
            require(report['fits'][name]['run'] == fit['run'], 'Evaluation changed the model.')
            path = paths[stage['runs'][name]]
            model = load(paths[fit['run']] / 'ema.safetensors')
            with np.load(path / 'observations.npz') as observed:
                row = score(model, observed, real, ids, pool(bank/255), split, read(path / 'results.json')['values'])
            grids = {f: hashlib.sha256((path / f).read_bytes()).hexdigest() for f in ('samples.png', 'trajectory.png')}
            row.update(run=stage['runs'][name], sampling=read(path / 'sampling.json'), grids=grids)
            result[split][name] = row
    if direct:
        name = f"{report['name']}-{report['control']}-s17"
        identity, _ = training(direct)
        require(identity == result['training'][name]['identity'], 'Training trace or weights changed.')
        evaluation = paths[report['validation']['runs'][name]]
        require(outcomes(direct) == outcomes(evaluation), 'Sampling or validation scores changed.')
        result['matched_direct'] = name
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--direct', type=Path)
    parser.add_argument('--replay-of', type=Path, help='require fresh runs matching an earlier verification JSON')
    args = parser.parse_args()
    result = verify(args.root, args.direct)
    if args.replay_of:
        check_replay(read(args.replay_of), result)
        result['matched_replay'] = True
    print(json.dumps(result, indent=2, allow_nan=False))
