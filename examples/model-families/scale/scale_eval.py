"""Move either input of the veto network while motion follows the original commands."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np

PROBES = ('equal_x', 'equal_v', 'local_x', 'local_v')


def groups(actions):
    _, ids = np.unique(actions, axis=0, return_inverse=True)
    return [np.flatnonzero(ids == i) for i in range(ids.max()+1)]


def distances(grouped, x, v):
    points = np.stack([x, v]).astype(float)
    spreads = np.zeros_like(points)
    for ids in grouped:
        if len(ids) > 1:
            spreads[:, ids] = points[:, ids].std(axis=1, keepdims=True)
    sx, sv = spreads
    shared = np.sqrt(sx*5*sv)
    return np.stack([shared, shared/5, sx, sv])


def observe(times, step, commands, waits):
    np.minimum(times, step, out=times, where=waits & (commands != 0))


def savings(times, gains):
    table = np.pad(gains, ((0, 0), (0, 1)))
    return table[np.arange(len(gains)), times].mean(axis=-2)


def intervene(net, states, paths):
    import torch

    from coasting_eval import decisions
    import control

    actions = paths['zero'][:512]
    grouped = groups(actions)
    # Radius, probe, sign, case. The sentinel 10 means no change in cost.
    times = np.full((3, 4, 2, 512), 10, np.int8)
    scales = np.array([.25, .5, 1.])[:, None, None, None]*np.array([-1., 1.])[:, None]
    x, v = states[:512].unbind(1)
    for step, commands in enumerate(actions.T):
        delta = scales*distances(grouped, x.numpy(), v.numpy())[:, None, :]
        dx = np.where(np.array([True, False, True, False])[:, None, None], delta, 0.)
        px = torch.from_numpy((x.numpy()+dx).astype(np.float32)).flatten()
        pv = torch.from_numpy((v.numpy()+(delta-dx)).astype(np.float32)).flatten()
        wait, _ = decisions(net, px, pv, -10/19)
        observe(times, step, commands, wait.numpy().reshape(times.shape))
        x, v, _ = control.transition(x, v, torch.from_numpy(commands).long())
    paths['times'] = times
    return dict(zip(PROBES, savings(times[1], paths['gains']), strict=True))


def score(path, subject, benchmark, out):
    from safetensors import safe_open
    import torch

    from coasting_eval import panel
    from common import seed, write
    from lottery_eval import evaluate
    import timing

    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if benchmark != 'scale' or subject != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected subject or benchmark.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    with torch.inference_mode():
        states = panel(717199)
        original, paths = evaluate(net.eval(), states)
        rows = dict(intact=original['learned'], **intervene(net, states, paths))
    values = [dict(case=f'pair-{i}', metric=k, value=float(v))
              for k, savings in rows.items() for i, v in enumerate(savings)]
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **paths)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
