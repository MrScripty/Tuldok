"""Class-conditional velocity field for straight lines from Gaussian noise to grayscale images."""
import math

import torch
from torch import nn
from torch.nn import functional as F

PIXELS = 28 * 28
FEATURES = 42


class Residual(nn.Module):
    def __init__(self, width, gated):
        super().__init__()
        self.gated = gated
        self.norm = nn.LayerNorm(width, elementwise_affine=False)
        self.condition = nn.Linear(width, width)
        self.mlp = nn.Sequential(nn.Linear(width, width * 2), nn.SiLU(), nn.Linear(width * 2, width))

    def forward(self, x, condition):
        shift = self.condition(condition)
        h = self.norm(x)
        if self.gated:
            h = h * (1 + shift.tanh())
        return x + self.mlp(h + shift)


class Flow(nn.Module):
    def __init__(self, width, depth, gated):
        super().__init__()
        self.input = nn.Linear(PIXELS, width)
        self.context = nn.Sequential(nn.Linear(FEATURES, width), nn.SiLU())
        self.blocks = nn.ModuleList(Residual(width, gated) for _ in range(depth))
        self.output = nn.Linear(width, PIXELS)
        self.register_buffer('bands', torch.arange(1, 17) * math.pi, persistent=False)

    def forward(self, x, t, labels):
        phase = t[:, None] * self.bands
        context = self.context(torch.cat([phase.cos(), phase.sin(), F.one_hot(labels, 10).float()], dim=1))
        h = self.input(x)
        for block in self.blocks:
            h = block(h, context)
        # Both arms share a linear contraction so noise outside the learned subspace can decay.
        return self.output(h) - 2 * x


def cost(cfg):
    # Count multiply and add separately. Input pixels and condition features need no gradients.
    d = cfg['width']
    return cfg['batch'] * (4 * d * (PIXELS + FEATURES) + 6 * d * (5 * d * cfg['depth'] + PIXELS))


def bridge(noise, images, times):
    return torch.lerp(noise, images, times[:, None]), images - noise


@torch.inference_mode()
def integrate(model, noise, labels, steps=32):
    """Fixed-step Euler solver. Return the start, quarter points and endpoint, before clipping."""
    if type(steps) is not int or steps < 4 or steps % 4:
        raise ValueError('Use a positive multiple of four integration steps.')
    states = [noise]
    x = noise
    for i in range(steps):
        t = x.new_full((len(x),), i / steps)
        x = x + model(x, t, labels) / steps
        if (i + 1) % (steps // 4) == 0:
            states.append(x)
    result = torch.stack(states)
    if not torch.isfinite(result).all():
        raise ValueError('Non-finite trajectory. Inspect the velocity model.')
    return result
