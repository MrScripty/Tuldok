"""Read an original Steering priority export and cross the two assignments."""
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
import sys

import numpy as np

from tuldok_project import v1
from cross_priority import summarize

GATES = ('near', 'reverse')
SPEEDS = ('base', 'fast')
PAIRS = [('order_'+gate, 'close_'+gate) for gate in GATES]
METRICS = ['short', 'deep']+[key for pair in PAIRS for key in pair]
REVISION = 'ad7432bf368b7d86453c307672cb2b99ef7ad041'
CHOICES = '715eefa88e74303f4065b20a0b3634a2fc303246f8f791bbb226cd1b44527bf6'


def panel(trace, prefix, values):
    def field(key):
        return trace[prefix+key]

    costs = {}
    for key in METRICS:
        data = field(key+'_cost').astype(float)
        assert data.shape == (512,) and np.isfinite(data).all()
        np.testing.assert_array_equal(data, [values[key, prefix+str(i)] for i in range(512)])
        costs[key] = data
    result = {}
    benefit = costs['short']-costs['deep']
    for gate, (before, after) in zip(GATES, PAIRS, strict=True):
        for key in (before, after):
            np.testing.assert_array_equal(field(key+'_batches'), field('order_near_batches'))
            take = field(key+'_extended')
            assert take.dtype == bool and take.shape == (512,)
            np.testing.assert_array_equal(costs[key], np.where(take, costs['deep'], costs['short']))
        old, new = field(before+'_extended'), field(after+'_extended')
        added, lost = benefit[new & ~old], benefit[old & ~new]
        assert len(added) == len(lost)
        gain = fsum(costs[before]-costs[after])
        assert abs(gain-(fsum(added)-fsum(lost))) < 1e-12
        result[gate] = dict(gain=gain, slots=len(added), added=fsum(added), displaced=fsum(lost))
    return result


def inspect(project, scores, pin):
    raw = (project.parent/'code/choices.json').read_bytes()
    assert sha256(raw).hexdigest() == CHOICES
    choices = json.loads(raw)['choices']
    inputs = v1.verify_saved_benchmark_inputs(scores, 'priority', expect=pin)
    products = {r['run_id']: r for r in inputs['products']}
    assert len(products) == 48 and len(inputs['roots']) == 24
    records = {s: {} for s in SPEEDS}
    runs, fits = {}, {}
    for run in inputs['roots']:
        row = products[run]
        subject = row['subject']
        seed = int(subject.split('-')[-1])
        assert seed not in runs and subject == f'timing-clock-{seed}' and row['commit'] == REVISION
        fit = row['inputs']['{recipe}']['run_id']
        choice = choices[subject]
        assert choice['fit'] == fit and products[fit]['reference'] == 'recipes/'+subject
        assert sha256((scores/fit/'model.safetensors').read_bytes()).hexdigest() == choice['weights']
        runs[seed], fits[seed] = run, fit
        saved = json.loads((scores/run/'results.json').read_bytes())
        assert saved['subject'] == subject and saved['benchmark'] == 'priority'
        values = {(r['metric'], r['case']): r['value'] for r in saved['values']}
        assert len(values) == len(saved['values']) == 32768
        with np.load(scores/run/'episodes.npz', allow_pickle=False) as trace:
            for speed in SPEEDS:
                panels = [panel(trace, f'{speed}-{i}-', values) for i in range(720701, 720705)]
                records[speed][seed] = dict(panels=panels, gate=choice['rule'])
    assert len(set(fits.values())) == 24
    summary = {}
    for speed, rows in records.items():
        summary[speed] = summarize(rows)
        paired = v1.compare_saved_seed_metrics(
            project, scores, 'priority', METRICS, arms=['signal', 'clock'],
            case_subset=dict(prefix=speed+'-', count=2048), paired_change='within-arm',
            metric_pairs=PAIRS, expect_inventory=pin, reading_limit=786432)
        seeds = [row['seed'] for row in paired['runs']]
        assert sorted(seeds) == list(range(301, 325)) and paired['cases'] == 2048
        for row in paired['runs']:
            seed = row['seed']
            assert row['arms']['clock']['run_id'] == runs[seed]
            assert paired['fit_inputs']['by_evaluation'][runs[seed]]['run_id'] == fits[seed]
        for gate, pair, change in zip(GATES, PAIRS, paired['paired_changes'], strict=True):
            assert pair == (change['before'], change['after']) and change['better'] == 'lower'
            for seed, gap in zip(seeds, change['by_seed'], strict=True):
                assert abs(fsum(p[gate]['gain'] for p in rows[seed]['panels'])/2048-gap) < 1e-12
    assert inputs == v1.verify_saved_benchmark_inputs(scores, 'priority', expect=pin)
    return dict(evaluations=runs, fits=fits, records=records, summary=summary)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to check the export.')
    folder, directory, digest = sys.argv[1:]
    print(json.dumps(inspect(Path(folder), Path(directory), digest), allow_nan=False, sort_keys=True))
