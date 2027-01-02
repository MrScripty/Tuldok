"""Remove the late veto only after declining the extra coast opportunity."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import torch

from coasting_eval import decisions
from fork_eval import controller
from replay import move
from tuldok_project import v1


def decline(net, states, offer, planned, push, allow):
    x, v = states.unbind(1)
    available = torch.full_like(offer, allow, dtype=torch.bool)
    actions, costs = [], []
    for tick in range(10):
        wait, thrust = decisions(net, x, v, 0.)
        late, _ = decisions(net, x, v, -10/19)
        use = available & (tick > offer) & ~wait & (thrust != 0) & late
        available &= ~use
        action = torch.where(wait | use, 0, thrust)
        action = torch.where(tick > offer, action, planned[:, tick])
        x, v, paid = move(x, v, action)
        v[tick == offer] += push
        actions.append(action)
        costs.append(paid.double())
    return torch.stack(actions, 1).to(torch.int8), torch.stack(costs, 1).sum(1)


@torch.inference_mode()
def intervene(folder, pin):
    root = folder/'scores'
    info = v1.verify_saved_benchmark_inputs(root, 'impulse', expect=pin)
    checks = json.loads((folder/'check.json').read_bytes())
    assert checks['inventory'] == pin and len(info['roots']) == len(checks['records']) == 24
    rows = {p['run_id']: p for p in info['products']}
    groups, old, revised = [], [], []
    for key, record in sorted(checks['records'].items()):
        run = record['run']
        assert run in info['roots'] and rows[run]['inputs']['{recipe}']['run_id'] == record['fit']
        net = controller(root/record['fit']/'model.safetensors', f'timing-clock-{key}')
        trace = root/run/'episodes.npz'
        assert sha256(trace.read_bytes()).hexdigest() == record['trace']
        with np.load(trace, allow_pickle=False) as saved:
            for n in range(722001, 722005):
                batch = {k.split('-', 1)[1]: torch.from_numpy(saved[k])
                         for k in saved.files if k.startswith(f'{n}-')}
                offer = batch['offer']
                role = batch['complete'].long()-batch['deep'].long()
                groups.append(role)
                initial, changed = [], []
                for name, push in [('minus', -.0225), ('plus', .0225)]:
                    keep, spend = batch['live_'+name]
                    args = net, batch['states'], offer, batch['commands'][0], push
                    actions, cost = decline(*args, True)
                    assert torch.equal(keep, cost) and torch.equal(actions, batch['actions_'+name][0])
                    free, alt = decline(*args, False)
                    assert not ((free != actions) & (torch.arange(10) <= offer[:, None])).any()
                    initial.append(role*(keep-spend))
                    changed.append(role*(alt-spend))
                assert torch.equal(sum(initial)/2, batch['live_deep']-batch['live_complete'])
                old.append(torch.stack(initial))
                revised.append(torch.stack(changed))
    group = torch.cat(groups)
    assert v1.verify_saved_benchmark_inputs(root, 'impulse', expect=pin) == info
    result = {}
    for label, selected in [('all', group.abs() <= 1), ('complete_coasts', group == 1), ('four_coasts', group == -1)]:
        before, after = (torch.cat(seq, 1)[:, selected] for seq in (old, revised))
        result[label] = dict(count=int(selected.sum()), changed=int((before != after).any(0).sum()),
                             veto=before.mean().item(), removed=after.mean().item(),
                             worst_before=before.min().item(), worst_after=after.min().item())
    return result


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    print(json.dumps(intervene(Path(sys.argv[1]), sys.argv[2]), allow_nan=False, indent=2))
