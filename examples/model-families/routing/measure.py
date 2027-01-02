"""Time the published Steering demand assignment with the trusted project code."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns, thread_time_ns

import numpy as np
from safetensors import safe_open
import torch

from assign import assign, choose, rows
from priority_eval import planner, schedule, seed, selective
from routing_clock import METHODS, PANELS, SEEDS, orders

# Calibration export, frozen decision, outcome export.
PINS = {
    'study': ('04d532c8c5b692e2cc4b03120e7faa118deea32b94eb99d64a8e5f540a7c9941',
              '4fa6e82f5c87c4fdfab5878f88472d69073340ab6aefe054dfeff86490d2ad63',
              'e7297844c8f3906405343ad96e9c7dfbad21e730374c3614ad7a9e7cc0dd63a0'),
    'replay': ('15b3686bbfad509789fa5dfb22d9f80a2e4fcb554399abeaa4d41b91e9f829e8',
               '8c1edcf13ce945e2305dd6f44c5143ed43723d71b7d601c6fd6a8ce174a997bc',
               'ff1f2b3ea0a2077c2b732f8cbc8469d1551eb2b7cabd82b97831d9205d6923d4')
}


def roster(directory, copy):
    calibration, decision, outcome = PINS[copy]
    raw = (directory/f'{copy}-frozen.json').read_bytes()
    assert sha256(raw).hexdigest() == decision
    frozen = assign(directory/f'{copy}-demand', calibration)
    assert json.loads(json.dumps(frozen)) == json.loads(raw)
    runs = {}
    for k, entry, _ in rows(directory/f'{copy}-transfer', 'transfer', outcome):
        earlier = frozen['producers'][k]
        assert all(earlier[key] == entry[key] for key in ('weights', 'fit'))
        runs[k] = (entry['fit'], earlier['evaluation'], entry['evaluation'])
    assert len({run for triple in runs.values() for run in triple}) == 72
    return frozen, runs


def controller(path, k):
    seed(k)
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        assert cfg['seed'] == k and cfg['signal'] == 'clock'
        net = planner.timing.model(cfg, None)
        net.load_state_dict({key: f.get_tensor(key) for key in f.keys()})
    return net.eval()


def starts(data, n):
    states = planner.panel(n)
    states[:, 1] *= 1.5
    np.testing.assert_array_equal(states.numpy(), data[f'{n}-states'], strict=True)
    return states


def timed(function, *args):
    wall, cpu = perf_counter_ns(), thread_time_ns()
    result = function(*args)
    cpu = thread_time_ns()-cpu
    return result, [perf_counter_ns()-wall, cpu]


def calibrate(models, batches):
    counts = {}
    for k, net in models.items():
        count = 0
        for number, states in batches:
            trial = planner.drive(net, states, 'short', number)
            for t in range(8):
                gaps = trial['gap'][trial['offer'] == t].tolist()
                count += len(set(schedule(gaps, 'close_reverse')) - set(schedule(gaps, 'order_reverse')))
        counts[k] = count
    return counts, choose(counts)


def policy(name, k, chosen):
    if name in ('short', 'deep'):
        return planner.drive, name
    if name in ('near', 'reverse'):
        return selective, 'close_'+name
    gate = 'reverse' if k in chosen else 'near'
    return selective, ('order_' if name == 'arrival' else 'close_')+gate


def drive(name, k, chosen, net, states, number):
    function, rule = policy(name, k, chosen)
    return function(net, states, rule, number)


def replay(data, k, net, chosen, n, reverse):
    batch, mirror = starts(data, n).chunk(2)
    digest, sizes, cost = sha256(), {}, {}
    for name in METHODS:
        calls = sizes[name] = []
        _, rule = policy(name, k, chosen)
        with net.register_forward_pre_hook(lambda _, args: calls.append(len(args[0]))):
            actual = drive(name, k, chosen, net, batch, n)
        np.testing.assert_array_equal(calls, data[f'{n}-{rule}_batches'])
        reflected = drive(name, k, chosen, net, mirror, n)
        for key in ('actions', 'offer', 'gap', 'first', 'extended', 'cost'):
            expected = data[f'{n}-{rule}_{key}']
            np.testing.assert_array_equal(actual[key].numpy(), expected, strict=True)
            other = -expected if key == 'actions' else expected
            np.testing.assert_array_equal(reflected[key].numpy(), other, strict=True)
            digest.update(expected.tobytes())
        cost[name] = float(actual['cost'].mean())

    for name in METHODS:
        drive(name, k, chosen, net, batch, n)
    times = [{name: timed(drive, name, k, chosen, net, batch, n)[1] for name in row}
             for row in orders(n, reverse)]
    return dict(seed=k, panel=n, digest=digest.hexdigest(), sizes=sizes, cost=cost, times=times)


@torch.inference_mode()
def measure(directory, copy):
    frozen, runs = roster(directory, copy)
    reverse = copy == 'replay'
    scores = directory/f'{copy}-transfer'
    keys = list(SEEDS)[::-1] if reverse else list(SEEDS)
    models = {k: controller(scores/runs[k][0]/'model.safetensors', k) for k in keys}
    batches = []
    for k in keys:
        with np.load(directory/f'{copy}-demand'/runs[k][1]/'episodes.npz') as data:
            for n in range(720801, 720805):
                states = starts(data, n)
                if k == keys[0]:
                    batches.append((n, states[:512]))
    if reverse:
        batches.reverse()
    expected = frozen['counts'], frozen['reverse']
    assert calibrate(models, batches) == expected
    calibration = []
    for _ in range(6):
        result, timing = timed(calibrate, models, batches)
        assert result == expected
        calibration.append(timing)
    panels = []
    for k, net in models.items():
        with np.load(scores/runs[k][2]/'episodes.npz') as data:
            for n in reversed(PANELS) if reverse else PANELS:
                panels.append(replay(data, k, net, frozen['reverse'], n, reverse))
        print(k, file=sys.stderr, flush=True)
    assert roster(directory, copy) == (frozen, runs)
    return dict(copy=copy, torch=torch.__version__, pins=PINS[copy], runs=runs, calibration=calibration,
                counts=frozen['counts'], chosen=frozen['reverse'], panels=panels)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for verification.')
    print(json.dumps(measure(Path(sys.argv[1]), sys.argv[2]), allow_nan=False))
