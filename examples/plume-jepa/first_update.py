"""Intervene between AdamW steps one and two in the direct plume baseline."""
from copy import deepcopy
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
from jepa import HORIZON, JEPA, cost, readout, window


def update(model, optimizer, batch):
    x, actions, y = batch
    optimizer.zero_grad(set_to_none=True)
    loss = F.smooth_l1_loss(model.head(model(x, actions, True)).squeeze(1), y)
    loss.backward()
    norm = nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
    optimizer.step()
    return loss.item(), norm.item()


def donor(seed, head, batch):
    torch.manual_seed(seed)
    model = JEPA(16)
    if head != seed:
        torch.manual_seed(head)
        JEPA(16)  # Advance to the source head's position in the random stream.
    model.head = nn.Conv2d(16, 1, 1)
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=.001, foreach=False)
    update(model, optimizer, batch)
    return model, optimizer


def state(model, optimizer):
    result = {'value.'+name: value.clone() for name, value in model.state_dict().items()}
    for name, parameter in model.named_parameters():
        for key, value in optimizer.state.get(parameter, {}).items():
            result[key+'.'+name] = value.clone()
    return result


@torch.no_grad()
def assemble(donors, weights, moments, head):
    # Clone model and optimizer together to preserve parameter identity.
    model, optimizer = deepcopy(donors[head])
    values = dict(donors[weights][0].named_parameters())
    history, source = donors[moments]
    for name, parameter in model.named_parameters():
        if name.startswith(('context.', 'predictor.')):
            parameter.copy_(values[name])
            optimizer.state[parameter] = deepcopy(source.state[history.get_parameter(name)])
    return model, optimizer


def fit(data, calibration, settings, out):
    from tuldok_log import Logger, TrainingCost, WorkMeter

    cfg = json.loads(settings.read_bytes())
    out.mkdir(exist_ok=True)
    batch, steps = cfg['batch'], cfg['steps'] + 2
    with np.load(data) as archive:
        frames, actions = (torch.from_numpy(archive[k]).flatten(0, 1) for k in ('frames', 'actions'))
    draws = torch.randint(len(frames)*(frames.size(1)-HORIZON), (steps, batch),
                          generator=torch.Generator().manual_seed(cfg['stream']+1))
    meter = WorkMeter('plume-jepa', 'windows', batch_size=batch, precision='fp32', measured_steps=cfg['steps'],
                      training=TrainingCost('plume-objective-conv-v1', 'direct', cost(cfg), 3))
    snapshots = {}

    def capture(label, pair):
        snapshots.update({f'{label}.{k}': v for k, v in state(*pair).items()})

    with Logger(out) as logger:
        first = window(frames, actions, draws[0])
        sources = {s: donor(cfg['seed'], s, first) for s in cfg['donors']}
        for seed, pair in sources.items():
            capture(seed, pair)
        model, optimizer = assemble(sources, cfg['weights'], cfg['moments'], cfg['head'])
        capture('selected', (model, optimizer))
        loss, norm = update(model, optimizer, window(frames, actions, draws[1]))
        logger.log(2, loss=loss, grad=norm)
        capture('second', (model, optimizer))
        for step, indices in enumerate(draws[2:], 3):
            with meter.step() as timing:
                sample = window(frames, actions, indices)
                timing.compute(batch)
                loss, norm = update(model, optimizer, sample)
            logger.log(step, loss=loss, grad=norm)
    meter.publish()
    save_file(snapshots, out/'states.safetensors')
    model.requires_grad_(False).eval()
    probe = model.state_dict()
    with np.load(calibration) as panel:
        features, density = fields(model, panel, 'ordinary')
        probe['calibration'] = torch.from_numpy(panel['ids'])
    for name, target in [('density', density), ('magnitude', gradient(density))]:
        probe[name], probe[name+'_bias'] = readout(features, target)
    save_file(probe, out/'probe.safetensors')
    report = dict(config=cfg, steps=steps, computations=steps+1,
                  windows_sha256=sha256(draws.numpy().astype('<i8').tobytes()).hexdigest())
    (out/'fit.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    fit(*map(Path, sys.argv[1:]))
