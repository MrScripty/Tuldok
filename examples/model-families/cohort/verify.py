"""Reconstruct all paths and decisions independently of the batch scheduler."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from statistics import mean
import sys

import numpy as np
from safetensors import safe_open
import torch

from tuldok_project import v1
from cohort_stats import decide, layout

spec = spec_from_file_location('two_step', Path(__file__).parents[1]/'lookahead/verify.py')
two = module_from_spec(spec)
spec.loader.exec_module(two)
PANELS = range(720301, 720305)
SEEDS = range(301, 325)
LAYOUTS = ('full', 'blocks', 'deal')


def check_panel(weights, number, data, saved):
    states = two.lottery.coast.panel(number)
    np.testing.assert_array_equal(states, data['states'])
    _, intact = two.lottery.play(states, weights, data['zero'])
    _, offers = two.trajectory(states, data['zero'])
    steps = np.arange(10)
    first = np.where(offers & (steps < intact[:, None]), steps, 10).min(1)
    paths = []
    for key, when in [('intact', intact), ('cheap', np.minimum(intact, first))]:
        two.lottery.play(states, weights, data[key], when)
        paths.append(two.trajectory(states, data[key])[0][:512])
    first, intact = first[:512], intact[:512]
    delta = paths[0].astype(float)-paths[1]
    short, deep = [np.where(steps < first[:, None]+k, delta, 0).sum(1) for k in (2, 4)]
    scores, work, sizes = {}, {}, {}
    for name in LAYOUTS:
        sizes[name], rules = layout(first.tolist(), name)
        for rule, (extend, usage) in rules.items():
            key = rule+'_'+name
            accept = np.where(extend, deep, short) > 0
            total = np.where(accept[:, None], paths[1], paths[0])
            scores[key] = torch.from_numpy(total.copy()).sum(1).numpy().astype(float)
            actions = np.where(accept[:, None], data['cheap'][:512], data['intact'][:512])
            work[key] = usage
            expected = dict(first=np.where(accept, first, intact), actions=actions, gap=short, offer=first,
                            extended=extend, cost=scores[key], work=usage)
            for field, value in expected.items():
                np.testing.assert_array_equal(data[key+'_'+field], value)
            np.testing.assert_array_equal([saved[key, f'p{number}-{i}'] for i in range(512)], scores[key])

    def differs(field):
        return data['group_blocks_'+field] != data['group_deal_'+field]

    switches = differs('extended')
    changes = differs('actions')
    altered = changes.any(1)
    np.testing.assert_array_equal(altered, switches & ((short > 0) != (deep > 0)))
    gain = scores['group_blocks']-scores['group_deal']
    assert not gain[~altered].any()
    counts = dict(switches=int(switches.sum()), starts=int(altered.sum()), commands=int(changes.sum()),
                  help=int((gain > 0).sum()), harm=int((gain < 0).sum()), tied=int((altered & (gain == 0)).sum()))
    example = None
    if altered.any():
        i = int(np.flatnonzero(altered)[0])
        example = dict(panel=number, start=i, tick=int(first[i]), short=float(short[i]), deep=float(deep[i]),
                       state=states[i].tolist(), sizes={k: sizes[k][i] for k in LAYOUTS},
                       actions={k: data['group_'+k+'_actions'][i].tolist() for k in LAYOUTS},
                       costs={k: float(scores['group_'+k][i]) for k in LAYOUTS})
    return dict(gains={k: float((scores['short_full']-v).mean()) for k, v in scores.items()},
                counts=counts, work=work, example=example)


def summarize(records):
    fits = [records[s]['panels'] for s in SEEDS]
    rows = [fit[p] for fit in fits for p in PANELS]
    work = {k: [sum(r['work'][k][i] for r in rows) for i in (0, 1)] for k in rows[0]['work']}
    counts = {k: sum(r['counts'][k] for r in rows) for k in rows[0]['counts']}
    gains = {}
    for key in rows[0]['gains']:
        per_fit = [mean(fit[p]['gains'][key] for p in PANELS) for fit in fits]
        per_panel = [mean(fit[p]['gains'][key] for fit in fits) for p in PANELS]
        gains[key] = dict(mean=mean(per_fit), fits=per_fit, panels=per_panel)
    result = decide(gains['deep_full']['fits'], gains['group_full']['fits'],
                    work['deep_full'][0]-work['group_full'][0],
                    work['deep_full'][0]-work['short_full'][0], counts['starts'])
    first = next((dict(seed=s, **ex) for s in SEEDS for p in PANELS
                  if (ex := records[s]['panels'][p]['example'])), None)
    return dict(decision=result, counts=counts, example=first, gains=gains, work=work,
                by_seed=[{k: sum(fit[p]['counts'][k] for p in PANELS) for k in counts} for fit in fits])


def inspect(directory, pin):
    torch.set_num_threads(1)
    report = v1.verify_saved_benchmark_inputs(directory, 'cohort', expect=pin)
    products = {row['run_id']: row for row in report['products']}
    assert len(products) == 48 and len(report['roots']) == 24
    assert len({products[r]['commit'] for r in report['roots']}) == 1
    assert all(not row['scratch'] and not row['adopted'] for row in products.values())
    records = {}
    for run in report['roots']:
        row = products[run]
        fit = row['inputs']['{recipe}']['run_id']
        assert products[fit]['commit'] == '56af89e0043ef79f891e8dd713cd07fa36ea0903'
        assert products[fit]['reference'] == 'recipes/'+row['subject']
        with safe_open(directory/fit/'model.safetensors', framework='pt', device='cpu') as f:
            cfg = json.loads(f.metadata()['settings'])
            weights = {k: f.get_tensor(k) for k in f.keys()}
        seed = cfg['seed']
        assert cfg['signal'] == 'clock' and cfg['steps'] == 360 and cfg['batch'] == 64
        assert row['subject'] == f'timing-clock-{seed}' and seed not in records
        saved = two.lottery.scores(directory/run)
        assert len(saved) == 512*len(PANELS)*9
        hashes = {k: sha256(v.numpy().tobytes()).hexdigest() for k, v in weights.items()}
        panels = {}
        with np.load(directory/run/'episodes.npz') as arrays:
            for number in PANELS:
                data = {k.split('_', 1)[1]: arrays[k] for k in arrays.files if k.startswith(str(number)+'_')}
                panels[number] = check_panel(weights, number, data, saved)
                hashes.update({f'{number}_{k}': sha256(v.tobytes()).hexdigest() for k, v in data.items()})
        records[seed] = dict(evaluation=run, fit=fit, panels=panels, hashes=hashes, revision=row['commit'])
    assert len({r['fit'] for r in records.values()}) == len(SEEDS)
    assert v1.verify_saved_benchmark_inputs(directory, 'cohort', expect=pin) == report
    return dict(records=records, summary=summarize(records))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify saved results.')
    if sys.argv[1] == '--repeat':
        reports = [json.loads(Path(path).read_bytes()) for path in sys.argv[2:]]
        ids = [r.pop('evaluation') for doc in reports for r in doc['records'].values()]
        assert len(reports) == 2 and len(set(ids)) == 48 and reports[0] == reports[1]
        result = reports[0]['summary']
    else:
        result = inspect(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(result, indent=2, allow_nan=False))
