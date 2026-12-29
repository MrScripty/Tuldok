"""Trace which training signal changes a plume JEPA update. Run on CPU from the repository root."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from tuldok_log.probes import step_effects

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'plume-world/code'))
from jepa import HORIZON, JEPA, window  # noqa: E402
from simulate import simulate  # noqa: E402

SEEDS = (203, 211, 223, 227, 233, 239, 251, 263)
STEPS = (1, 32, 128, 687)


def snapshot(model):
    return {k: p.detach().clone() for k, p in model.named_parameters() if k.startswith(('context.', 'predictor.'))}


def update(model, optimizer, batch, latent_weight, density_weight):
    optimizer.zero_grad(set_to_none=True)
    frame, commands, future = batch
    features = model(frame, commands, True)
    latent = F.smooth_l1_loss(features, model.encode_target(future))
    density = F.smooth_l1_loss(model.head(features).squeeze(1), future)
    # Preserve zero gradients in the graph. Skipping a loss can leave grad=None.
    (latent_weight * latent + density_weight * density).backward()
    nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
    optimizer.step()
    model.update_target()


def diagnose(model, optimizer, batch, density_weight):
    """Advance the real model once. The small deterministic CPU model fits three disposable branches."""
    before = snapshot(model)
    outputs = {}
    for kind, latent, density in [('neither', 0, 0), ('first', 1, 0), ('second', 0, density_weight)]:
        # Copy together so the optimizer still refers to its corresponding parameters.
        branch, opt = deepcopy((model, optimizer))
        update(branch, opt, batch, latent, density)
        outputs[kind] = snapshot(branch)
    update(model, optimizer, batch, 1, density_weight)
    return step_effects(before, both=snapshot(model), **outputs)


def replay(frames, actions, seed, density_weight, last):
    torch.manual_seed(seed)
    generator = torch.Generator().manual_seed(seed + 1)
    model = JEPA(16)
    model.head = nn.Conv2d(16, 1, 1)
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=.001, foreach=False)
    stream = hashlib.sha256()
    rows = []
    for step in range(1, last + 1):
        indices = torch.randint(len(frames) * (frames.size(1) - HORIZON), (8,), generator=generator)
        batch = window(frames, actions, indices)
        stream.update(indices.numpy().astype('<i8', copy=False).tobytes())
        if step in STEPS:
            report = diagnose(model, optimizer, batch, density_weight)
            rows.append(dict(seed=seed, density_weight=density_weight, step=step,
                             windows_sha256=stream.hexdigest(), **report))
        else:
            update(model, optimizer, batch, 1, density_weight)
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all', action='store_true', help='run both objectives across all eight seeds to step 687')
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data = [torch.from_numpy(x).flatten(0, 1) for x in simulate(np.arange(6_000_000, 6_000_096))]
    jobs = [(s, w, 687) for s in SEEDS for w in (1., .1)] if args.all else [(251, 1., 32)]
    print(json.dumps([row for job in jobs for row in replay(*data, *job)], allow_nan=False, indent=2))
