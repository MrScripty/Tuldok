"""Train the direct plume baseline with an independently initialized supervised head."""
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import save_file
import torch
from torch import nn
from torch.nn import functional as F

from fit_readouts import fields, gradient
from jepa import HORIZON, JEPA, WARMUP, cost, readout, window


def initialize(width, seed, head):
    torch.manual_seed(seed)
    model = JEPA(width)
    if seed != head:
        torch.manual_seed(head)
        JEPA(width)  # Reproduce the RNG position just before the donor's head.
    model.head = nn.Conv2d(width, 1, 1)
    return model


def fit(data, calibration, settings, out):
    from tuldok_log import Logger, TrainingCost, WorkMeter

    cfg = json.loads(settings.read_bytes())
    out.mkdir(exist_ok=True)
    model = initialize(cfg['width'], cfg['seed'], cfg['head'])
    parameters = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(parameters, lr=.001, foreach=False)
    with np.load(data) as archive:
        frames, actions = (torch.from_numpy(archive[k]).flatten(0, 1) for k in ('frames', 'actions'))
    steps, batch = cfg['steps']+WARMUP, cfg['batch']
    draws = torch.randint(len(frames)*(frames.size(1)-HORIZON), (steps, batch),
                          generator=torch.Generator().manual_seed(cfg['stream']+1))
    meter = WorkMeter('plume-jepa', 'windows', batch_size=batch, precision='fp32',
                      measured_steps=cfg['steps'], training=TrainingCost('plume-objective-conv-v1', 'direct',
                                                                        cost(cfg), WARMUP))
    snapshots, trace = {}, []

    def capture(step):
        for name, value in model.state_dict().items():
            snapshots[f'{step}.{name}'] = value.clone()

    capture(0)
    with Logger(out) as logger:
        for step, indices in enumerate(draws, 1):
            with meter.step() if step > WARMUP else nullcontext() as timing:
                x, u, y = window(frames, actions, indices)
                if timing:
                    timing.compute(batch)
                optimizer.zero_grad(set_to_none=True)
                loss = F.smooth_l1_loss(model.head(model(x, u, True)).squeeze(1), y)
                loss.backward()
                norm = nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
                optimizer.step()
            logger.log(step, loss=loss.item(), grad=norm.item())
            if step in (1, 8, 64, 256, steps):
                capture(step)
                trace.append(dict(step=step, loss=loss.item(), grad=norm.item()))
    meter.publish()
    save_file(snapshots, out/'snapshots.safetensors')
    model.requires_grad_(False).eval()
    state = model.state_dict()
    with np.load(calibration) as panel:
        features, density = fields(model, panel, 'ordinary')
        state['calibration'] = torch.from_numpy(panel['ids'])
    for name, target in [('density', density), ('magnitude', gradient(density))]:
        state[name], state[name+'_bias'] = readout(features, target)
    save_file(state, out/'probe.safetensors')
    report = dict(config=cfg, trace=trace, steps=steps,
                  windows_sha256=sha256(draws.numpy().astype('<i8').tobytes()).hexdigest())
    (out/'fit.json').write_text(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    fit(*map(Path, sys.argv[1:]))
