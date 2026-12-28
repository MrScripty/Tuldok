"""Pre-norm causal decoder with tied embeddings and an optional per-layer attention window."""
import math

import torch
from torch import nn
from torch.nn import functional as F

from corpus import BOS, EOS

VOCAB = EOS + 1


class GELU(nn.Module):
    def forward(self, x):
        # Some CPU oneDNN kernels have no BF16 GELU backward. Keep the projections in BF16.
        if x.device.type == 'cpu' and x.dtype == torch.bfloat16:
            return F.gelu(x.float()).to(x.dtype)
        return F.gelu(x)


class Block(nn.Module):
    def __init__(self, width, heads, dropout, *, recompute=False):
        super().__init__()
        self.heads = heads
        self.recompute = recompute
        self.norm = nn.LayerNorm(width)
        self.qkv = nn.Linear(width, width * 3, bias=False)
        self.output = nn.Linear(width, width, bias=False)
        self.mlp = nn.Sequential(nn.LayerNorm(width), nn.Linear(width, 4 * width, bias=False), GELU(),
                                 nn.Linear(4 * width, width, bias=False))
        self.drop = nn.Dropout(dropout)

    def forward(self, x, mask):
        if self.recompute and self.training and torch.is_grad_enabled():
            from torch.utils.checkpoint import checkpoint, set_checkpoint_early_stop

            # Replay the complete block math. Block-level output probes still fire just once.
            with set_checkpoint_early_stop(False):
                return checkpoint(self._compute, x, mask, use_reentrant=False, preserve_rng_state=True)
        return self._compute(x, mask)

    def _compute(self, x, mask):
        b, t, d = x.shape
        q, k, v = self.qkv(self.norm(x)).view(b, t, 3, self.heads, d // self.heads).permute(2, 0, 3, 1, 4).unbind()
        attn = F.scaled_dot_product_attention(q, k, v, attn_mask=mask)
        x = x + self.drop(self.output(attn.transpose(1, 2).reshape(b, t, d)))
        return x + self.drop(self.mlp(x))


def layout(tokens, window):
    # Each packed document restarts positions and cannot read the previous document's keys.
    pos = torch.arange(tokens.shape[1], device=tokens.device)
    starts = torch.where(tokens == BOS, pos, 0).cummax(dim=1).values
    query = pos[:, None]
    allowed = (pos <= query) & (pos >= starts[:, :, None])
    if window:
        allowed &= pos > query - window
    return pos - starts, allowed[:, None]


def recompute_blocks(cfg):
    enabled = cfg.get('recompute_blocks', False)
    if type(enabled) is not bool:
        raise ValueError('Choose true or false for recompute_blocks.')
    return enabled


class Decoder(nn.Module):
    def __init__(self, cfg):
        super().__init__()
        width = cfg['width']
        self.window = cfg['window']
        self.token = nn.Embedding(VOCAB, width)
        self.position = nn.Embedding(cfg['context'], width)
        recompute = recompute_blocks(cfg)
        self.blocks = nn.ModuleList(Block(width, cfg['heads'], cfg['dropout'], recompute=recompute)
                                    for _ in range(cfg['layers']))
        self.norm = nn.LayerNorm(width)
        for param in self.parameters():
            if param.ndim > 1:
                nn.init.normal_(param, std=0.02)
        for block in self.blocks:
            for projection in (block.output, block.mlp[-1]):
                nn.init.normal_(projection.weight, std=0.02 / math.sqrt(2 * len(self.blocks)))

    def forward(self, x):
        pos, mask = layout(x, self.window)
        h = self.token(x) + self.position(pos)
        for block in self.blocks:
            h = block(h, mask)
        return F.linear(self.norm(h), self.token.weight)


def convention(cfg):
    return 'dense-decoder-recompute-v1' if recompute_blocks(cfg) else 'dense-decoder-v1'


def cost(cfg):
    # Two FLOPs per multiply-add. Only the blocks replay, never the output projection.
    d, t = cfg['width'], cfg['context']
    passes = 4 if recompute_blocks(cfg) else 3
    return 2 * cfg['batch'] * t * (passes * cfg['layers'] * (12 * d * d + 2 * d * t) + 3 * d * VOCAB)


@torch.inference_mode()
def generate(model, prompt, count, seed):
    """Sample raw bytes in FP32. The caller decides how to display or save them."""
    rng = torch.Generator().manual_seed(seed)
    device = model.token.weight.device
    tokens = [BOS, *prompt]
    model.eval()
    for _ in range(count):
        x = torch.tensor([tokens[-model.position.num_embeddings:]], device=device)
        logits = model(x)[0, -1].float().cpu()
        logits[BOS] = -torch.inf
        chosen = torch.multinomial(logits.softmax(dim=-1), 1, generator=rng).item()
        if chosen == EOS:
            break
        tokens.append(chosen)
    return bytes(tokens[1 + len(prompt):])
