"""Counterfactual steering costs from trusted F18 exports. No model loading."""
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

PANELS = range(717201, 717205)
SEEDS = range(201, 233)
ARMS = ('clock', 'constant')
EPS = 1e-8


def simulate(states, actions):
    x, v = states.astype(float).T
    path = []
    for a in actions.astype(float).T:
        v = .9*v + .045*a
        x = x + v
        path.append((x, v, x*x + .4*v*v + .002*a*a))
    return np.stack(path, axis=2)


@lru_cache(maxsize=8)
def endings(length):
    commands = np.array(list(product((-1, 0, 1), repeat=length)))
    x, v, cost = simulate(np.zeros((len(commands), 2)), commands)
    return np.vstack((2*x.T, .8*v.T)), cost.sum(1)


def minimum(states, length):
    """Cost of each state's best legal ending. Enumerate at most 6,561 sequences."""
    if not 0 <= length <= 8:
        raise ValueError('At most eight commands remain.')
    if length == 0 or len(states) == 0:
        return np.zeros(len(states))
    # Linear dynamics give free drift plus the response to a command sequence
    # from rest. The cross term completes the sum of the two quadratic costs.
    response, cost = endings(length)
    x, v, drift = simulate(states, np.zeros((len(states), length)))
    cross = np.hstack((x, v)) @ response
    return drift.sum(1) + (cross + cost).min(1)


def evaluate(states, actions, offer):
    if (states.shape != (len(offer), 2) or actions.shape != (len(offer), 10)
            or not np.isfinite(states).all() or not np.isin(actions, (-1, 0, 1)).all()
            or not np.isin(offer, np.arange(11)).all()):
        raise ValueError('Invalid trajectories.')
    x, v, costs = simulate(states, actions)
    stop = np.minimum(offer+2, 10)
    prefix = np.where(np.arange(10) < stop[:, None], costs, 0.).sum(1)
    best = prefix.copy()
    for length in range(1, 9):
        use = stop == 10-length
        boundary = np.column_stack((x[use, 9-length], v[use, 9-length]))
        best[use] += minimum(boundary, length)
    actual = costs.sum(1)
    if (actual < best-1e-12).any():
        raise ValueError('An ending beat the computed minimum.')
    return np.stack((prefix, best, actual))


def panel(data, number, scores):
    def read(key):
        return data[f'{number}_{key}']

    def paired(key):
        both = read(key)
        if (len(both) != 1024 or not np.array_equal(both[:512], -both[512:])
                or (key != 'states' and not np.isin(both, (-1, 0, 1)).all())):
            raise ValueError('Expected 512 starts with their reflections.')
        return both[:512]

    states = paired('states')
    offer = read('cheap_offer')
    intact, cheap, look = [paired(k+'_actions') for k in ('intact', 'cheap', 'lookahead')]
    first = np.where(intact != cheap, np.arange(10), 10).min(1)
    if not np.array_equal(first, offer):
        raise ValueError('Offer and first different command disagree.')
    accepted = read('lookahead_first') < read('intact_first')
    if not np.array_equal(look, np.where(accepted[:, None], cheap, intact)):
        raise ValueError('The observed controller changed branches.')
    if np.any(accepted & (offer == 10)):
        raise ValueError('Cannot accept without an offer.')
    original = evaluate(states, intact, offer)
    extra = evaluate(states, cheap, offer)
    observed = np.where(accepted, extra, original)
    # The choice uses prefix plus minimum only. Never inspect either realized ending here.
    take = original[1] - extra[1] > EPS
    chosen = np.where(take, extra, original)
    zero = simulate(states, paired('zero'))[2].sum(1)
    values = {}
    for key, path in [('intact', original), ('cheap', extra), ('lookahead', observed)]:
        saved = np.array([scores[key, f'p{number}-{i}'] for i in range(512)])
        np.testing.assert_allclose(zero-path[2], saved, atol=1e-5, rtol=0)
        values[key] = saved
    return dict(cheap=extra-observed, intact=original-observed,
                cheap_score=values['lookahead']-values['cheap'],
                intact_score=values['lookahead']-values['intact'],
                vs_two=observed[2]-chosen[2], vs_intact=original[2]-chosen[2],
                ideal_gain=observed[1]-chosen[1], changes=(take != accepted).astype(int))


def signs(values):
    return [int((values > EPS).sum()), int((np.abs(values) <= EPS).sum()), int((values < -EPS).sum())]


def contrast(delta, score):
    prefix, best, actual = delta
    lost = score < 0
    rank = np.argsort(score, kind='stable')
    return dict(prefix=float(prefix.mean()), remaining=float((best-prefix).mean()),
                response=float((actual-best).mean()), best=float(best.mean()), actual=float(actual.mean()),
                saved=float(score.mean()), lost=int(lost.sum()), optimal_on_losses=signs(best[lost]),
                worst=int(rank[0]), worst_saved=float(score[rank[0]]), worst_best=float(best[rank[0]]))


def fit(path, subject):
    result = json.loads((path/'results.json').read_bytes())
    if result['subject'] != subject or result['benchmark'] != 'lookahead':
        raise ValueError('Wrong score source.')
    scores = {(r['metric'], r['case']): r['value'] for r in result['values']}
    if len(scores) != len(result['values']) or len(scores) != 8192:
        raise ValueError('Missing or duplicate scores.')
    with np.load(path/'episodes.npz') as data:
        panels = [panel(data, number, scores) for number in PANELS]
    all_rows = {k: np.concatenate([p[k] for p in panels], axis=-1) for k in panels[0]}
    comparisons = {k: contrast(all_rows[k], all_rows[k+'_score']) for k in ('cheap', 'intact')}
    return dict(**comparisons, ideal_gain=float(all_rows['ideal_gain'].mean()), vs_two=float(all_rows['vs_two'].mean()),
                vs_intact=float(all_rows['vs_intact'].mean()), changes=int(all_rows['changes'].sum()),
                by_panel=[float(p['vs_two'].mean()) for p in panels])


def report(directory, pin):
    from tuldok_project import v1

    def verify():
        return v1.verify_saved_benchmark_inputs(directory, 'lookahead', expect=pin)

    evidence = verify()
    runs = {r['subject']: r for r in evidence['products'] if r['run_id'] in evidence['roots']}
    if len(runs) != 64 or len(evidence['roots']) != 64 or len(evidence['products']) != 128:
        raise ValueError('Expected 64 evaluations and 64 fits.')
    results = {}
    for arm in ARMS:
        rows = []
        for seed in SEEDS:
            subject = f'timing-{arm}-{seed}'
            run = runs[subject]
            if (run['commit'] != 'db771a97ca77776d5f34041995183add02dc28c1'
                    or run['inputs']['{recipe}']['reference'] != 'recipes/'+subject):
                raise ValueError('Wrong study or training input.')
            rows.append(fit(directory/run['run_id'], subject))
        results[arm] = rows
    if verify() != evidence:
        raise ValueError('Input changed during analysis.')
    return dict(results=results, producers=sorted(r['run_id'] for r in evidence['products']), inventory=pin)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Pass a trusted F18 scores directory and its independently recorded SHA-256.')
    print(json.dumps(report(Path(sys.argv[1]), sys.argv[2]), allow_nan=False, indent=2))
