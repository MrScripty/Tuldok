"""Frozen byte decoder projections with optional packed storage and trainable QKV corrections."""
import hashlib
import json
from pathlib import Path
import sys

from safetensors import safe_open
from safetensors.torch import save_file
import torch
from torch import nn
from torch.nn import functional as F

from model import Decoder

GROUP = 32


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def quantize(weight):
    groups = weight.reshape(-1, GROUP)
    scale = groups.abs().amax(1, keepdim=True) / 7
    scale.masked_fill_(scale == 0, 1)
    code = (groups / scale).round().clamp_(-7, 7).add_(7).byte().view(weight.shape)
    return code[:, ::2] | (code[:, 1::2] << 4), scale


def unpack(packed, scale):
    codes = torch.stack((packed & 15, packed >> 4), dim=-1)
    return codes.view(-1, GROUP).float().sub_(7).mul_(scale).view(len(packed), -1)


class Frozen(torch.autograd.Function):
    """Keep packed buffers through backward and reconstruct just the active matrix."""
    @staticmethod
    def forward(ctx, x, packed, scale):
        ctx.save_for_backward(packed, scale)
        return F.linear(x, unpack(packed, scale))

    @staticmethod
    def backward(ctx, gradient):
        return gradient @ unpack(*ctx.saved_tensors), None, None


class PackedLinear(nn.Module):
    def __init__(self, linear):
        super().__init__()
        rows, cols = linear.weight.shape
        self.register_buffer('packed', torch.empty(rows, cols // 2, dtype=torch.uint8))
        self.register_buffer('scale', torch.empty(rows * cols // GROUP, 1))

    def forward(self, x):
        return Frozen.apply(x, self.packed, self.scale)


class Correction(nn.Module):
    def __init__(self, frozen, width, rank):
        super().__init__()
        self.base = frozen
        self.down = nn.Linear(width, rank, bias=False)
        self.up = nn.Linear(rank, 3 * width, bias=False)
        nn.init.zeros_(self.up.weight)

    def forward(self, x):
        return self.base(x) + self.up(self.down(x))


def pack(source, destination):
    result = {}
    with safe_open(source, framework='pt', device='cpu') as file:
        for name in file.keys():
            weight = file.get_tensor(name)
            if not torch.isfinite(weight).all():
                raise ValueError('Non-finite base weights.')
            if name.startswith('blocks.') and weight.ndim == 2:
                prefix = name.removesuffix('weight')
                result[prefix + 'packed'], result[prefix + 'scale'] = quantize(weight)
            else:
                result[name] = weight
        settings = file.metadata()['settings']
    save_file(result, str(destination), metadata=dict(settings=settings, parent=digest(source), format='int4-group32-v1'))


def load_base(path, mode):
    with safe_open(path, framework='pt', device='cpu') as file:
        meta = file.metadata()
        if mode not in ('int4', 'fp32') or (mode == 'int4') != (meta.get('format') == 'int4-group32-v1'):
            raise ValueError('Select the matching frozen decoder.')
        cfg = json.loads(meta['settings'])
        with torch.device('meta'):
            net = Decoder(cfg)
            if mode == 'int4':
                for block in net.blocks:
                    block.qkv = PackedLinear(block.qkv)
                    block.output = PackedLinear(block.output)
                    for i in (1, 3):
                        block.mlp[i] = PackedLinear(block.mlp[i])
        net.load_state_dict({name: file.get_tensor(name) for name in file.keys()}, assign=True)
    return net.requires_grad_(False).eval()


def attach(net, cfg):
    torch.manual_seed(cfg['seed'])
    for layer in net.blocks:
        layer.qkv = Correction(layer.qkv, net.token.embedding_dim, cfg['rank'])
    return {name: param for name, param in net.named_parameters() if param.requires_grad}


if __name__ == '__main__':
    pack(sys.argv[1], Path(sys.argv[2]) / 'packed.safetensors')
