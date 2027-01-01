"""Run the original on-policy loss with a time channel or its zero control."""
import hashlib
from pathlib import Path

import torch
from torch import nn

import control


def model(cfg, base):
    digest = hashlib.sha256(Path(control.__file__).read_bytes()).hexdigest()
    if digest != cfg['control_sha256'] or control.HORIZON != 20:
        raise ValueError('Recreate the study from the same pilot source.')
    if cfg['signal'] not in ('clock', 'constant') or base is not None:
        raise ValueError('Use a clock or constant policy trained from scratch.')
    return nn.Sequential(nn.Linear(3, 24), nn.Tanh(), nn.Linear(24, 3))


def optimizer(net, cfg):
    return control.optimizer(net, cfg)


def observe(state, step, signal):
    time = 1 - 2*step/19 if signal == 'clock' else 0.
    return torch.cat((state, state.new_full((len(state), 1), time)), dim=1)


def loss(net, cfg, rng):
    steps = iter(range(control.HORIZON))

    def predict(state):
        return net(observe(state, next(steps), cfg['signal']))

    result = control.loss(predict, cfg, rng)
    if next(steps, None) is not None:
        raise ValueError('Expected one policy call per decision.')
    return result
