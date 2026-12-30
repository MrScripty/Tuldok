"""Predict future plume features, then fit a linear readout with frozen weights."""
from contextlib import nullcontext
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import save_file
import torch
from torch import nn
from torch.nn import functional as F

from simulate import FORK, SIZE

HORIZON = 8
WARMUP = 2
CONVENTION = 'plume-jepa-conv-v1'


def cost(cfg):
    """Dense MACs at each grid cell. Two FLOPs per MAC, backward costs two forwards."""
    width = cfg['width']
    encoder = 9 * width + width * width
    predictor = 9 * (width + 2 * HORIZON) * width + 9 * width * width
    if cfg.get('objective') == 'direct':
        return 2 * SIZE**2 * cfg['batch'] * 3 * (encoder + predictor + width)
    return 2 * SIZE**2 * cfg['batch'] * (4 * encoder + 3 * predictor)


def spatial(inputs, outputs):
    return nn.Conv2d(inputs, outputs, 3, padding=1, padding_mode='circular')


def normalize(features):
    return F.layer_norm(features.movedim(1, -1), (features.size(1),)).movedim(-1, 1)


def teacher_kernel(weight, view):
    """Project the teacher at read time, leaving the EMA and student untouched."""
    if view == 'radial':
        return torch.stack([weight.rot90(k, (-2, -1)) for k in range(4)]).mean(0)
    if view == 'center':
        projected = torch.zeros_like(weight)
        projected[..., 1, 1] = weight.sum((-2, -1))
        return projected
    raise ValueError('Unknown teacher projection')


class JEPA(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.context = nn.Sequential(spatial(1, width), nn.GELU(), nn.Conv2d(width, width, 1))
        self.target = deepcopy(self.context).requires_grad_(False)
        self.predictor = nn.Sequential(spatial(width + 2 * HORIZON, width), nn.GELU(), spatial(width, width))

    def start_teacher(self, seed):
        """Replace only the frozen CPU target with a fresh encoder draw before training."""
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(seed)
            self.target.load_state_dict(JEPA(self.context[0].out_channels).context.state_dict())

    def forward(self, frame, actions, conditioned):
        code = normalize(self.context(frame[:, None]))
        commands = actions.movedim(-1, 2).flatten(1, 2) * 4
        if not conditioned:
            commands = torch.zeros_like(commands)
        return normalize(code + self.predictor(torch.cat((code, commands), dim=1)))

    @torch.no_grad()
    def encode_target(self, future, view='patch'):
        if view == 'patch':
            return normalize(self.target(future[:, None]))
        first, activation, last = self.target
        padded = F.pad(future[:, None], (1, 1, 1, 1), mode='circular')
        hidden = F.conv2d(padded, teacher_kernel(first.weight, view), first.bias)
        return normalize(last(activation(hidden)))

    @torch.no_grad()
    def update_target(self):
        for target, current in zip(self.target.parameters(), self.context.parameters(), strict=True):
            target.lerp_(current, 0.01)


def window(frames, actions, indices):
    """One frame and exactly the intervening commands, with no cross-trajectory windows."""
    count = frames.size(1) - HORIZON
    trajectory, start = indices // count, indices % count
    times = start[:, None] + torch.arange(HORIZON)
    return frames[trajectory, start], actions[trajectory[:, None], times], frames[trajectory, start + HORIZON]


def readout(features, frames):
    """Ridge regression with an unpenalized intercept on frozen training features."""
    x = features.movedim(1, -1).reshape(-1, features.size(1)).double()
    y = frames.flatten().double()
    xm, ym = x.mean(0), y.mean()
    x = x - xm
    weights = torch.linalg.solve(x.T @ x + 0.01 * torch.eye(x.size(1), dtype=x.dtype), x.T @ (y - ym))
    return weights, ym - xm @ weights


def sampled_batches(cfg, size):
    """W48 changes only the order of complete batches shared by both objectives."""
    generator = torch.Generator().manual_seed(cfg['stream'] + 1)
    batches = [torch.randint(size, (cfg['batch'],), generator=generator)
               for _ in range(cfg['steps'] + WARMUP)]
    common = cfg['paired_steps']
    if not 0 < common <= len(batches) or cfg['order'] not in ('original', 'reverse'):
        raise ValueError('Invalid shared batch count or order')
    if cfg['order'] == 'reverse':
        batches[:common] = reversed(batches[:common])
    return batches


def initialize(cfg):
    """Use intact initial layers and default to a frozen copy of the initial encoder."""
    torch.manual_seed(cfg.get('encoder_seed', cfg['seed']))
    model = JEPA(cfg['width'])
    if 'predictor_seed' in cfg:
        # A standalone predictor would consume the wrong part of the random stream.
        torch.manual_seed(cfg['predictor_seed'])
        model.predictor = JEPA(cfg['width']).predictor
    if 'teacher_seed' in cfg:
        model.start_teacher(cfg['teacher_seed'])
    return model


def train_backbone(data, cfg, out, *, observe=None):
    from tuldok_log import Logger, TrainingCost, WorkMeter

    batch, steps = cfg['batch'], cfg['steps']
    generator = torch.Generator().manual_seed(cfg['seed'] + 1)
    model = initialize(cfg)
    initial = hashlib.sha256(nn.utils.parameters_to_vector(model.parameters()).detach().numpy().tobytes())
    direct = cfg.get('objective') == 'direct'
    if direct:
        model.head = nn.Conv2d(cfg['width'], 1, 1)
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=0.001, foreach=False)
    with np.load(data) as archive:
        key = {'ordinary': 'frames', 'narrow': 'narrow'}[cfg.get('training_width', 'ordinary')]
        frames, actions = (torch.from_numpy(archive[k]).flatten(0, 1) for k in (key, 'actions'))
    variant = cfg.get('objective', 'action' if cfg['conditioned'] else 'blind')
    convention = 'plume-objective-conv-v1' if 'objective' in cfg else CONVENTION
    meter = WorkMeter('plume-jepa', 'windows', batch_size=batch, precision='fp32', measured_steps=steps,
                      training=TrainingCost(convention, variant, cost(cfg), WARMUP))
    size = len(frames) * (frames.size(1) - HORIZON)
    batches = sampled_batches(cfg, size) if 'stream' in cfg else None
    stream = hashlib.sha256()
    prefix = None
    if observe is not None:
        observe(0, model)
    with Logger(out) as logger:
        for step in range(1, steps + WARMUP + 1):
            with meter.step() if step > WARMUP else nullcontext() as timing:
                indices = (batches[step - 1] if batches is not None else
                           torch.randint(size, (batch,), generator=generator))
                frame, commands, future = window(frames, actions, indices)
                if timing:
                    timing.compute(batch)
                optimizer.zero_grad(set_to_none=True)
                prediction = model(frame, commands, cfg['conditioned'])
                if direct:
                    prediction = model.head(prediction).squeeze(1)
                    target = future
                else:
                    view = variant if variant in ('radial', 'center') else 'patch'
                    target = model.encode_target(future, view)
                loss = F.smooth_l1_loss(prediction, target)
                loss.backward()
                norm = nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
                optimizer.step()
                if not direct:
                    model.update_target()
            stream.update(indices.numpy().astype('<i8', copy=False).tobytes())
            if step == cfg.get('paired_steps'):
                prefix = stream.hexdigest()
            logger.log(step, loss=loss.item(), grad=norm.item())
            if observe is not None:
                observe(step, model)
    meter.publish()
    model.requires_grad_(False).eval()
    report = dict(windows_sha256=stream.hexdigest(), steps=steps + WARMUP,
                  flops_per_step=cost(cfg), last_loss=loss.item(), config=cfg)
    if 'objective' in cfg:
        report.update(initial_sha256=initial.hexdigest(), prefix_sha256=prefix)
    if batches is not None:
        encoded = sorted(b.numpy().astype('<i8', copy=False).tobytes() for b in batches)
        report['sorted_batches_sha256'] = hashlib.sha256(b''.join(encoded)).hexdigest()
    return model, frames, report


def train(data, settings, out):
    cfg = json.loads(settings.read_bytes())
    model, frames, report = train_backbone(data, cfg, out)
    # At the fork each family has a single shared state. Use each once.
    calibration = frames[::2, FORK]
    features = model.encode_target(calibration)
    weights, bias = readout(features, calibration)
    spread = features.std(dim=(0, 2, 3)).mean().item()
    save_file(dict(**model.state_dict(), readout=weights, bias=bias,
                   conditioned=torch.tensor(cfg['conditioned'])), out / 'model.safetensors')
    report['target_std'] = spread
    (out / 'fit.json').write_text(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    destination = Path(sys.argv[3])
    destination.mkdir(exist_ok=True)
    train(Path(sys.argv[1]), Path(sys.argv[2]), destination)
