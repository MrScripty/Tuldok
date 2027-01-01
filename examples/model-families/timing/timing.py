"""Train with true time, the same values in random order, or a zero channel."""
import hashlib
from pathlib import Path

import numpy as np
import torch
from torch import nn

import control

SIGNALS = ('constant', 'clock', 'shuffle')


def model(cfg, base):
    digest = hashlib.sha256(Path(control.__file__).read_bytes()).hexdigest()
    if digest != cfg['control_sha256'] or control.HORIZON != 20:
        raise ValueError('Use the pilot steering simulator.')
    if cfg['signal'] not in SIGNALS or base is not None:
        raise ValueError('Train a timing policy from scratch.')
    return nn.Sequential(nn.Linear(3, 24), nn.Tanh(), nn.Linear(24, 3))


def optimizer(net, cfg):
    return control.optimizer(net, cfg)


def readings(batch, signal):
    ticks = torch.tensor([1-2*i/19 for i in range(20)])
    if signal == 'constant':
        return torch.zeros(batch, 20)
    if signal == 'clock':
        return ticks.expand(batch, -1)
    if signal == 'shuffle':
        # Fit saves NumPy's stream independently of the action generator.
        return ticks[np.stack([np.random.permutation(20) for _ in range(batch)])]
    raise ValueError('Unknown clock signal.')


def loss(net, cfg, rng):
    times = iter(readings(cfg['batch'], cfg['signal']).T)

    def predict(state):
        return net(torch.cat((state, next(times)[:, None]), dim=1))

    return control.loss(predict, cfg, rng)
