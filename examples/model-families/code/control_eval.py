"""Held-out control observations and controls."""
import numpy as np
import torch


def evaluate(module, net, cfg, out):
    initial = module.starts(128, torch.Generator().manual_seed(module.TEST_SEED))
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(cfg['seed'])
        prior = module.model(cfg, None)
    data = dict(initial=torch.stack(initial, 1).numpy())
    rows = {f'episode-{i}': {} for i in range(len(initial[0]))}
    for name, policy in [('cost', net), ('untrained', prior), ('coast', None)]:
        actions, costs = module.rollout(policy, initial)
        data[name] = actions.numpy()
        for i, value in enumerate(costs):
            rows[f'episode-{i}'][name] = float(value)
    np.savez(out / 'episodes.npz', **data)
    return rows
