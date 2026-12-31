"""Check trusted local F6 exports against the original F5 decisions and exhaustive search."""
import hashlib
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np
from tuldok_project import v1


def exhaustive(states):
    """Expand all action prefixes in batches, keeping the first action axis."""
    answers = []
    for block in np.array_split(states.astype(float), min(len(states), 32)):
        x, v = (a[:, None] for a in block.T)
        paid = 0.
        horizons = []
        for n in range(1, 11):
            v = .9*v[..., None] + np.array([-.045, 0., .045])
            x = x[..., None] + v
            paid = (paid if n == 1 else paid[..., None]) + x*x + .4*v*v + [.002, 0., .002]
            x, v, paid = (a.reshape(len(block), -1) for a in (x, v, paid))
            if n in (1, 4, 7, 10):
                horizons.append(paid.reshape(len(block), 3, -1).min(axis=2))
        answers.append(np.stack(horizons))
    return np.concatenate(answers, axis=1)


def replay(mid, actions):
    x, v = mid.T
    cost = np.zeros(len(x), dtype=float)
    for a in actions.astype('float32').T:
        v = .9*v + .045*a
        x = x + v
        cost += x*x + .4*v*v + .002*a*a
    return cost


def read(path, benchmark):
    raw = (path/'products.json').read_bytes()
    v1.verify_saved_benchmark_inputs(path, benchmark, expect=hashlib.sha256(raw).hexdigest())
    doc = json.loads(raw)
    found = {}
    for item in doc['products']:
        if item['reference'] != 'benchmarks/'+benchmark:
            continue
        subject, run = item['subject'], item['run_id']
        link = doc['inputs'][run]['{recipe}']
        if subject in found or link['reference'] != 'recipes/'+subject:
            raise ValueError('Duplicate or misassigned evaluation.')
        found[subject] = run, link['run_id']
    return found


def scores(path, subject, keys):
    report = json.loads((path/'results.json').read_bytes())
    values = {(v['case'], v['metric']): v['value'] for v in report['values']}
    if not all(np.isfinite(x) for x in values.values()):
        raise ValueError('Expected finite costs.')
    if report['subject'] != subject or len(values) != len(report['values']) or len(values) != 512*len(keys):
        raise ValueError('Mismatched evaluation panel.')
    return {k: np.array([values[f'start-{i}', k] for i in range(512)]) for k in keys}


def verify(original, current):
    before, after = read(original, 'sources'), read(current, 'horizons')
    expected = {f'grid-{arm}-{i}-{j}-{s}' for arm in ('clock', 'constant')
                for i, j, s in product([101, 106, 111, 116], repeat=3)}
    if set(after) != expected or set(before) != expected or len({fit for _, fit in after.values()}) != 128:
        raise ValueError('Need both complete crossed studies.')
    mid = None
    rows, histories = {}, []
    for name, (run, fit) in sorted(after.items()):
        old, prior_fit = before[name]
        if fit != prior_fit:
            raise ValueError('Training run changed.')
        if (original/fit/'model.safetensors').read_bytes() != (current/fit/'model.safetensors').read_bytes():
            raise ValueError('Model weights changed.')
        path = current/run
        metrics = scores(path, name, ('late', 'reverse', 'frozen', 'regret', 'flipped'))
        prior = scores(original/old, name, ('late', 'total'))
        with np.load(path/'episodes.npz') as data, np.load(original/old/'episodes.npz') as source:
            if mid is None:
                mid = source['mid']
                costs = exhaustive(mid)
                regret = costs - costs.min(axis=2, keepdims=True)
                best = regret <= 1e-10
                disjoint = ~(best & best[::-1]).any(axis=2)
            for state in (source['mid'], data['mid']):
                np.testing.assert_array_equal(state, mid)
            np.testing.assert_allclose(data['costs'], costs, rtol=0, atol=1e-10)
            np.testing.assert_array_equal(metrics['late'], prior['late'])
            np.testing.assert_array_equal(data['late'], source['late'])
            for key in ('late', 'reverse', 'frozen'):
                np.testing.assert_allclose(replay(mid, data[key]), metrics[key], rtol=0, atol=1e-5)
            decisions = data['choices']
            if decisions.shape != (4, 512) or not np.isin(decisions, [-1, 0, 1]).all():
                raise ValueError('Invalid fixed-state decisions.')
            np.testing.assert_array_equal(decisions[-1], data['late'][:, 0])
            np.testing.assert_array_equal(decisions[0], data['reverse'][:, 0])
            chosen = np.choose(decisions+1, regret.transpose(2, 0, 1))
            flipped = np.choose(decisions[::-1]+1, regret.transpose(2, 0, 1))
            for key, sample in [('regret', chosen), ('flipped', flipped)]:
                np.testing.assert_allclose(metrics[key], sample.mean(axis=0), rtol=0, atol=1e-10)
            if name.startswith('grid-constant-'):
                for key in ('reverse', 'frozen'):
                    np.testing.assert_array_equal(data['late'], data[key])
                np.testing.assert_array_equal(decisions, np.broadcast_to(decisions[0], decisions.shape))
            else:
                histories.append((decisions, flipped-chosen))
        rows[name] = dict(evaluation=run, fit=fit, original=old,
                          **{k: float(v.mean()) for k, v in metrics.items()})
    return summarize(rows, histories, disjoint)


def summarize(rows, histories, disjoint):
    actions = np.stack([a for a, _ in histories])
    diff = np.stack([d for _, d in histories])
    changed = actions != actions[:, ::-1]

    def counts(mask):
        delta = diff[:, mask]
        return dict(n=delta.size, changed=int(changed[:, mask].sum()),
                    correct_better=int((delta > 1e-10).sum()), reverse_better=int((delta < -1e-10).sum()),
                    benefit=float(delta.mean()) if delta.size else None)

    clock = [k for k in rows if k.startswith('grid-clock-')]
    control = np.array([rows[k.replace('clock', 'constant')]['late'] for k in clock])
    real, reverse, frozen = (np.array([rows[k][m] for k in clock]) for m in ('late', 'reverse', 'frozen'))
    return dict(all_states=counts(np.ones_like(disjoint)), disjoint=counts(disjoint), shared=counts(~disjoint),
                control=float(control.mean()), correct=float(real.mean()), reverse=float(reverse.mean()),
                frozen=float(frozen.mean()), correct_wins=int((real < control).sum()),
                frozen_wins=int((frozen < control).sum()), reverse_wins=int((reverse < control).sum()),
                changed_winner=int(((real-control)*(frozen-control) < 0).sum()),
                order_wins=int((real < reverse).sum()), policies=rows)


if __name__ == '__main__':
    print(json.dumps(verify(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, allow_nan=False))
