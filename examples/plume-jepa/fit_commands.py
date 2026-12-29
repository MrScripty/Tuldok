"""Hold examples, initialization and optimization fixed when changing the latent response loss."""
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import save_file
import torch
from torch import nn
from torch.nn import functional as F

from fit_readouts import fields, gradient
from jepa import JEPA, WARMUP, cost, readout


def batch(frames, actions, future, index):
    width = frames.size(2)
    scene, source, time = index//(2*width), index//width % 2, index % width
    x = frames[scene, source, time].repeat_interleave(2, dim=0)
    window = time[:, None]+torch.arange(8)
    u = actions[scene[:, None], :, window].transpose(1, 2).flatten(0, 1)
    return x, u, future[scene, source, time].flatten(0, 1)


def difference(x, arm):
    a, b = x[::2], x[1::2]
    if arm == 'rotated':
        b = b.roll(1, 0)
    elif arm != 'paired':
        raise ValueError('Expected a paired or rotated loss.')
    return (a-b)/2


def objective(predicted, target, arm):
    base = F.smooth_l1_loss(predicted, target)
    if arm == 'base':
        return base
    return base+4*F.smooth_l1_loss(difference(predicted, arm), difference(target, arm))


def train(data, calibration, settings, out):
    from tuldok_log import Logger, TrainingCost, WorkMeter

    cfg = json.loads(settings.read_bytes())
    seed, arm = cfg['seed'], cfg['arm']
    torch.manual_seed(seed)
    model = JEPA(cfg['width'])
    initial = hashlib.sha256(nn.utils.parameters_to_vector(model.parameters()).detach().numpy().tobytes())
    opt = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=.001, foreach=False)
    with np.load(data) as raw:
        frames, actions, future = [torch.from_numpy(raw[key]) for key in ('frames', 'actions', 'future')]
        families = raw['ids']
    draws = torch.randint(int(np.prod(frames.shape[:3])), (cfg['steps']+WARMUP, cfg['batch']//2),
                          generator=torch.Generator().manual_seed(seed+1))
    meter = WorkMeter('plume-jepa', 'windows', batch_size=cfg['batch'], precision='fp32',
                      measured_steps=cfg['steps'], training=TrainingCost('plume-jepa-conv-v1', arm, cost(cfg), WARMUP))
    out.mkdir(exist_ok=True)
    with Logger(out) as logger:
        for i, index in enumerate(draws, 1):
            with meter.step() if i > WARMUP else nullcontext() as timing:
                x, u, y = batch(frames, actions, future, index)
                if timing:
                    timing.compute(cfg['batch'])
                opt.zero_grad(set_to_none=True)
                loss = objective(model(x, u, True), model.encode_target(y), arm)
                loss.backward()
                norm = nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
                opt.step()
                model.update_target()
            logger.log(i, loss=loss.item(), grad=norm.item())
    meter.publish()
    model.requires_grad_(False).eval()
    state = model.state_dict()
    with np.load(calibration) as panel:
        features, density = fields(model, panel, 'ordinary')
        state['calibration'] = torch.from_numpy(panel['ids'])
    for name, target in [('density', density), ('magnitude', gradient(density))]:
        state[name], state[name+'_bias'] = readout(features, target)
    state['families'] = torch.from_numpy(families)
    save_file(state, out/'probe.safetensors')
    report = dict(config=cfg, initial_sha256=initial.hexdigest(), steps=len(draws),
                  draws_sha256=hashlib.sha256(draws.numpy().astype('<i8').tobytes()).hexdigest(),
                  repeated_neighbors=int((draws == draws.roll(1, 1)).sum()), flops_per_step=cost(cfg))
    (out/'fit.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train(*map(Path, sys.argv[1:]))
