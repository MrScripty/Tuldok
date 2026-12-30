"""Run one short feasibility trial beside a copy of the prepared decoder code."""
import argparse
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path

import torch

from model import convention, cost
from train import Fit, WARMUP
from tuldok_log import MemoryMeter, TrainingCost, WorkMeter


def sample_update(fit, meter=None):
    """Observe one update. A supplied meter leaves publication to the caller."""
    model, optimizer = fit.model, fit.optimizer
    with nullcontext(meter) if meter is not None else MemoryMeter(model, optimizer) as memory:
        def mlp(module, args, output):
            memory.sample('mlp', activations=output)

        def logits(module, args, output):
            memory.sample('logits', inputs=args, activations=output)

        def backward(optimizer, args, kwargs):
            memory.sample('backward')

        with (model.blocks[-1].mlp[1].register_forward_hook(mlp),
              model.register_forward_hook(logits),
              optimizer.register_step_pre_hook(backward)):
            row = fit.update(None)
        memory.sample('update')
    return row


def pilot(cfg, case):
    if cfg.get('recompute_blocks') or cfg['window'] or cfg['precision'] != 'bf16':
        raise ValueError('Use the full attention BF16 recipe without recomputation.')
    if cfg['batch'] % 2 or cfg['context'] % 2:
        raise ValueError('Choose an even batch and context.')
    cfg = dict(cfg, steps=16)
    if case in ('small', 'short', 'fp32'):
        cfg['batch'] //= 2
        cfg['steps'] *= 2
    if case == 'short':
        cfg['context'] //= 2
        cfg['steps'] *= 2
    if case == 'fp32':
        cfg['precision'] = 'fp32'

    fit = Fit(cfg, Path('train.bin'))
    trace = [fit.update(None) for _ in range(WARMUP - 1)]
    trace.append(fit.update(None) if case == 'control' else sample_update(fit))
    work = WorkMeter('decoder-pilot', 'tokens', batch_size=cfg['batch'], context_length=cfg['context'],
                     precision=cfg['precision'], measured_steps=cfg['steps'],
                     training=TrainingCost(convention(cfg), 'full', cost(cfg), WARMUP),
                     synchronize=torch.cuda.synchronize if fit.device == 'cuda' else None)
    while fit.step < fit.total:
        with work.step() as measurement:
            trace.append(fit.update(measurement))
    work.publish()
    weights = hashlib.sha256()
    for parameter in fit.model.parameters():
        weights.update(parameter.detach().cpu().numpy())
    return dict(settings=cfg, compatibility=fit.key, trace=trace, weights_sha256=weights.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--case', choices=('short', 'small', 'fp32', 'study', 'control'), required=True)
    parser.add_argument('--device', choices=('cpu', 'cuda'), required=True)
    args = parser.parse_args()
    settings = json.loads(Path('decoder.json').read_bytes())['run']['settings']
    if settings['device'] != args.device:
        parser.error('Requested device differs from the prepared recipe.')
    result = pilot(settings, args.case)
    (args.output / 'pilot.json').write_text(json.dumps(result, allow_nan=False))
