"""Check the simulator, reproduced rollouts, case scores and synchronized fields of a completed matrix."""
import argparse
import base64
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
from simulate import COUNTS, check, setup  # noqa: E402


def read(path):
    return json.loads(path.read_bytes())


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def digest(arrays):
    h = hashlib.sha256()
    for key in sorted(arrays):
        a = arrays[key]
        h.update(json.dumps([key, a.dtype.str, a.shape]).encode())
        h.update(a.tobytes())
    return h.hexdigest()


def verify_data(directory):
    """Use outgoing fractions in place of signed face fluxes and check every state."""
    seen = {}
    maximum = 0
    splits = {}
    expected = np.random.default_rng(741).permutation(120)
    offset = 0
    for split, count in COUNTS.items():
        with np.load(directory / (split + '.npz')) as data:
            ids, frames, actions = data['ids'], data['frames'], data['actions']
        np.testing.assert_array_equal(ids, expected[offset:offset+count])
        offset += count
        check(ids, frames, actions, seen)
        splits[split] = ids.tolist()
        initial, controls = map(np.stack, zip(*(setup(int(i)) for i in ids), strict=True))
        np.testing.assert_array_equal(actions, controls.astype('f4'))
        x = np.repeat(initial[:, None], 2, axis=1)
        np.testing.assert_array_equal(frames[:, :, 0], x.astype('f4'))
        for k in range(48):
            u, v = np.moveaxis(controls[:, :, k], -1, 0)
            d = 0.015 + 0.03*x/(1+x)
            new = x * (1 - abs(u) - abs(v) - 4*d)
            for axis, speed in [(-1, u), (-2, v)]:
                for shift in (-1, 1):
                    new += np.roll(x * (d + np.maximum(shift*speed, 0)), shift, axis)
            x = new
            maximum = max(maximum, float(np.max(abs(x - frames[:, :, k+1]))))
    manifest = read(directory / 'scenes.json')
    require(manifest['splits'] == splits and {str(k): v for k, v in seen.items()} == manifest['initial_sha256'],
            'Scene inventory mismatch.')
    require(maximum <= 1e-6, 'Simulator disagrees with independent transport calculation.')
    return dict(families=len(seen), maximum_error=maximum)


def trace_segments(client, fit, output):
    if 'recovery' not in fit:
        window = fit['window']
        return [(output, window['training']['warmup_steps'] + window['steps'])]
    segments = []
    for attempt in fit['recovery']['attempts']:
        directory = output
        if attempt['run'] != fit['run']:
            directory = Path(client.call('run', run=attempt['run'])['directory']) / 'output'
        segments.append((directory, attempt['warmup_steps'] + attempt['steps']))
    return segments


def training_trace(segments):
    """Hash consecutive retained updates, ignoring any discarded suffix of an interrupted attempt."""
    trace = hashlib.sha256()
    updates = 0
    for index, (directory, count) in enumerate(segments):
        end = updates + count if count is not None else None
        with (directory / 'trace.jsonl').open('rb') as stream:
            while end is None or updates < end:
                line = stream.readline(16384)
                if not line and end is None:
                    break
                updates += 1
                require(line.endswith(b'\n'), 'Incomplete training trace.')
                step = json.loads(line)['step']
                require(type(step) is int and step == updates, 'Incomplete training trace.')
                trace.update(line)
            if index == len(segments) - 1:
                require(not stream.read(1), 'Unexpected extra training updates.')
    return updates, trace.hexdigest()


def trace_overlap(parent, child, start, restored):
    """Check the common prefix after restoration, excluding incomplete final writes."""
    def rows(stream, step):
        while line := stream.readline(16384):
            require(len(line) < 16384, 'Oversized trace row.')
            if not line.endswith(b'\n'):
                break
            step += 1
            row = json.loads(line)
            require(isinstance(row, dict) and type(row.get('step')) is int and row['step'] == step,
                    f'Expected update {step}.')
            if step > restored:
                require(isinstance(row.get('batch'), str) and re.fullmatch('[0-9a-f]{64}', row['batch'])
                        and all(type(row.get(k)) in (int, float) and math.isfinite(row[k])
                                for k in ('loss', 'grad', 'lr')), f'Invalid measurements at update {step}.')
                yield line

    checked = 0
    with parent.open('rb') as original, child.open('rb') as repeated:
        for before, after in zip(rows(original, start), rows(repeated, restored)):
            checked += 1
            require(before == after, f'Restored trace differs at update {restored + checked}.')
    require(checked, 'No complete repeated updates to compare.')
    return checked


def verify_overlap(root, run):
    with v1.Project(root / 'project') as client:
        child = client.call('run', run=run)
        selected = child.get('continuation')
        require(selected and (child.get('restoration') or {}).get('status') == 'confirmed',
                'Choose a continuation with a confirmed restoration.')
        parent = client.call('run', run=selected['run'])
    require(child['state'] in ('failed', 'cancelled', 'succeeded') and not child['strays'],
            'Wait for the continuation to finish and its child processes to exit.')
    require(parent['reference'] == child['reference'] and child['reference'].startswith('recipes/plume-'),
            'Choose a plume training continuation.')
    step = selected['step']
    start = (parent.get('continuation') or {}).get('step', 0)
    traces = [Path(row['directory']) / 'output/trace.jsonl' for row in (parent, child)]
    count = trace_overlap(*traces, start, step)
    return dict(parent=parent['id'], continuation=child['id'], state=child['state'], restored_step=step,
                first_repeated=step + 1, last_repeated=step + count, matched_updates=count)


def fit_identity(path, segments=None):
    updates, trace = training_trace(segments or [(path, None)])
    return dict(weights=digest(load_file(path / 'model.safetensors')), updates=updates, trace=trace)


def fields(path, role, count):
    return np.stack([np.load(path / f'{role}-{i}.npy').transpose(2, 0, 1) for i in range(2*count)]).reshape(
        count, 2, 48, 24, 24)


def identity(path):
    with np.load(path / 'curves.npz') as data:
        curves = digest(data)
        n = len(data['ids'])
    return dict(curves=curves, fields=digest({k: fields(path, k, n) for k in ['predicted', 'reference']}),
                values=read(path / 'results.json')['values'])


def inspect(client, run, names, real, predicted, worst):
    listing = client.call('fields', run=run)
    require(listing['kept'] and not listing['more'], 'Missing field evidence.')
    expected = [name + suffix for name in names for suffix in ['-continue', '-turn']]
    require([item['name'] for item in listing['cases']] == expected, 'Field labels changed.')
    require(all(item['comparable'] and not item.get('bytes_mismatch') for item in listing['cases']),
            'Invalid field index.')
    for branch in (0, 1):
        for k in (0, 7, 8, 47):
            response = client.call('field_compare', run=run, entry=0, case=2*worst+branch, axis=2, index=[0, 0, k])
            r, p = real[worst, branch, k], predicted[worst, branch, k]
            for key, value in [('reference', r), ('predicted', p), ('error', p-r)]:
                raw = base64.b64decode(response[key + '_f32'], validate=True)
                np.testing.assert_array_equal(np.frombuffer(raw, '<f4'), value.astype('f4').ravel())


def error(x, y):
    return np.linalg.norm((x-y).flatten()) / np.linalg.norm(y.flatten())


@torch.inference_mode()
def panel(client, run, model, source, path, split):
    with np.load(source / (split + '.npz')) as data:
        frames, actions, ids = data['frames'], data['actions'], data['ids']
    n = len(ids)
    actual = fields(path, 'predicted', n)
    np.testing.assert_array_equal(fields(path, 'reference', n), frames[:, :, 1:])
    x = torch.from_numpy(frames[:, :, 0].reshape(-1, 24, 24))
    with np.load(path / 'curves.npz') as data:
        np.testing.assert_array_equal(ids, data['ids'])
        forced = data['forced']
        stored = {key: data[key] for key in ('rollout', 'one_step', 'mass', 'minimum')}
    for k in range(48):
        command = torch.from_numpy(actions[:, :, k].reshape(-1, 24, 24, 2))
        x = model(x, command)
        np.testing.assert_array_equal(actual[:, :, k].reshape(x.shape), x.numpy())
        true_x = torch.from_numpy(frames[:, :, k].reshape(x.shape))
        np.testing.assert_array_equal(forced[:, :, k].reshape(x.shape), model(true_x, command).numpy())
    np.testing.assert_array_equal(actual[:, 0, :8], actual[:, 1, :8])
    names = [f'{split}-scene-{i}' for i in ids]
    saved = identity(path)
    rows = {(r['case'], r['metric']): r['value'] for r in saved.pop('values')}
    require(len(rows) == 6*n, 'Unexpected scores.')
    differences, results = [], {}
    for i, name in enumerate(names):
        initial = frames[i, 0, 0].astype('f8')
        targets = frames[i, :, 1:].astype('f8')
        predicted = actual[i].astype('f8')
        for b in range(2):
            for t in range(48):
                y, p = targets[b, t], predicted[b, t]
                measures = dict(rollout=error(p, y), one_step=error(forced[i, b, t], y),
                                mass=abs(p.sum() - initial.sum()) / initial.sum(), minimum=p.min())
                differences.extend(abs(value - stored[key][i, b, t]) for key, value in measures.items())
        expected = dict(endpoint=stored['rollout'][i, :, -1].mean(), average=stored['rollout'][i].mean(),
                        teacher=stored['one_step'][i].mean(), mass=stored['mass'][i].max(),
                        response=error(predicted[1, -1]-predicted[0, -1], targets[1, -1]-targets[0, -1]),
                        persistence=np.mean([error(initial, y[-1]) for y in targets]))
        results[name] = {k: rows[name, k] for k in expected}
        differences.extend(abs(rows[name, k] - v) for k, v in expected.items())
    require(np.all(np.asarray(differences) <= 1e-6), 'A reported score or horizon differs.')
    worst = max(results, key=lambda name: results[name]['endpoint'])
    inspect(client, run, names, frames[:, :, 1:], actual, names.index(worst))
    means = {k: np.mean([row[k] for row in results.values()]) for k in results[worst]}
    peak = stored['mass'].max()
    passed = (means['endpoint'] < means['persistence'] and means['response'] < 1
              and peak <= 1e-5 and stored['minimum'].min() >= 0)
    return dict(run=run, means=means, worst=worst, cases=results, maximum_score_error=max(differences),
                peak_drift=peak, minimum=stored['minimum'].min(), pilot_check=bool(passed), identity=saved,
                rollout=stored['rollout'].mean(axis=(0, 1)).tolist(), timing=read(path / 'timing.json'))


def products(client):
    items = client.call('products')['products']
    paths = {item['run_id']: Path(item['directory']) for item in items}
    dataset, = [paths[p['run_id']] for p in items if p['reference'] == 'datasets/plumes']
    return paths, dataset


def verify(root, direct=None):
    project = root / 'project'
    report = v1.matrix(project, read(root / 'design.json'), finalist='scatter', report=True)
    require(report['complete'], 'Finish validation and final evaluation first.')
    result = dict(matrix=report['matrix'], original_runs=report['selection']['same_runs'], training={})
    with v1.Project(project) as client:
        paths, dataset = products(client)
        result['simulator'] = verify_data(dataset)
        for split, stage in [('validation', report['validation']), ('test', report)]:
            result[split] = {}
            for name, fit in stage['fits'].items():
                require(report['fits'][name]['run'] == fit['run'], 'The test uses a different model.')
                output, run = paths[fit['run']], stage['runs'][name]
                if split == 'validation':
                    segments = trace_segments(client, fit, output)
                    result['training'][name] = dict(run=fit['run'], identity=fit_identity(output, segments),
                                                    **read(output / 'fit.json'))
                model = load(output / 'model.safetensors')
                result[split][name] = panel(client, run, model, dataset, paths[run], split)
        if direct:
            name = 'plume-gather-s17'
            require(fit_identity(direct) == result['training'][name]['identity'], 'Direct training differs.')
            require(identity(direct) == identity(paths[report['validation']['runs'][name]]), 'Forecasts differ.')
            result['matched_direct'] = name
    return result


def replay(original, current):
    require(original['matrix'] == current['matrix'], 'Design changed.')
    for stage in ['training', 'validation', 'test']:
        a, b = original[stage], current[stage]
        require(a.keys() == b.keys() and {r['run'] for r in a.values()}.isdisjoint(r['run'] for r in b.values()),
                'Expected the same subjects with fresh run IDs.')
        for key in a:
            for item in ['identity'] if stage == 'training' else ['identity', 'cases']:
                require(a[key][item] == b[key][item], f'{stage} {key} changed {item}.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--direct', type=Path)
    parser.add_argument('--replay-of', type=Path)
    parser.add_argument('--overlap', metavar='RUN', help='Compare repeated updates of a finished continuation.')
    args = parser.parse_args()
    if args.overlap is not None:
        if args.direct or args.replay_of:
            parser.error('Check overlap separately from completed study comparisons.')
        print(json.dumps(verify_overlap(args.root, args.overlap), indent=2))
        sys.exit(0)
    checked = verify(args.root, args.direct)
    if args.replay_of:
        replay(read(args.replay_of), checked)
        checked['matched_replay'] = True
    print(json.dumps(checked, indent=2, allow_nan=False))
