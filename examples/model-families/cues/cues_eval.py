"""Exchange observations only at the veto gate on paths with identical proposed commands."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np


def match(actions):
    return np.nonzero(np.all(actions[:, None, :] == actions[None, :, :], axis=2))


def first(actions, vetoes):
    eligible = (actions != 0) & vetoes
    return np.where(eligible.any(axis=1), eligible.argmax(axis=1), actions.shape[1])


def savings(gains, recipients, times):
    # A veto that never fires leaves the original rollout unchanged.
    scores = np.pad(gains, ((0, 0), (0, 1)))[recipients, times]
    return np.bincount(recipients, weights=scores)/np.bincount(recipients)


def intervene(net, states, paths):
    import torch

    from coasting_eval import decisions
    import control

    actions = paths['zero'][:512]
    recipient, donor = match(actions)
    planned = actions[recipient]
    vetoes = {k: np.zeros_like(planned, dtype=bool) for k in ('intact', 'position', 'velocity', 'joint')}
    x, v = states[:512].unbind(1)
    for t, commands in enumerate(actions.T):
        # The underlying proposal and motion always use the recipient's own state.
        active = np.flatnonzero(planned[:, t])
        if len(active):
            a, b = recipient[active], donor[active]
            sources = dict(intact=(a, a), position=(b, a), velocity=(a, b), joint=(b, b))
            for key, (sx, sv) in sources.items():
                wait, _ = decisions(net, x[sx], v[sv], -10/19)
                vetoes[key][active, t] = wait.numpy()
        x, v, _ = control.transition(x, v, torch.from_numpy(commands).long())
    times = {key: first(planned, waits) for key, waits in vetoes.items()}
    expected = first(actions, actions != paths['once'][:512])
    np.testing.assert_array_equal(times['intact'], expected[recipient])
    np.testing.assert_array_equal(times['joint'], expected[donor])
    for key, steps in times.items():
        np.testing.assert_array_equal(steps[recipient == donor], expected)
        paths[key] = steps.astype(np.int8)
    return {k: savings(paths['gains'], recipient, steps) for k, steps in times.items()}


def score(path, subject, benchmark, out):
    from safetensors import safe_open
    import torch

    from coasting_eval import panel
    from common import seed, write
    from lottery_eval import evaluate
    import timing

    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if benchmark != 'cues' or subject != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected subject or benchmark.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    with torch.inference_mode():
        states = panel(717198)
        original, paths = evaluate(net.eval(), states)
        rows = intervene(net, states, paths)
        np.testing.assert_allclose(rows['intact'], original['learned'], atol=1e-12, rtol=0)
    values = [dict(case=f'pair-{i}', metric=k, value=float(v))
              for k, savings in rows.items() for i, v in enumerate(savings)]
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **paths)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
