"""Train a trusted local module. Keep the exact model, optimizer, step and random streams."""
import argparse
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import random
import resource
import time

import numpy as np
from safetensors.torch import load_file, save_file
import torch

from common import family, fingerprint, seed, write


class Fit:
    def __init__(self, cfg, base):
        self.task = family(cfg['module'])
        seed(cfg['seed'])
        self.cfg, self.step = cfg, 0
        self.net = self.task.model(cfg, base)
        self.params = [p for p in self.net.parameters() if p.requires_grad]
        self.optimizer = (self.task.optimizer(self.net, cfg) if hasattr(self.task, 'optimizer')
                          else torch.optim.AdamW(self.params, lr=cfg['lr'], foreach=False))
        self.draws = torch.Generator().manual_seed(cfg['seed'] + 1000)
        self.parent = fingerprint(load_file(base)) if base else None
        key = hashlib.sha256(json.dumps([cfg, self.parent, torch.__version__, np.__version__], sort_keys=True).encode())
        for name in ['common.py', 'train.py', cfg['module'] + '.py']:
            key.update(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).digest())
        self.key = 'model-families-v1/' + key.hexdigest()
        self.start = self.frozen()

    def frozen(self):
        return fingerprint({k: p for k, p in self.net.named_parameters() if not p.requires_grad})

    def update(self):
        self.optimizer.zero_grad(set_to_none=True)
        loss = self.task.loss(self.net, self.cfg, self.draws)
        if loss.ndim or not torch.isfinite(loss):
            raise ValueError('Return a finite scalar loss.')
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(self.params, 1, foreach=False, error_if_nonfinite=True)
        self.optimizer.step()
        self.step += 1
        return dict(step=self.step, loss=loss.item(), grad=norm.item(),
                    draws=hashlib.sha256(self.draws.get_state().numpy().tobytes()).hexdigest())

    def save(self, stream):
        np_rng = list(np.random.get_state())
        np_rng[1] = np_rng[1].tolist()
        torch.save(dict(model=self.net.state_dict(), optimizer=self.optimizer.state_dict(), step=self.step,
                        key=self.key, draws=self.draws.get_state(), torch=torch.get_rng_state(),
                        python=random.getstate(), numpy=np_rng), stream)

    def restore(self, source, step, identity):
        from tuldok_log import checkpoints
        parent = checkpoints.inspect_checkpoint(source, step)
        if parent.identity != identity or not 0 < step < self.cfg['steps']:
            raise ValueError('Choose a verified checkpoint before the final update.')
        with checkpoints.open_checkpoint(source, step, identity=identity, compatibility=self.key) as f:
            state = torch.load(f, map_location='cpu', weights_only=True)
        if state['key'] != self.key or state['step'] != step:
            raise ValueError('Incompatible trainer state or update.')
        self.net.load_state_dict(state['model'])
        self.optimizer.load_state_dict(state['optimizer'])
        self.draws.set_state(state['draws'])
        torch.set_rng_state(state['torch'])
        random.setstate(state['python'])
        np.random.set_state(tuple(state['numpy']))
        self.step = step
        return parent


def train(cfg, out, base=None, *, bare=False, resume=None):
    if bare and resume:
        raise ValueError('Select a managed checkpoint to continue.')
    if out.exists() and any(out.iterdir()):
        raise ValueError('Choose an empty output directory.')
    out.mkdir(exist_ok=True)
    fit = Fit(cfg, base)
    logger = writer = meter = None
    stopping_context = nullcontext()
    if not bare:
        from tuldok_log import Logger, WorkMeter, checkpoints

        from tuldok_log.checkpoint_stop import CheckpointStop

        parent = fit.restore(*resume) if resume else None
        if parent:
            write(out / 'continuation.json', dict(parent_run=parent.run_id, parent_checkpoint=parent.identity,
                                                   restored_step=fit.step))
        stopping_context = CheckpointStop()
        logger = Logger(out)
        writer = checkpoints.CheckpointWriter(out, compatibility=fit.key, parent=parent)
        meter = WorkMeter(cfg['task'], cfg['unit'], batch_size=cfg['batch'], precision='fp32')
    first = fit.step
    start = time.perf_counter()
    with logger or nullcontext(), (out / 'trace.jsonl').open('x') as log, stopping_context as stop:
        while fit.step < cfg['steps']:
            with meter.step() if meter else nullcontext() as measurement:
                if measurement:
                    measurement.compute(cfg['batch'])
                row = fit.update()
            print(json.dumps(row, allow_nan=False), file=log, flush=True)
            if logger:
                logger.log(fit.step, loss=row['loss'], grad=row['grad'])
            stopping = stop is not None and fit.step < cfg['steps'] and stop.requested()
            if stopping or fit.step == cfg['steps']//2:
                if writer:
                    cp = writer.save(fit.step, fit.save)
                    logger.checkpoint(fit.step, cp.path, loss=row['loss'])
                    if stopping:
                        stop.finish(cp)
                else:
                    with (out / 'state.pt').open('xb') as f:
                        fit.save(f)
    seconds = time.perf_counter()-start
    if fit.frozen() != fit.start or any(not torch.isfinite(t).all() for t in fit.net.state_dict().values()):
        raise ValueError('Frozen parameters changed or model is non-finite.')
    state = fit.net.state_dict()
    save_file(state, str(out / 'model.safetensors'), metadata=dict(settings=json.dumps(cfg, sort_keys=True)))
    write(out / 'fit.json', dict(seconds=seconds, updates=fit.step-first, parent=fit.parent,
                                 trainable=sum(p.numel() for p in fit.params), bytes=sum(t.nbytes for t in state.values()),
                                 weights=fingerprint(state), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                                 work=meter.publish() if meter else None))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('settings', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--bare', action='store_true')
    parser.add_argument('--resume-from', type=Path)
    parser.add_argument('--step', type=int)
    parser.add_argument('--identity')
    args = parser.parse_args()
    selection = args.resume_from, args.step, args.identity
    if any(x is not None for x in selection) and None in selection:
        parser.error('Provide --resume-from, --step and --identity together.')
    train(json.loads(args.settings.read_bytes()), args.out, args.base, bare=args.bare,
          resume=selection if args.resume_from else None)
