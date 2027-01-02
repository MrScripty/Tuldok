"""Check the archived rollouts or time each method on the same CPU starts."""
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys
from time import perf_counter_ns, thread_time_ns

import numpy as np
import torch

from coasting_eval import decisions
from control import transition
from fork_eval import METHODS, PANELS, controller, simulate, starts
from tuldok_project import v1


def reference(net, states, spend):
    """Simulate one policy at a time with the original unbatched queries."""
    x, v = states.unbind(1)
    available = torch.ones_like(x, dtype=torch.bool)
    first = torch.full_like(x, 10, dtype=torch.long)
    commands, costs = [], []
    for tick in range(10):
        wait, thrust = decisions(net, x, v, 0.)
        late, _ = decisions(net, x, v, -10/19)
        eligible = available & ~wait & thrust.ne(0)
        better = transition(x, v, thrust)[2] > transition(x, v, torch.zeros_like(thrust))[2]
        offered = eligible & ~late & better & first.eq(10)
        first[offered] = tick
        veto = (eligible & late) | (offered & spend)
        available &= ~veto
        command = torch.where(wait | veto, 0, thrust)
        x, v, cost = transition(x, v, command)
        commands.append(command)
        costs.append(cost)
    return first, torch.stack(commands, 1).to(torch.int8), torch.stack(costs, 1)


def compare(net, states, saved, number, values):
    prefix = f'{number}-'
    np.testing.assert_array_equal(states.numpy(), saved[prefix+'states'], strict=True)
    for spend in (False, True):
        offer, commands, costs = reference(net, states, spend)
        for name, tensor in [('commands', commands), ('costs', costs)]:
            np.testing.assert_array_equal(saved[prefix+name][int(spend)], tensor.numpy(), strict=True)
        np.testing.assert_array_equal(saved[prefix+'offer'], offer.numpy(), strict=True)
    for method in METHODS:
        work = []
        with net.register_forward_pre_hook(lambda _, args: work.append(len(args[0]))):
            result = simulate(net, states, method, number)
        np.testing.assert_array_equal(work, saved[prefix+method+'_work'])
        np.testing.assert_array_equal(result['cost'].numpy(), saved[prefix+method])
        for i, cost in enumerate(result['cost'].tolist()):
            assert values.pop((prefix+str(i), method)) == cost


def clock(net, states, number, stride, run):
    orders = list(permutations(METHODS))[::stride]
    for method in orders[0]:
        run(net, states, method, number)
    times = []
    for order in orders:
        row = {}
        for method in order:
            wall, cpu = perf_counter_ns(), thread_time_ns()
            run(net, states, method, number)
            row[method] = [perf_counter_ns()-wall, thread_time_ns()-cpu]
        times.append(row)
    return times


@torch.inference_mode()
def replay(scores, pin, frozen, mode, *, validate=compare, run_method=simulate):
    assert sha256(frozen).hexdigest() == '4fa6e82f5c87c4fdfab5878f88472d69073340ab6aefe054dfeff86490d2ad63'
    producers = json.loads(frozen)['producers']
    def verified():
        return v1.verify_saved_benchmark_inputs(scores, 'fork', expect=pin)

    info = verified()
    products = {p['run_id']: p for p in info['products']}
    by_seed = {int(products[r]['subject'].split('-')[-1]): r for r in info['roots']}
    assert len(products) == 48 and len(info['roots']) == 24 and sorted(by_seed) == list(range(401, 425))
    stride = -1 if mode == 'reverse' else 1
    records = {}
    for k in sorted(by_seed)[::stride]:
        run = by_seed[k]
        row = products[run]
        fit = row['inputs']['{recipe}']['run_id']
        weights = scores/fit/'model.safetensors'
        original = producers[str(k)]
        assert fit == original['fit'] and sha256(weights.read_bytes()).hexdigest() == original['weights']
        assert products[fit]['reference'] == 'recipes/'+row['subject']
        net = controller(weights, row['subject'])
        values = json.loads((scores/run/'results.json').read_bytes())['values']
        assert len(values) == 6144
        remaining = {(v['case'], v['metric']): v['value'] for v in values}
        panels = {}
        with np.load(scores/run/'episodes.npz', allow_pickle=False) as saved:
            for n in PANELS[::stride]:
                states, _ = starts(n)
                if mode == 'check':
                    validate(net, states, saved, n, remaining)
                else:
                    panels[n] = clock(net, states, n, stride, run_method)
        assert mode != 'check' or not remaining
        records[k] = dict(run=run, fit=fit, panels=panels)
    assert verified() == info
    return dict(mode=mode, inventory=pin, records=records)


if __name__ == '__main__':
    if not __debug__ or sys.argv[4] not in ('check', 'forward', 'reverse'):
        raise SystemExit('Use check, forward or reverse with assertions enabled.')
    print(json.dumps(replay(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]).read_bytes(), sys.argv[4])))
