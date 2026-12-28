"""A conditional diagonal state-space synthesizer. One damped complex pole per harmonic."""

import torch
from torch import nn

RATE, LENGTH = 8000, 2048
HELD = (50, 53, 56, 59, 62, 65, 68, 71)
TRAIN = tuple(i for i in range(48, 73) if i not in HELD)


def frequency(notes):
    return 440 * 2**((notes.float()-69)/12)


def reference(notes, brightness):
    # An analytic source independent of the state-space implementation.
    t = torch.arange(LENGTH, dtype=torch.float64) / RATE
    phase = frequency(notes).double()[:, None] * (2*torch.pi) * t
    b = brightness.double()[:, None]
    pitch = (notes[:, None].double()-60)/12
    first = 0.46*torch.exp(-(5 + pitch)*t) * torch.sin(phase)
    second = (0.06+0.17*b)*torch.exp(-(9 + 3*b)*t) * torch.sin(2*phase)
    third = (0.035+0.12*b)*torch.exp(-(15 - 2*pitch)*t) * torch.sin(3*phase)
    return (first + second + third).float()


class Synth(nn.Module):
    def __init__(self):
        super().__init__()
        self.control = nn.Sequential(nn.Linear(2, 24), nn.SiLU(), nn.Linear(24, 6))

    def poles(self, notes, brightness):
        context = torch.stack([(notes.float()-60)/12, brightness], dim=1)
        envelope, rate = self.control(context).chunk(2, dim=1)
        gain = 0.6 * torch.sigmoid(envelope)
        decay = (1 + 24 * torch.sigmoid(rate)) / RATE
        angle = (2*torch.pi/RATE) * frequency(notes)[:, None] * torch.arange(1, 4)
        return gain, decay, angle

    def forward(self, notes, brightness):
        # Impulse response of h[t+1] = exp(-decay + i*angle) h[t] with h[0] = gain.
        gain, decay, angle = self.poles(notes, brightness)
        t = torch.arange(LENGTH)
        amplitude = gain[:, :, None] * torch.exp(-decay[:, :, None]*t)
        return (amplitude * torch.sin(angle[:, :, None]*t)).sum(1)


def model(cfg, base):
    return Synth()


def loss(net, cfg, rng):
    notes = torch.tensor(TRAIN)[torch.randint(len(TRAIN), (cfg['batch'],), generator=rng)]
    b = torch.rand(len(notes), generator=rng)
    return (net(notes, b) - reference(notes, b)).square().mean()
