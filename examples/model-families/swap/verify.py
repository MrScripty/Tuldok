"""Reconstruct the crossed policies independently from the original episodes."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import math
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project import v1


spec = spec_from_file_location('coast', Path(__file__).parents[1]/'coasting/verify.py')
coast = module_from_spec(spec)
spec.loader.exec_module(coast)
ARMS = ('constant', 'clock')
METRICS = [a+'_'+b for a in ARMS for b in ('deliver', 'omit')]


def replay(states, planned, skipped, weights, omit, commands):
    x, v = states.T
    triggered = np.zeros(len(x), dtype=bool)
    total = np.zeros(len(x), dtype=float)
    for original, changed, saved in zip(planned.T, skipped.T, commands.T, strict=True):
        active, direction = coast.command(weights, x, v, 0.)
        expected = np.where(triggered, active * direction, original)
        trigger = ~triggered & (original != changed)
        assert (changed[trigger] == 0).all()
        if omit:
            expected[trigger] = 0
        triggered |= trigger
        np.testing.assert_array_equal(saved, expected)
        action = expected.astype(np.float32)
        v = .9*v + .045*action
        x = x+v
        total += x*x + .4*(v*v) + .002*(action*action)
    return total.reshape(2, -1).mean(0)


def summarize(by_seed, exposure):
    def describe(values):
        bounds = None
        if len(values) > 1:
            without = [math.fsum(values[:i]+values[i+1:])/(len(values)-1) for i in range(len(values))]
            bounds = [min(without), max(without)]
        return dict(mean=math.fsum(values)/len(values), positive=sum(x > 0 for x in values),
                    negative=sum(x < 0 for x in values), ties=values.count(0),
                    omit_one_seed=bounds, by_seed=values)

    terms = {k: [] for k in ('gap', 'source', 'response', 'interaction', 'response_at_constant',
                             'response_at_clock', 'source_at_constant', 'source_at_clock')}
    for cc, ck, kc, kk in zip(*(by_seed[k] for k in ('CC', 'CK', 'KC', 'KK')), strict=True):
        source = ((kk-ck)+(kc-cc))/2
        response = ((kk-kc)+(ck-cc))/2
        assert abs(source+response-(kk-cc)) <= 1e-12
        for k, v in zip(terms, (kk-cc, source, response, (kk-kc)-(ck-cc), ck-cc, kk-kc, kc-cc, kk-ck),
                        strict=True):
            terms[k].append(v)
    cells = {}
    for k, values in by_seed.items():
        counts = exposure[k[0]]
        assert all(n or x == 0 for n, x in zip(counts, values, strict=True))
        per = math.fsum(values)*512/sum(counts) if sum(counts) else None
        cells[k] = dict(**describe(values), affected=sum(counts), per_affected=per)
    return dict(cells=cells, exposure=exposure, terms={k: describe(v) for k, v in terms.items()})


def scores(directory):
    rows = json.loads((directory/'results.json').read_bytes())['values']
    values = {(r['metric'], r['case']): r['value'] for r in rows}
    assert len(rows) == len(values) and all(map(math.isfinite, values.values()))
    return values


def series(values, key):
    return [values[key, f'pair-{i}'] for i in range(512)]


def inspect(project, outputs):
    torch.set_num_threads(1)
    report = v1.compare_saved_seed_metrics(project, outputs, 'swap', METRICS,
                                           arms=['signal', *ARMS], limit=1, verify_inputs=True)
    parent = v1.verify_saved_benchmark_inputs(outputs, 'feedback')
    old = {r['subject']: r for r in parent['products'] if r['run_id'] in parent['roots']}
    assert len(old) == len(parent['roots']) == len(report['verified_inputs']['roots']) == 64
    assert [r['seed'] for r in report['runs']] == list(range(201, 233))
    scenarios = json.loads((project.parent/'code/scenarios.json').read_bytes())
    assert set(scenarios['panel']) == set(old)
    states = coast.panel(717195)
    records = {}
    cells = {k: [] for k in ('CC', 'CK', 'KC', 'KK')}
    exposure = dict(C=[], K=[])
    for index, row in enumerate(report['runs']):
        for arm, responder in zip(ARMS, 'CK', strict=True):
            subject = f"timing-{arm}-{row['seed']}"
            run = row['arms'][arm]['run_id']
            assert row['arms'][arm]['subject'] == subject
            fit = report['fit_inputs']['by_evaluation'][run]['run_id']
            assert fit == old[subject]['inputs']['{recipe}']['run_id']
            model = outputs/fit/'model.safetensors'
            weights = load_file(model)
            values = scores(outputs/run)
            assert len(values) == 512*len(METRICS)
            with np.load(outputs/run/'episodes.npz') as data:
                np.testing.assert_array_equal(data['states'], states)
                for source, label in zip(ARMS, 'CK', strict=True):
                    name = f"timing-{source}-{row['seed']}"
                    assert scenarios['commit'] == old[name]['commit']
                    original = outputs/old[name]['run_id']
                    with np.load(original/'episodes.npz') as previous:
                        np.testing.assert_array_equal(previous['states'], states)
                        planned, skipped = previous['zero'], previous['once']
                    fixture = scenarios['panel'][name]
                    np.testing.assert_array_equal(fixture['actions'], planned[:512])
                    first = [next(iter(np.flatnonzero(a != b)), 10)
                             for a, b in zip(planned[:512], skipped[:512], strict=True)]
                    np.testing.assert_array_equal(fixture['first'], first)
                    diagonal = arm == source
                    if diagonal:
                        exposure[label].append(int(sum(t < 10 for t in first)))
                        prior = scores(original)
                    costs = []
                    for action, key in (('deliver', 'zero'), ('omit', 'once')):
                        metric = source+'_'+action
                        saved = series(values, metric)
                        commands = data[metric]
                        assert commands.shape == (1024, 10)
                        expected = replay(states, planned, skipped, weights, action == 'omit', commands)
                        np.testing.assert_allclose(expected, saved, rtol=0, atol=1e-5)
                        if diagonal:
                            np.testing.assert_array_equal(commands, planned if key == 'zero' else skipped)
                            assert saved == series(prior, key)
                        level = report['metrics'][METRICS.index(metric)]['levels'][arm]['by_seed'][index]
                        assert abs(math.fsum(saved)/512 - level) <= 1e-12
                        costs.append(saved)
                    cells[label+responder].append(math.fsum(x-y for x, y in zip(*costs, strict=True))/512)
                arrays = {k: sha256(data[k].tobytes()).hexdigest() for k in data.files}
            records[subject] = dict(fit=fit, evaluation=run, parent=old[subject]['run_id'], arrays=arrays,
                                    model=sha256(model.read_bytes()).hexdigest(),
                                    scores=sha256(json.dumps(sorted(values.items())).encode()).hexdigest())
    levels = {m['metric']: {a: math.fsum(m['levels'][a]['by_seed'])/32 for a in ARMS}
              for m in report['metrics']}
    return dict(records=records, costs=levels, **summarize(cells, exposure))


def repeat(first, second):
    reports = [json.loads(p.read_bytes()) for p in (first, second)]
    ids = [row.pop(k) for r in reports for row in r['records'].values() for k in ('parent', 'fit', 'evaluation')]
    assert len(set(ids)) == len(ids) == 384 and reports[0] == reports[1]
    return {k: v for k, v in reports[0].items() if k != 'records'}


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify the study.')
    fn = repeat if sys.argv[1] == '--repeat' else inspect
    print(json.dumps(fn(*map(Path, sys.argv[-2:])), indent=2, allow_nan=False))
