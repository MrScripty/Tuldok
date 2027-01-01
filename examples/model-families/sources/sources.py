"""Cross initial weights, training starts and action noise without shifting the old draws."""
import hashlib
from pathlib import Path

import torch
from torch import nn

import control


def name(cfg):
    return f"grid-{cfg['signal']}-{cfg['init']}-{cfg['starts']}-{cfg['seed']}"


def model(cfg, base):
    if base is not None or cfg['signal'] not in ('clock', 'constant'):
        raise ValueError('Train a clock or constant policy from scratch.')
    if control.HORIZON != 20 or hashlib.sha256(Path(control.__file__).read_bytes()).hexdigest() != cfg['control_sha256']:
        raise ValueError('Use the original pilot simulator.')
    torch.manual_seed(cfg['init'])
    net = nn.Sequential(nn.Linear(3, 24), nn.Tanh(), nn.Linear(24, 3))
    # Fit.save already captures the global CPU generator and its own
    # sampling generator. Reserve the former entirely for training starts.
    torch.manual_seed(cfg['starts'] + 1000)
    return net


def optimizer(net, cfg):
    return control.optimizer(net, cfg)


def observe(x, v, step, signal):
    time = 1-2*step/19 if signal == 'clock' else 0.
    return torch.stack([x, 5*v, torch.full_like(x, time)], dim=1)


def training_starts(batch, rng):
    # Each old update drew starts then sampled 20 categorical actions.
    # Advance both streams by that schedule, using only the relevant draws.
    x, v = control.starts(batch, None)
    dummy = torch.ones(batch, 3)
    for _ in range(control.HORIZON):
        torch.multinomial(dummy, 1)
    control.starts(batch, rng)
    return x, v


def loss(net, cfg, rng):
    x, v = training_starts(cfg['batch'], rng)
    logs, rewards, entropies = [], [], []
    for step in range(control.HORIZON):
        logp = net(observe(x, v, step, cfg['signal'])).log_softmax(1)
        action = torch.multinomial(logp.exp(), 1, generator=rng)
        x, v, cost = control.transition(x, v, action[:, 0]-1)
        logs.append(logp.gather(1, action)[:, 0])
        rewards.append(-cost)
        entropies.append(-(logp.exp()*logp).sum(1))
    returns = torch.stack(rewards).flip(0).cumsum(0).flip(0)
    advantage = returns - returns.mean(1, keepdim=True)
    return -(torch.stack(logs)*advantage + .001*torch.stack(entropies)).mean()
