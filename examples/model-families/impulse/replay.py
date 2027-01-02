"""Check a complete impulse export by running one path at a time."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import torch

from coasting_eval import decisions
from fork_eval import controller, starts
from tuldok_project import v1


def move(x, v, thrust):
    v = .9*v + .045*thrust
    x = x + v
    return x, v, x*x + .4*(v*v) + .002*(thrust*thrust)


def simulate(net, states, spend, push, plan=None):
    x, v = states.unbind(1)
    first = torch.full_like(x, 10, dtype=torch.long)
    available = torch.ones_like(x, dtype=torch.bool)
    commands, paid = [], []
    for tick in range(10):
        wait, thrust = decisions(net, x, v, 0.)
        late, _ = decisions(net, x, v, -10/19)
        can = available & ~wait & thrust.ne(0)
        saving = move(x, v, thrust)[2] > move(x, v, torch.zeros_like(thrust))[2]
        offered = can & ~late & saving & first.eq(10)
        first[offered] = tick
        veto = (can & late) | (offered & spend)
        available &= ~veto
        command = torch.where(wait | veto, 0, thrust) if plan is None else plan[:, tick].long()
        x, v, cost = move(x, v, command)
        v[offered] += push
        commands.append(command)
        paid.append(cost)
    return first, torch.stack(commands, 1).to(torch.int8), torch.stack(paid, 1)


def verify_panel(net, saved, number, remaining):
    states, _ = starts(number)

    def check(key, tensor):
        np.testing.assert_array_equal(saved[f'{number}-{key}'], tensor.numpy(), strict=True)

    check('states', states)
    clean, plans, totals = [], [], {}
    for spend in (False, True):
        offer, actions, paid = simulate(net, states, spend, 0)
        check('offer', offer)
        clean.append(paid)
        plans.append(actions)
    check('commands', torch.stack(plans))
    check('costs', torch.stack(clean))
    totals['clean'] = torch.stack(clean).double().sum(2)
    for mode in ('fixed', 'live'):
        by_sign = []
        for sign, push in [('minus', -.0225), ('plus', .0225)]:
            commands, costs = [], []
            for spend in (0, 1):
                plan = plans[spend] if mode == 'fixed' else None
                when, a, paid = simulate(net, states, bool(spend), push, plan)
                check('offer', when)
                commands.append(a)
                costs.append(paid.double().sum(1))
            by_sign.append(torch.stack(costs))
            check(f'{mode}_{sign}', by_sign[-1])
            if mode == 'live':
                check(f'actions_{sign}', torch.stack(commands))
        totals[mode] = sum(by_sign)/2
    for name, steps in [('deep', 4), ('complete', 10)]:
        choices = []
        for cost in clean:
            visible = torch.arange(10) < offer[:, None]+steps
            choices.append((cost.double()*visible).sum(1))
        spend = choices[1] < choices[0]
        check(name, spend)
        for mode, pair in totals.items():
            key = f'{mode}_{name}'
            result = pair[spend.long(), torch.arange(len(states))]
            check(key, result)
            for i, value in enumerate(result.tolist()):
                assert remaining.pop((f'{number}-{i}', key)) == value


@torch.inference_mode()
def verify(scores, pin, frozen):
    assert sha256(frozen).hexdigest() == '4fa6e82f5c87c4fdfab5878f88472d69073340ab6aefe054dfeff86490d2ad63'
    producers = json.loads(frozen)['producers']
    info = v1.verify_saved_benchmark_inputs(scores, 'impulse', expect=pin)
    products = {p['run_id']: p for p in info['products']}
    assert len(products) == 48 and len(info['roots']) == 24
    records = {}
    for run in info['roots']:
        row = products[run]
        key = row['subject'].split('-')[-1]
        fit = row['inputs']['{recipe}']['run_id']
        original = producers[key]
        weights = scores/fit/'model.safetensors'
        assert fit == original['fit'] and sha256(weights.read_bytes()).hexdigest() == original['weights']
        assert products[fit]['reference'] == 'recipes/'+row['subject']
        net = controller(weights, row['subject'])
        values = json.loads((scores/run/'results.json').read_bytes())['values']
        remaining = {(v['case'], v['metric']): v['value'] for v in values}
        assert len(remaining) == len(values) == 12288
        episodes = scores/run/'episodes.npz'
        with np.load(episodes, allow_pickle=False) as saved:
            for number in range(722001, 722005):
                verify_panel(net, saved, number, remaining)
        assert not remaining
        records[key] = dict(run=run, fit=fit, trace=sha256(episodes.read_bytes()).hexdigest())
    assert sorted(map(int, records)) == list(range(401, 425))
    assert v1.verify_saved_benchmark_inputs(scores, 'impulse', expect=pin) == info
    return dict(inventory=pin, records=records)


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions for the independent checks.')
    print(json.dumps(verify(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]).read_bytes()), sort_keys=True))
