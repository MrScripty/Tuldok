"""Replay the saved Steering margin policy on CPU, including selection and simulation."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns, thread_time_ns
from types import FunctionType

import numpy as np
from safetensors import safe_open
import torch

from compare import METHODS, orders
from tuldok_project import v1
import margin_eval as policy


def roster(directory, pin):
    report = v1.verify_saved_benchmark_inputs(directory, 'margin', expect=pin)
    rows = {r['run_id']: r for r in report['products']}
    assert len(report['roots']) == 24 and len(rows) == 48
    assert not any(r['scratch'] or r['adopted'] for r in rows.values())
    pairs = {}
    for run in report['roots']:
        score = rows[run]
        assert score['commit'] == 'a5594a877672910901b27ef17aa439de9ec2b71b'
        fit = score['inputs']['{recipe}']['run_id']
        assert rows[fit]['commit'] == '56af89e0043ef79f891e8dd713cd07fa36ea0903'
        assert rows[fit]['reference'] == 'recipes/'+score['subject']
        pairs[score['subject']] = (run, fit)
    assert set(pairs) == {f'timing-clock-{i}' for i in range(301, 325)}
    return pairs


def rank_only(gap, rule, draw):
    return policy.allocate(gap, rule, draw)[:0]


# Give the timing control its own allocator without modifying the original policy.
control = FunctionType(policy.drive.__code__, dict(vars(policy), allocate=rank_only))


def panel(net, data, number, reverse):
    prefix = str(number)+'_'
    states = torch.from_numpy(data[prefix+'states'])
    assert states.shape == (1024, 2) and torch.equal(states, policy.panel(number))
    batch = states[:512]
    work, digest, costs, routes = {}, sha256(), {}, {}
    for name in METHODS:
        saved = 'short' if name == 'rank' else name
        drive, rule = (control, 'close') if name == 'rank' else (policy.drive, name)
        routes[name] = drive, rule
        sizes = []
        with net.register_forward_pre_hook(lambda _, args: sizes.append(len(args[0]))):
            actual = drive(net, batch, rule, number)
        work[name] = [len(sizes), sum(sizes)]
        np.testing.assert_array_equal(work[name], data[prefix+saved+'_work'])
        reflected = drive(net, states[512:], rule, number)
        for key in ('actions', 'first', 'gap', 'offer', 'extended', 'cost'):
            expected = data[prefix+(key if key in ('gap', 'offer') else saved+'_'+key)]
            np.testing.assert_array_equal(actual[key].numpy(), expected, strict=True)
            np.testing.assert_array_equal(reflected[key].numpy(), -expected if key == 'actions' else expected, strict=True)
            digest.update(expected.tobytes())
        costs[name] = float(actual['cost'].mean())

    for drive, rule in routes.values():
        drive(net, batch, rule, number)
    times = []
    for order in orders(number, reverse):
        row = {}
        for name in order:
            drive, rule = routes[name]
            wall = perf_counter_ns()
            cpu = thread_time_ns()
            drive(net, batch, rule, number)
            cpu = thread_time_ns()-cpu
            row[name] = [perf_counter_ns()-wall, cpu]
        times.append(row)
    return dict(number=number, costs=costs, work=work, digest=digest.hexdigest(), times=times)


@torch.inference_mode()
def measure(directory, pin, reverse):
    torch.set_num_threads(1)
    pairs = roster(directory, pin)
    records = {}
    for name, (run, fit) in sorted(pairs.items()):
        with safe_open(directory/fit/'model.safetensors', framework='pt', device='cpu') as f:
            cfg = json.loads(f.metadata()['settings'])
            assert cfg['signal'] == 'clock' and name == f"timing-clock-{cfg['seed']}"
            net = policy.timing.model(cfg, None)
            net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
        net.eval()
        with np.load(directory/run/'episodes.npz') as data:
            panels = [panel(net, data, n, reverse) for n in range(719301, 719305)]
        records[name] = dict(run=run, fit=fit, panels=panels)
        print(name, file=sys.stderr, flush=True)
    assert roster(directory, pin) == pairs
    return dict(pin=pin, reverse=reverse, torch=torch.__version__, records=records)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4 or sys.argv[3] not in ('forward', 'reverse'):
        raise SystemExit('Enable assertions and pass directory, inventory SHA-256 and forward or reverse.')
    print(json.dumps(measure(Path(sys.argv[1]), sys.argv[2], sys.argv[3]=='reverse'), allow_nan=False))
