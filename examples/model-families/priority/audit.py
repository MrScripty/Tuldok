"""Post hoc check on earlier trips. Reallocate existing forecasts without making new model calls."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import sys

import numpy as np
from tuldok_project import v1

from priority_rules import GATES, POLICIES, schedule
from priority_stats import margins, verdict


def panel(data, label, earlier):
    def read(name):
        return data[label+name]

    gaps, offer = read('short_gap'), read('short_offer')
    short, deep = read('short_cost'), read('deep_cost')
    assert gaps.shape == offer.shape == short.shape == deep.shape == (512,)
    assert np.isfinite(short).all() and np.isfinite(deep).all()
    costs = {}
    for key in POLICIES:
        selected = np.zeros(512, dtype=bool)
        for tick in range(8):
            ids = np.flatnonzero(offer == tick)
            selected[ids[schedule(gaps[ids].tolist(), key)]] = True
        values = np.where(selected, deep, short)
        costs[key] = float(values.sum())
        if not earlier or key.startswith('order_'):
            ref = key.replace('order_', 'equal_') if earlier else key
            np.testing.assert_array_equal(read(ref+'_extended'), selected)
            np.testing.assert_array_equal(read(ref+'_cost'), values)
    return costs


def audit(directory, pin, choices, benchmark):
    assert benchmark in ('shift', 'priority')
    trace = v1.verify_saved_benchmark_inputs(directory, benchmark, expect=pin)
    products = {r['run_id']: r for r in trace['products']}
    assert len(trace['roots']) == len(choices) == 24
    earlier = benchmark == 'shift'
    first = 720601 if earlier else 720701
    rows = {'base': {}, 'fast': {}}
    for run in trace['roots']:
        item = products[run]
        name = item['subject']
        fit = item['inputs']['{recipe}']['run_id']
        assert choices[name]['fit'] == fit
        assert sha256((directory/fit/'model.safetensors').read_bytes()).hexdigest() == choices[name]['weights']
        with np.load(directory/run/'episodes.npz') as data:
            for speed, table in rows.items():
                assert name not in table
                table[name] = [panel(data, f'{speed}-{i}-', earlier) for i in range(first, first+4)]
    assert trace == v1.verify_saved_benchmark_inputs(directory, benchmark, expect=pin)
    result = {}
    names = sorted(choices)
    labels = [choices[name]['rule'] for name in names]
    for speed, table in rows.items():
        modes = {}
        for p in ('order', 'close', 'far'):
            gaps = [[(r[p+'_near']-r[p+'_reverse'])/512 for r in table[name]] for name in names]
            modes[p] = verdict(gaps, labels)
            # Positive means that the frozen assignment chose the cheaper gate.
            modes[p]['advantage'] = {name: mean(row) * (1 if label == 'reverse' else -1)
                                     for name, label, row in zip(names, labels, gaps, strict=True)}
        for p in ('order', 'far'):
            delta = [[(r[p+'_'+gate]-r['close_'+gate])/512 for r in table[name]]
                     for name, gate in zip(names, labels, strict=True)]
            modes[p+'_to_close'] = margins(delta)
        result[speed] = modes
    return result


def table(earlier, fresh, choices):
    """Print signed cost savings for the assigned gate over the unselected gate."""
    import csv
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['panel_set', 'speed', 'seed', 'frozen_gate', 'order', 'close', 'far'])
    for cohort, results in [('previous', earlier), ('fresh', fresh)]:
        for speed in ('base', 'fast'):
            for name in sorted(choices):
                values = [results[speed][p]['advantage'][name] for p in ('order', 'close', 'far')]
                writer.writerow([cohort, speed, int(name.rsplit('-', 1)[1]), choices[name]['rule'], *values])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    if sys.argv[1] == '--table':
        previous, fresh, choices = [json.loads(Path(p).read_bytes()) for p in sys.argv[2:]]
        table(previous, fresh, choices['choices'])
        raise SystemExit()
    folder, pin, choices, benchmark = sys.argv[1:]
    result = audit(Path(folder), pin, json.loads(Path(choices).read_bytes())['choices'], benchmark)
    print(json.dumps(result, indent=2, allow_nan=False))
