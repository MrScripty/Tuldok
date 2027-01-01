"""Test extra steering vetoes in closed loop, then match their frequency in expectation."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np

RULES = ('intact', 'near', 'cheap', 'both', 'last')


def veto(rule, original, near, cheap, step):
    if rule == 'intact':
        return original
    if rule == 'near':
        return original | near
    if rule == 'cheap':
        return original | cheap
    if rule == 'both':
        return original | (near & cheap)
    if rule == 'last':
        return original | (cheap & (step == 9))
    raise ValueError('Unknown steering rule.')


def rollout(net, states, rule):
    import torch

    from coasting_eval import decisions
    import control

    x, v = states.unbind(1)
    first = torch.full_like(x, 10, dtype=torch.long)
    commands, costs = [], []
    for t in range(10):
        wait, thrust = decisions(net, x, v, 0.)
        action = torch.where(wait, 0, thrust)
        original, _ = decisions(net, x, v, -10/19)
        left, _ = decisions(net, x-.01, v, -10/19)
        right, _ = decisions(net, x+.01, v, -10/19)
        coast = control.transition(x, v, torch.zeros_like(action))[2]
        deliver = control.transition(x, v, action)[2]
        skip = (first == 10) & (action != 0) & veto(rule, original, left | right, coast < deliver, t)
        first[skip] = t
        action = torch.where(skip, 0, action)
        x, v, cost = control.transition(x, v, action)
        commands.append(action)
        costs.append(cost)
    commands = torch.stack(commands, 1)
    total = torch.stack(costs, 1).sum(1)
    half = len(states)//2
    if (not torch.equal(first[:half], first[half:]) or not torch.equal(commands[:half], -commands[half:])
            or not torch.equal(total[:half], total[half:])):
        raise ValueError('Reflected steering decisions disagree.')
    return first[:half].numpy(), commands.to(torch.int8).numpy(), total[:half].numpy().astype(float)


def random_rule(actions, first, gains, target):
    # Each eligible thrust gets another draw until the original veto or a success.
    steps = np.arange(actions.shape[1])
    eligible = (actions != 0) & (steps < first[:, None])
    n = eligible.sum(axis=1)
    maximum = np.count_nonzero(n)
    if not 0 <= target <= maximum:
        raise ValueError('More interventions than eligible paths.')
    if target in (0, maximum):
        p = float(target != 0)
    else:
        low, high = 0., 1.
        for _ in range(55):
            p = (low+high)/2
            if (1-(1-p)**n).sum() < target:
                low = p
            else:
                high = p
    survival = (1-p)**n
    np.testing.assert_allclose((1-survival).sum(), target, atol=1e-9, rtol=0)
    intact = np.pad(gains, ((0, 0), (0, 1)))[np.arange(len(n)), first]
    prior = eligible.cumsum(axis=1)-eligible
    weights = eligible*p*(1-p)**prior
    return survival*intact+(weights*gains).sum(axis=1), p


def score(path, subject, benchmark, out):
    from safetensors import safe_open
    import torch

    from coasting_eval import panel, rollout as ordinary
    from common import seed, write
    from lottery_eval import evaluate
    import timing

    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if benchmark != 'online' or subject != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected subject or benchmark.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    with torch.inference_mode():
        states = panel(717200)
        net.eval()
        _, base = ordinary(net, states, 'zero')
        episodes = {k: rollout(net, states, k) for k in RULES}
        original, arrays = evaluate(net, states)
    rows = {}
    for k, (first, actions, costs) in episodes.items():
        arrays[k+'_first'] = first
        arrays[k+'_actions'] = actions
        rows[k] = np.array(base)-costs
    np.testing.assert_array_equal(rows['intact'], original['learned'])
    earlier = arrays['both_first'] < arrays['intact_first']
    rows['random'], arrays['rate'] = random_rule(arrays['zero'][:512], arrays['intact_first'],
                                                 arrays['gains'], int(earlier.sum()))
    values = [dict(case=f'pair-{i}', metric=k, value=float(v))
              for k, savings in rows.items() for i, v in enumerate(savings)]
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
