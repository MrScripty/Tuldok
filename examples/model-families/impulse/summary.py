"""Compute paired reported and sign-specific effects with one vote per controller."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from tuldok_project import v1


def counts(x):
    return dict(help=int((x > 0).sum()), hurt=int((x < 0).sum()), tie=int((x == 0).sum()))


def describe(x):
    fits = x.mean(axis=(1, 2))
    omitted = (fits.sum()-fits)/(len(fits)-1)
    return dict(mean=float(x.mean()), by_fit=fits.tolist(), fits=counts(fits),
                panels=x.mean(axis=(0, 2)).tolist(), cases=counts(x),
                omission=[float(omitted.min()), float(omitted.max())],
                lowest=float(x.min()), highest=float(x.max()))


def compare(folder, pin):
    check = json.loads((folder/'check.json').read_bytes())
    info = v1.verify_saved_benchmark_inputs(folder/'scores', 'impulse', expect=pin)
    assert check['inventory'] == pin and set(info['roots']) == {r['run'] for r in check['records'].values()}
    seeds = range(401, 425)
    panels = range(722001, 722005)
    data = {}
    for seed in seeds:
        record = check['records'][str(seed)]
        path = folder/'scores'/record['run']/'episodes.npz'
        assert sha256(path.read_bytes()).hexdigest() == record['trace']
        with np.load(path, allow_pickle=False) as saved:
            for number in panels:
                for key in saved.files:
                    if key.startswith(str(number)+'-'):
                        data.setdefault(key.split('-', 1)[1], []).append(saved[key])
    arrays = {k: np.stack(v).reshape(len(seeds), len(panels), *v[0].shape) for k, v in data.items()}
    deep, complete = arrays['deep'], arrays['complete']
    differ = deep != complete
    clean = arrays['clean_deep']-arrays['clean_complete']
    assert ((clean > 0) == differ).all()
    result = dict(changed=int(differ.sum()), clean=describe(clean))
    for mode in ('fixed', 'live'):
        mean = arrays[mode+'_deep']-arrays[mode+'_complete']
        signed = []
        for sign in ('minus', 'plus'):
            pair = arrays[f'{mode}_{sign}']
            signed.append(np.where(deep, pair[:, :, 1], pair[:, :, 0]) -
                          np.where(complete, pair[:, :, 1], pair[:, :, 0]))
        assert np.array_equal(mean, (signed[0]+signed[1])/2)
        result[mode] = dict(**describe(mean), signs=[counts(g) for g in signed],
                            worst_sign=min(float(g.min()) for g in signed))
    error = np.abs(arrays['fixed_deep']-arrays['fixed_complete']-clean)
    result['cancellation_error'] = float(error.max())
    assert result['cancellation_error'] <= .000003
    changes = np.stack([(arrays['actions_'+sign] != arrays['commands']).sum(axis=(2, 4))
                        for sign in ('minus', 'plus')])
    loss = np.stack(signed) < 0
    result['loss_by_changed_commands'] = {str(k): int((changes[loss] == k).sum()) for k in np.unique(changes[loss])}
    worst = np.unravel_index(mean.argmin(), mean.shape)
    a, b, i = map(int, worst)

    def pair_at(key):
        return arrays[key][a, b, :, i].tolist()

    result['example'] = dict(seed=seeds[a], panel=panels[b], case=i, offer=int(arrays['offer'][worst]),
                             deep_spent=bool(deep[worst]), complete_spent=bool(complete[worst]),
                             clean=float(clean[worst]), live=float(mean[worst]),
                             signs=[float(g[worst]) for g in signed], states=arrays['states'][worst].tolist(),
                             planned=pair_at('commands'), minus=pair_at('actions_minus'), plus=pair_at('actions_plus'),
                             minus_cost=pair_at('live_minus'), plus_cost=pair_at('live_plus'))
    live = result['live']
    result['criteria'] = dict(panels=min(live['panels']) > 0, omission=live['omission'][0] > 0,
                              half=live['mean'] >= result['clean']['mean']/2, tail=live['worst_sign'] >= -.01)
    assert v1.verify_saved_benchmark_inputs(folder/'scores', 'impulse', expect=pin) == info
    return result


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions for the comparison.')
    print(json.dumps(compare(Path(sys.argv[1]), sys.argv[2]), allow_nan=False, indent=2))
