"""Neural transport on a periodic grid. The simulator is intentionally absent at inference."""
import torch
from torch import nn

FEATURES = 7
DIRECTIONS = [(1, -1), (-1, -1), (1, -2), (-1, -2)]


def cost(cfg):
    """Dense forward, parameter and input gradients. First-step inputs have no gradients."""
    n, w, k = cfg['batch'] * 24**2, cfg['width'], cfg['horizon']
    return n * (6*k*(FEATURES*w + w*w + 5*w) - 2*FEATURES*w)


class Transport(nn.Module):
    def __init__(self, width, scatter):
        super().__init__()
        self.scatter = scatter
        self.net = nn.Sequential(nn.Linear(FEATURES, width), nn.SiLU(), nn.Linear(width, width), nn.SiLU(),
                                 nn.Linear(width, 5))

    def forward(self, density, command):
        u, v = command.unbind(-1)
        context = torch.stack([density, u*3, v*3, u.roll(1, -1)*3, u.roll(-1, -1)*3,
                               v.roll(1, -2)*3, v.roll(-1, -2)*3], dim=-1)
        weights = self.net(context).float().softmax(-1).unbind(-1)
        result = weights[0] * density
        for w, (shift, axis) in zip(weights[1:], DIRECTIONS, strict=True):
            if self.scatter:
                result = result + (w * density).roll(shift, axis)
            else:
                result = result + w * density.roll(shift, axis)
        return result

    def rollout(self, initial, commands):
        """No future observations are accepted. Axis one is time."""
        x = initial
        predicted = []
        for action in commands.unbind(1):
            x = self(x, action)
            predicted.append(x)
        return torch.stack(predicted, dim=1)
