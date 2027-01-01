"""Explain the selective policy's advantage on the pinned F22 outcomes."""
import json
from pathlib import Path
import sys

import numpy as np

from verify import PANELS, allocation, two, v1


def explain(data):
    first = data['offer']
    masks, chance = allocation(first, data['gap'], 0)
    changed = np.any(data['short_actions'] != data['deep_actions'], axis=1)
    gain = data['short_cost']-data['deep_cost']
    assert np.all(gain[~changed] == 0)
    close = masks['close']
    assert np.array_equal(close, data['close_extended'])
    assert np.array_equal(gain*close, data['short_cost']-data['close_cost'])
    lost = close & (gain < 0)
    paths = []
    for key in ('short', 'close'):
        actions = data[key+'_actions']
        paths.append(two.trajectory(data['states'], np.vstack([actions, -actions]))[0][:512])
    delta = paths[0].astype(float)-paths[1]
    early = np.where(np.arange(10) < first[:, None]+4, delta, 0).sum(1)
    assert np.all(early[lost] >= 0)
    return dict(close_changes=int((changed & close).sum()), uniform_changes=float(chance[changed].sum()),
                close_gain=float(gain[close].sum()), uniform_gain=float((gain*chance).sum()),
                losses=int(lost.sum()), horizon=float(early[lost].sum()), final=float(gain[lost].sum()))


def inspect(directory, pin):
    report = v1.verify_saved_benchmark_inputs(directory, 'margin', expect=pin)
    records = {}
    for item in report['products']:
        if item['run_id'] not in report['roots']:
            continue
        with np.load(directory/item['run_id']/'episodes.npz') as arrays:
            panels = [explain({k.split('_', 1)[1]: arrays[k] for k in arrays.files if k.startswith(str(n)+'_')})
                      for n in PANELS]
        records[item['subject']] = {k: sum(p[k] for p in panels) for k in panels[0]}
    assert len(records) == 24
    totals = {k: sum(row[k] for row in records.values()) for k in panels[0]}
    scaled = 1e6/(24*4*512)
    c, u = totals['close_changes'], totals['uniform_changes']
    per_close, per_uniform = totals['close_gain']/c, totals['uniform_gain']/u
    return dict(totals=totals, per_close=per_close, per_uniform=per_uniform,
                frequency=(c-u)*per_uniform*scaled, value=c*(per_close-per_uniform)*scaled,
                worst=min(records, key=lambda k: records[k]['close_gain']), fits=records)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit('Enable assertions and supply both directories with their respective inventory pins.')
    a, b = (inspect(Path(p), pin) for p, pin in [sys.argv[1:3], sys.argv[3:5]])
    assert a == b
    print(json.dumps(a, indent=2, allow_nan=False))
