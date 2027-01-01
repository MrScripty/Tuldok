"""Measure known F20 outcomes from a pinned Tuldok export, one CPU thread."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns, thread_time_ns

import numpy as np
from safetensors import safe_open
import torch
from torch import nn

from policy import METHODS, drive
from tuldok_project import v1


def inventory(directory, pin):
    checked = v1.verify_saved_benchmark_inputs(directory, 'depth', expect=pin)
    products = {r['run_id']: r for r in checked['products']}
    if (len(products) != 48 or len(checked['roots']) != 24
            or any(r['scratch'] or r['adopted'] for r in products.values())
            or len({r['commit'] for r in products.values()}) != 1):
        raise ValueError('Expected all committed depth scores with their fits.')
    roster = {}
    for run in checked['roots']:
        row = products[run]
        fit = row['inputs']['{recipe}']['run_id']
        name = row['subject']
        if products[fit]['reference'] != 'recipes/'+name:
            raise ValueError('Wrong model for this evaluation.')
        roster[name] = (run, fit)
    if set(roster) != {f'timing-clock-{s}' for s in range(301, 325)}:
        raise ValueError('Unexpected depth roster.')
    return roster


def orders(offset, reverse):
    for i in range(len(METHODS)):
        start = (offset+i) % len(METHODS)
        order = METHODS[start:] + METHODS[:start]
        yield order[::-1] if reverse else order


def check(actual, data, prefix, n):
    for field, result in actual.items():
        expected = data[prefix + field]
        if field != 'actions' and n == 1024:
            expected = np.tile(expected, 2)
        np.testing.assert_array_equal(result.numpy(), expected[:n])


def panel(net, data, number, reverse):
    states = torch.from_numpy(data[f'{number}_states'])
    assert states.shape == (1024, 2) and torch.equal(states[:512], -states[512:])
    batch = states[:512]
    work, digest = {}, sha256()
    for method in METHODS:
        prefix = f'{number}_' + ('lookahead_' if method.endswith('2') else 'feedback_')
        check(drive(net, states, method), data, prefix, 1024)
        sizes = []
        with net.register_forward_pre_hook(lambda _, args: sizes.append(len(args[0]))):
            output = drive(net, batch, method)
        check(output, data, prefix, 512)
        for value in output.values():
            digest.update(value.numpy().tobytes())
        work[method] = [len(sizes), sum(sizes)]
        if method.startswith('dense'):
            assert len(sizes) == 40 + int(data[prefix+'extra_calls'])
            assert sum(sizes) == len(sizes)*512
    assert work['pack4'][1] == work['select4'][1] <= work['dense4'][1]
    assert work['pack2'][1] <= work['dense2'][1]
    assert work['select4'][0] == work['dense4'][0] == 40 + 6*(work['pack4'][0]-40)
    assert work['dense2'][0] == 40 + 6*(work['pack2'][0]-40)

    times = []
    for order in orders(number, reverse):
        row = {}
        for method in order:
            wall = perf_counter_ns()
            cpu = thread_time_ns()
            drive(net, batch, method)
            cpu = thread_time_ns() - cpu
            row[method] = [perf_counter_ns() - wall, cpu]
        times.append(row)
    gain = data[f'{number}_lookahead_cost'] - data[f'{number}_feedback_cost']
    return dict(work=work, digest=digest.hexdigest(), gain=float(gain.mean()), times=times)


@torch.inference_mode()
def measure(directory, pin, reverse):
    torch.set_num_threads(1)
    roster = inventory(directory, pin)
    records = {}
    for name, (run, fit) in sorted(roster.items()):
        net = nn.Sequential(nn.Linear(3, 24), nn.Tanh(), nn.Linear(24, 3))
        path = directory / fit / 'model.safetensors'
        with safe_open(path, framework='pt', device='cpu') as f:
            cfg = json.loads(f.metadata()['settings'])
            assert cfg['signal'] == 'clock' and name == f"timing-clock-{cfg['seed']}"
            net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
        net.eval()
        with np.load(directory / run / 'episodes.npz') as data:
            panels = [panel(net, data, n, reverse) for n in range(718301, 718305)]
        records[name] = dict(run=run, fit=fit, panels=panels)
        print(name, file=sys.stderr, flush=True)
    assert inventory(directory, pin) == roster
    return dict(pin=pin, reverse=reverse, torch=torch.__version__, records=records)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4 or sys.argv[3] not in ('forward', 'reverse'):
        raise SystemExit('Enable assertions and supply directory, inventory SHA-256 and forward or reverse.')
    print(json.dumps(measure(Path(sys.argv[1]), sys.argv[2], sys.argv[3] == 'reverse'), allow_nan=False))
