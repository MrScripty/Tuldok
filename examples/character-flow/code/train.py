"""One GPU or CPU. Train the raw velocity model and track a separate EMA for inference."""
import argparse
from contextlib import nullcontext
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import resource
import time

import numpy as np
from safetensors.torch import save_file
import torch
from torch.nn import functional as F

from flow import Flow, bridge, cost

WARMUP = 2


def compatibility(data, cfg):
    with data.open('rb') as f:
        h = hashlib.file_digest(f, 'sha256')
    for name in ('flow.py', 'train.py'):
        h.update(Path(__file__).with_name(name).read_bytes())
    h.update(json.dumps([cfg, torch.__version__], sort_keys=True).encode())
    return 'kmnist-flow-v1/' + h.hexdigest()


def configure(cfg):
    if cfg['device'] == 'cuda':
        if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
            raise ValueError('Choose exactly one available CUDA device.')
        if not torch.cuda.is_bf16_supported(including_emulation=False):
            raise ValueError('Native BF16 is required by the CUDA profile.')
    elif cfg['device'] != 'cpu':
        raise ValueError('Choose cpu or cuda.')
    if cfg['precision'] != ('bf16' if cfg['device'] == 'cuda' else 'fp32'):
        raise ValueError('The study uses CPU FP32 or CUDA BF16.')
    if not 0 < cfg['decay'] < 1 or type(cfg['gated']) is not bool or cfg['save_every'] < WARMUP:
        raise ValueError('Check EMA decay, conditioning flag and checkpoint interval.')
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(cfg['seed'])


class Fit:
    def __init__(self, data, cfg):
        configure(cfg)
        self.cfg, self.step = cfg, 0
        self.total = WARMUP + cfg['steps']
        self.key = compatibility(data, cfg)
        self.device = cfg['device']
        with np.load(data, allow_pickle=False) as records:
            self.images = torch.from_numpy(records['images']).flatten(1).to(self.device)
            self.labels = torch.from_numpy(records['labels']).long().to(self.device)
        self.rng = torch.Generator(device=self.device).manual_seed(cfg['seed'] + 1)
        self.model = Flow(cfg['width'], cfg['depth'], cfg['gated']).to(self.device)
        self.ema = deepcopy(self.model).requires_grad_(False).eval()
        self.opt = torch.optim.AdamW(self.model.parameters(), lr=cfg['lr'], foreach=False, fused=False)
        self.scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(self.opt, self.total, eta_min=cfg['lr'] / 10)

    def update(self, meter):
        n = self.cfg['batch']
        idx = torch.randint(len(self.images), (n,), generator=self.rng, device=self.device)
        x = self.images[idx].float() / 127.5 - 1
        labels = self.labels[idx]
        noise = torch.randn(x.shape, generator=self.rng, device=self.device)
        t = torch.rand(n, generator=self.rng, device=self.device)
        xt, target = bridge(noise, x, t)
        if meter:
            meter.compute(n)
        self.opt.zero_grad(set_to_none=True)
        with torch.autocast(self.device, dtype=torch.bfloat16, enabled=self.cfg['precision'] == 'bf16'):
            loss = F.mse_loss(self.model(xt, t, labels), target)
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0, error_if_nonfinite=True, foreach=False)
        lr = self.opt.param_groups[0]['lr']
        self.opt.step()
        self.scheduler.step()
        with torch.no_grad():
            for avg, current in zip(self.ema.parameters(), self.model.parameters(), strict=True):
                avg.lerp_(current, 1 - self.cfg['decay'])
        self.step += 1
        return dict(step=self.step, loss=loss.item(), lr=lr, grad=norm.item(),
                    batch=hashlib.sha256(idx.cpu().numpy().astype('<i8', copy=False).tobytes()).hexdigest())

    def write(self, stream):
        state = dict(key=self.key, step=self.step, raw=self.model.state_dict(), ema=self.ema.state_dict(),
                     optimizer=self.opt.state_dict(), schedule=self.scheduler.state_dict(), draws=self.rng.get_state(),
                     cpu=torch.get_rng_state())
        if self.device == 'cuda':
            state['cuda'] = torch.cuda.get_rng_state()
        torch.save(state, stream)

    def restore(self, source, step, identity, out):
        from tuldok_log import checkpoints

        start = time.perf_counter()
        item = checkpoints.inspect_checkpoint(source, step)
        if item.identity != identity or not WARMUP <= step < self.total:
            raise ValueError('Select a matching checkpoint before training ends.')
        with checkpoints.open_checkpoint(source, step, identity=identity, compatibility=self.key) as f:
            state = torch.load(f, weights_only=True, map_location='cpu')
        if state['step'] != step or state['key'] != self.key or state['schedule']['last_epoch'] != step:
            raise ValueError('Incompatible training state or step.')
        self.model.load_state_dict(state['raw'])
        self.ema.load_state_dict(state['ema'])
        self.opt.load_state_dict(state['optimizer'])
        self.scheduler.load_state_dict(state['schedule'])
        self.rng.set_state(state['draws'])
        torch.set_rng_state(state['cpu'])
        if self.device == 'cuda':
            torch.cuda.set_rng_state(state['cuda'])
        self.step = step
        receipt = dict(parent_run=item.run_id, parent_checkpoint=item.identity, restored_step=step,
                       restore_seconds=time.perf_counter() - start)
        (out / 'continuation.json').write_text(json.dumps(receipt))
        return item


def train(data, cfg, out, *, bare=False, resume=None):
    if bare and resume:
        raise ValueError('Use managed execution for continuation.')
    if out.exists() and any(out.iterdir()):
        raise ValueError('Choose a new output directory.')
    out.mkdir(exist_ok=True)
    fit = Fit(data, cfg)
    logger = writer = meter = None
    stopping = nullcontext()
    if not bare:
        from tuldok_log import Logger, PhaseSchedule, TrainingCost, WorkMeter, checkpoints
        from tuldok_log.checkpoint_stop import CheckpointStop

        stopping = CheckpointStop()

        parent = fit.restore(*resume, out) if resume else None
        first = max(fit.step, WARMUP)
        save = PhaseSchedule(cfg['save_every'], offset=first % cfg['save_every'], skip_last=True, keep_last=2)
        writer = checkpoints.CheckpointWriter(out, compatibility=fit.key, parent=parent, keep_last=save.keep_last)
        logger = Logger(out, final_step=fit.total)
        estimate = TrainingCost('flow-dense-v1', 'gate' if cfg['gated'] else 'add', cost(cfg), 0 if resume else WARMUP)
        meter = WorkMeter('kmnist-flow', 'images', batch_size=cfg['batch'], precision=cfg['precision'],
                          measured_steps=fit.total - first, schedule={'checkpoint': save},
                          synchronize=torch.cuda.synchronize if fit.device == 'cuda' else None, training=estimate)
    else:
        first = WARMUP
    metrics = out / 'training/metrics.jsonl'
    warmup_bytes = 0
    snapshots = []
    with logger or nullcontext(), (out / 'trace.jsonl').open('x') as trace, stopping as stop:
        while fit.step < fit.total:
            if fit.step == first:
                if logger and not resume:
                    warmup_bytes = trace.tell() + metrics.stat().st_size
                start = time.perf_counter()
            with meter.step() if meter and fit.step >= first else nullcontext() as measurement:
                row = fit.update(measurement)
            print(json.dumps(row, allow_nan=False), file=trace, flush=True)
            if logger:
                logger.log(fit.step, loss=row['loss'], grad=row['grad'], lr=row['lr'])
            if stop is not None and first < fit.step < fit.total and stop.requested():
                item = writer.save(fit.step, fit.write, window=meter.stop_window(fit.step))
                logger.checkpoint(fit.step, item.path, loss=row['loss'])
                stop.finish(item)
            if fit.step % cfg['save_every'] == 0 and fit.step < fit.total:
                when = time.perf_counter()
                if writer:
                    prefix = meter.checkpoint_window() if fit.step > first else None
                    with meter.phase('checkpoint') if prefix else nullcontext() as phase:
                        item = writer.save(fit.step, fit.write, window=prefix)
                        logger.checkpoint(fit.step, item.path, loss=row['loss'])
                        size = item.size
                        # A warmup save still on disk is outside this measurement.
                        previous = snapshots[-1] if snapshots else None
                        if phase and (not previous or previous['update'] > first):
                            phase.retain_total(size + (previous['bytes'] if previous else 0))
                    # A request can arrive while the scheduled save is being written.
                    if fit.step > first and stop.requested():
                        stop.finish(item)
                else:
                    with (out / 'state.pt').open('wb') as f:
                        fit.write(f)
                        f.flush()
                        os.fsync(f.fileno())
                        size = f.tell()
                snapshots.append(dict(update=fit.step, seconds=time.perf_counter() - when, bytes=size))
                print('Saved update', fit.step, flush=True)
    seconds = time.perf_counter() - start
    for name, model in [('raw', fit.model), ('ema', fit.ema)]:
        meta = dict(kind=name, config=json.dumps(cfg, sort_keys=True), step=str(fit.step), compatibility=fit.key)
        save_file(model.state_dict(), str(out / (name + '.safetensors')), metadata=meta)
    window = None
    if meter:
        growth = (out / 'trace.jsonl').stat().st_size + metrics.stat().st_size - warmup_bytes
        window = meter.publish(step_output_bytes=growth)
    report = dict(parameters=sum(p.numel() for p in fit.model.parameters()), seconds=seconds, snapshots=snapshots,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, flops_per_step=cost(cfg),
                  timed_images=(fit.total - first) * cfg['batch'], window=window)
    (out / 'fit.json').write_text(json.dumps(report, allow_nan=False, indent=2))
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('settings', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--bare', action='store_true')
    parser.add_argument('--resume-from', type=Path)
    parser.add_argument('--step', type=int)
    parser.add_argument('--identity')
    args = parser.parse_args()
    selection = args.resume_from, args.step, args.identity
    if any(x is not None for x in selection) and None in selection:
        parser.error('Provide --resume-from, --step and --identity together.')
    train(args.data, json.loads(args.settings.read_bytes()), args.out, bare=args.bare,
          resume=selection if args.resume_from else None)
