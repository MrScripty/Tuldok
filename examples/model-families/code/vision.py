"""Depthwise image encoding and text-guided object selection, with optional low-rank transfer."""
import copy

from safetensors.torch import load_file
import torch
from torch import nn
from torch.nn import functional as F

QUERIES = ('left', 'right')
TEST_SEED = 18047


def scenes(n, rng):
    # Draw two distinct classes so neither a query nor an unqueried image determines the label.
    first = torch.randint(3, (n,), generator=rng)
    labels = torch.stack([first, (first + torch.randint(1, 3, (n,), generator=rng)) % 3], 1)
    y, x = torch.meshgrid(torch.arange(16), torch.arange(16), indexing='ij')
    centers = torch.randint(6, 10, (2, n, 2, 1, 1), generator=rng)
    x, y = (x-centers[0]).abs(), (y-centers[1]).abs()
    masks = torch.stack([x*x + y*y <= 16, torch.maximum(x, y) <= 4,
                         (torch.maximum(x, y) <= 5) & (torch.minimum(x, y) <= 1)], 2)
    pixels = masks.gather(2, labels[:, :, None, None, None].expand(-1, -1, 1, 16, 16)).squeeze(2).float()
    pixels = pixels*torch.rand(n, 2, 1, 1, generator=rng).mul(0.3).add(0.7)
    pixels += torch.randn(pixels.shape, generator=rng)*0.04
    return torch.cat(pixels.unbind(1), dim=-1)[:, None], labels


def tokenize(words):
    return torch.tensor([QUERIES.index(word) + 1 for word in words])


class Camera(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Sequential(nn.Conv2d(1, 12, 3, padding=1), nn.SiLU(),
                                     nn.Conv2d(12, 12, 3, padding=1, groups=12), nn.SiLU(),
                                     nn.Conv2d(12, 24, 1), nn.SiLU(), nn.AvgPool2d(2),
                                     nn.Conv2d(24, 24, 3, padding=1, groups=24), nn.SiLU(),
                                     nn.Conv2d(24, 24, 1), nn.SiLU(), nn.AdaptiveAvgPool2d(1))
        self.words = nn.Embedding(3, 8, padding_idx=0)
        self.query = nn.Linear(8, 8, bias=False)
        self.keys = nn.Parameter(torch.randn(2, 8))
        self.head = nn.Linear(24, 3)

    def forward(self, image, tokens, adapter=None):
        crops = torch.cat(image.chunk(2, dim=3))
        left, right = self.encoder(crops).flatten(1).chunk(2)
        features = torch.stack([left, right], 1)
        word = self.words(tokens)
        q = self.query(word)
        if adapter is not None:
            q = q + adapter(word)
        weights = (q @ self.keys.T / 8**0.5).softmax(-1)
        return self.head(weights @ features)


def pack(weight):
    """Per-output symmetric rounding. Two signed values in each byte, low nibble first."""
    rows = weight.detach().flatten(1)
    scale = rows.abs().amax(1, keepdim=True).clamp_min(1e-12)/7
    q = ((rows/scale).round().clamp(-7, 7) + 7).to(torch.uint8).flatten()
    if q.numel() % 2:
        q = F.pad(q, (0, 1), value=7)
    return q[0::2] | (q[1::2] << 4), scale


class Packed(nn.Module):
    """Packed storage with explicit FP32 dequantization and computation."""
    def __init__(self, layer):
        super().__init__()
        codes, scale = pack(layer.weight)
        self.register_buffer('codes', codes)
        self.register_buffer('scale', scale)
        self.register_buffer('bias', None if layer.bias is None else layer.bias.detach().clone())
        self.shape = layer.weight.shape
        self.conv = (layer.stride, layer.padding, layer.dilation, layer.groups) if isinstance(layer, nn.Conv2d) else None

    def weight_fp32(self):
        nibbles = torch.stack([self.codes & 15, self.codes >> 4], dim=1).flatten()[:self.shape.numel()]
        rows = nibbles.reshape(self.shape[0], -1).float() - 7
        return (rows * self.scale).reshape(self.shape)

    def forward(self, x):
        weight = self.weight_fp32()
        if self.conv:
            return F.conv2d(x, weight, self.bias, *self.conv)
        return F.linear(x, weight, self.bias)


def compress(module):
    for name, layer in list(module.named_children()):
        if isinstance(layer, (nn.Linear, nn.Conv2d)):
            setattr(module, name, Packed(layer))
        else:
            compress(layer)


class Adapter(nn.Module):
    def __init__(self, camera, packed):
        super().__init__()
        self.base = camera.requires_grad_(False)
        if packed:
            compress(self.base)
        self.delta = nn.Sequential(nn.Linear(8, 2, bias=False), nn.Linear(2, 8, bias=False))
        nn.init.zeros_(self.delta[1].weight)

    def forward(self, x, tokens):
        return self.base(x, tokens, self.delta)

    @torch.no_grad()
    def merged(self):
        camera = copy.deepcopy(self.base)
        w = camera.query.weight_fp32() if isinstance(camera.query, Packed) else camera.query.weight
        camera.query = nn.Linear(8, 8, bias=False)
        camera.query.weight.copy_(w + self.delta[1].weight @ self.delta[0].weight)
        return camera


def model(cfg, base):
    net = Camera()
    if cfg['task'] == 'vision':
        return net
    if base is not None:
        net.load_state_dict(load_file(base))
    return Adapter(net, cfg['task'] == 'int4')


def examples(n, rng, mirror):
    x, labels = scenes(n, rng)
    # The lens is now reversed. The two questions still refer to the original physical sides.
    return (x.flip(3) if mirror else x), tokenize(QUERIES).expand(n, -1), labels


def loss(net, cfg, rng):
    x, tokens, labels = examples(cfg['batch'], rng, cfg['task'] != 'vision')
    return F.cross_entropy(net(x, tokens).reshape(-1, 3), labels.flatten())
