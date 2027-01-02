"""Replay density guidance policies separately using explicit periodic indices."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch

import diagnose
from train import compatibility


@torch.inference_mode()
def endpoint(network, frames, actions, policy):
    # Independent gather implementation. Share only the checkpoint's pointwise network.
    truth = frames.reshape(-1, 49, 576)
    commands = actions.reshape(-1, 48, 576, 2)
    field = truth[:, 0]
    y, x = np.divmod(np.arange(576), 24)
    left, right = [24*y + (x + delta) % 24 for delta in (-1, 1)]
    above, below = [24*((y + delta) % 24) + x for delta in (-1, 1)]
    limits = dict(prefix=(1, 8), suffix=(9, 48), full=(1, 48), free=(0, 0))
    start, end = limits[policy] if policy in limits else map(int, policy.split('-'))
    for k in range(48):
        guided = start <= k + 1 <= end
        density = truth[:, k] if guided else field
        u, v = (3 * commands[:, k, :, axis] for axis in range(2))
        context = np.stack([density, u, v, u[:, left], u[:, right], v[:, above], v[:, below]], axis=-1)
        weights = network(torch.from_numpy(context)).softmax(-1).numpy()
        moved = weights[:, :, 0] * field
        for axis, index in enumerate((left, right, above, below), start=1):
            moved += weights[:, :, axis] * field[:, index]
        field = moved
    target = truth[:, -1].astype(np.float64)
    error = np.linalg.norm(field - target, axis=1) / np.linalg.norm(target, axis=1)
    return error.reshape(-1, 2)


def check_windows(ids, gaps, report):
    recorded = report['fork_contrast']
    assert (recorded['before'], recorded['after']) == ('1-8', '9-16')
    np.testing.assert_array_equal(gaps[1], gaps[4])
    contrast = (gaps[0] - gaps[5]) - (gaps[0] - gaps[4])
    means = contrast.mean(axis=1)
    commands = contrast.mean(axis=0)
    others = [contrast[ids != i].mean() for i in ids]
    expected = [means.mean(), *commands, *means, *others]
    actual = [recorded['mean'], *recorded['by_command'],
              *(recorded[key][str(i)] for key in ('by_family', 'without_family') for i in ids)]
    np.testing.assert_allclose(expected, actual, rtol=0, atol=1e-12, equal_nan=False)
    assert [recorded[k] for k in ('positive', 'negative', 'tied')] == [
        sum(means > 0), sum(means < 0), sum(means == 0)]
    assert recorded['stable'] == all(v * means.mean() > 0 for v in [*commands, *others])


def check(root, report):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    records = report['checkpoints']
    assert [r['step'] for r in records] == [2500, 3500]
    assert report['commands'] == ['continue', 'turn'] and report['fork_after'] == 8
    cfg, data, parent, child = diagnose.sources(root, records[-1]['run'])
    assert (data['id'], data['content_sha256']) == (report['data_run'], report['data_digest'])
    folder = Path(data['directory'])
    key = compatibility(folder / 'train.npz', cfg)
    with np.load(folder / 'validation.npz', allow_pickle=False) as source:
        ids, frames, actions = (source[name] for name in ('ids', 'frames', 'actions'))
    families = report['families']
    assert len(ids) == len(families) == 12 and set(map(str, ids)) == set(families)
    policies = ['free', 'prefix', 'suffix', 'full']
    if 'fork_contrast' in report:
        policies.extend(['1-8', '9-16', '17-24', '25-32', '33-40', '41-48'])
    assert set(policies) == set(report['late_minus_early'])
    results, errors = [], []
    for row, item, output in diagnose.trajectory(parent, child):
        if item.step not in (2500, 3500):
            continue
        assert records[len(results)] == dict(run=row['id'], commit=row['commit'],
                                             checkpoint=item.identity, step=item.step)
        model = diagnose.restore(output, item, key, cfg['width'])
        recorded = np.array([[families[str(i)]['endpoint'][str(item.step)][p] for i in ids] for p in policies])
        observed = np.array([endpoint(model.net, frames, actions, p) for p in policies])
        np.testing.assert_allclose(observed, recorded, atol=1e-5, rtol=0, equal_nan=False)
        expected = [report['mean_endpoint'][str(item.step)][p] for p in policies]
        np.testing.assert_allclose(recorded.mean((1, 2)), expected, atol=1e-12, rtol=0)
        errors.append(float(abs(observed - recorded).max()))
        results.append(recorded)
    assert len(results) == 2
    gaps = results[1] - results[0]
    expected = [report['late_minus_early'][p] for p in policies]
    np.testing.assert_allclose(gaps.mean((1, 2)), expected, atol=1e-12, rtol=0)
    if 'fork_contrast' in report:
        check_windows(ids, gaps, report)
    free, prefix, suffix, full = gaps[:4].mean((1, 2))
    assert abs(report['interaction'] - (full - suffix - prefix + free)) < 1e-12
    effects = (gaps[0] - gaps[3]).mean(1)
    assert abs(report['feedback_effect'] - effects.mean()) < 1e-12
    for scene, value in zip(ids, effects, strict=True):
        case = families[str(scene)]
        assert abs(case['feedback_effect'] - value) < 1e-12
        assert abs(case['without_family'] - effects[ids != scene].mean()) < 1e-12
    # Exploratory robustness check after noticing three large family contributions.
    from itertools import combinations
    omissions = {}
    for n in (2, 3):
        means = {group: float(effects[~np.isin(ids, group)].mean()) for group in combinations(map(int, ids), n)}
        omissions[n] = dict(count=len(means), minimum=min(means.values()), maximum=max(means.values()),
                            most_influential=min(means, key=means.get), negative=sum(x < 0 for x in means.values()))
    print(json.dumps(dict(maximum_error=errors, endpoints=sum(a.size for a in results), omissions=omissions,
                          order=policies, early=results[0].mean((1, 2)).tolist(),
                          late=results[1].mean((1, 2)).tolist(), command_gaps=gaps.mean(1).tolist(),
                          positive=int(sum(effects > 0)), negative=int(sum(effects < 0)),
                          tied=int(sum(effects == 0))), allow_nan=False))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('routing', type=Path)
    parser.add_argument('--windows', action='store_true', help='require all six equal windows')
    args = parser.parse_args()
    report = json.loads(args.routing.read_text())
    if args.windows and 'fork_contrast' not in report:
        parser.error('Choose the routing report from --feedback-windows.')
    check(args.root, report)
