"""Train a byte decoder. The same math loop runs directly or under the Tuldok project runner."""
import argparse
from contextlib import nullcontext
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import time

import numpy as np
from safetensors.torch import save_file
import torch
from torch.nn import functional as F

from model import Decoder, convention, cost

WARMUP = 2


class Packed:
    """Constant-memory shuffle of whole contexts. The update number is the stream cursor."""

    def __init__(self, path, cfg):
        if path.stat().st_size % 4:
            raise ValueError('Partial packed pair.')
        self.data = np.memmap(path, dtype='<u2', mode='r').reshape(-1, 2)
        self.seed, self.batch, self.length = cfg['seed'], cfg['batch'], cfg['context']
        self.blocks = len(self.data) // self.length
        if self.blocks < self.batch:
            raise ValueError('Need at least one full batch of packed byte pairs.')

    def offset(self, position):
        epoch, index = divmod(position, self.blocks)
        raw = hashlib.sha256(f'{self.seed}/{epoch}'.encode()).digest()
        stride = int.from_bytes(raw[:8], 'little') % self.blocks
        while math.gcd(stride, self.blocks) != 1:
            stride += 1
        start = int.from_bytes(raw[8:16], 'little')
        return ((index * stride + start) % self.blocks) * self.length

    def fetch(self, update, device):
        offsets = [self.offset(update * self.batch + i) for i in range(self.batch)]
        pairs = np.stack([self.data[i:i + self.length] for i in offsets])
        x, y = torch.from_numpy(pairs.astype(np.int64)).to(device).unbind(-1)
        return x, y, offsets


def configure(cfg):
    if cfg['device'] not in ('cpu', 'cuda') or cfg['precision'] not in ('fp32', 'bf16'):
        raise ValueError('Choose cpu or cuda and fp32 or bf16.')
    if cfg['device'] == 'cuda':
        if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
            raise ValueError('Choose one visible CUDA device.')
        if cfg['precision'] == 'bf16' and not torch.cuda.is_bf16_supported(including_emulation=False):
            raise ValueError('This study requires hardware BF16.')
    if not 0 <= cfg['window'] <= cfg['context'] or cfg['width'] % cfg['heads']:
        raise ValueError('Check attention window and head width.')
    torch.set_num_threads(cfg['threads'])
    torch.manual_seed(cfg['seed'])
    torch.use_deterministic_algorithms(True)


def compatibility(cfg, data):
    with data.open('rb') as stream:
        identity = hashlib.file_digest(stream, 'sha256')
    for name in ('train.py', 'model.py', 'corpus.py'):
        identity.update(Path(__file__).with_name(name).read_bytes())
    identity.update(json.dumps([cfg, torch.__version__], sort_keys=True).encode())
    return 'byte-decoder-v1/' + identity.hexdigest()


class Fit:
    def __init__(self, cfg, data, *, resume=None, output=None):
        configure(cfg)
        self.cfg = cfg
        self.device = cfg['device']
        self.key = compatibility(cfg, data)
        self.stream = Packed(data, cfg)
        self.total = WARMUP + cfg['steps']
        self.parent = None
        if resume:
            self.parent = self.restore(*resume, output, construct=True)
        else:
            self._construct()

    def _construct(self):
        cfg = self.cfg
        self.model = Decoder(cfg).to(self.device)
        self.optimizer = torch.optim.AdamW(self.model.parameters(), lr=cfg['lr'], betas=(0.9, 0.95),
                                           weight_decay=0.1, foreach=False, fused=False)
        self.schedule = torch.optim.lr_scheduler.CosineAnnealingLR(self.optimizer, self.total, eta_min=cfg['lr'] / 10)
        self.step = 0

    def update(self, measurement):
        x, y, offsets = self.stream.fetch(self.step, self.device)
        if measurement:
            measurement.compute(x.numel())
        self.optimizer.zero_grad(set_to_none=True)
        with torch.autocast(self.device, dtype=torch.bfloat16, enabled=self.cfg['precision'] == 'bf16'):
            logits = self.model(x)
            loss = F.cross_entropy(logits.flatten(0, 1), y.flatten())
        loss.backward()
        grad = torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0, error_if_nonfinite=True, foreach=False)
        lr = self.optimizer.param_groups[0]['lr']
        self.optimizer.step()
        self.schedule.step()
        self.step += 1
        return dict(step=self.step, offsets=offsets, loss=loss.item(), grad=grad.item(), lr=lr)

    def write(self, stream):
        # Only checkpoint after an optimizer step. BF16 uses no dynamic loss scaler.
        state = dict(step=self.step, model=self.model.state_dict(), optimizer=self.optimizer.state_dict(),
                     scheduler=self.schedule.state_dict(), key=self.key, rng=torch.get_rng_state())
        if self.device == 'cuda':
            state['cuda_rng'] = torch.cuda.get_rng_state()
        torch.save(state, stream)

    def restore(self, source, step, identity, output, *, construct=False):
        from tuldok_log import checkpoints

        start = time.perf_counter()
        parent = checkpoints.inspect_checkpoint(source, step)
        if not WARMUP <= step < self.total or parent.identity != identity:
            raise ValueError('Choose a matching checkpoint before the end of training.')
        construction = 0.0

        def prepare():
            nonlocal construction
            begin = time.perf_counter()
            self._construct()
            construction = time.perf_counter() - begin

        with checkpoints.open_checkpoint(source, step, identity=identity, compatibility=self.key,
                                         prepare=prepare if construct else None) as stream:
            state = torch.load(stream, weights_only=True, map_location='cpu')
        if state['key'] != self.key or state['step'] != step or state['scheduler']['last_epoch'] != step:
            raise ValueError('The saved training state does not match the requested update.')
        self.model.load_state_dict(state['model'])
        self.optimizer.load_state_dict(state['optimizer'])
        self.schedule.load_state_dict(state['scheduler'])
        self.step = step
        torch.set_rng_state(state['rng'])
        if self.device == 'cuda':
            torch.cuda.set_rng_state(state['cuda_rng'])
        confirmation = dict(parent_run=parent.run_id, parent_checkpoint=identity, restored_step=step,
                            restore_seconds=time.perf_counter() - start - construction)
        if construct:
            confirmation['construction_seconds'] = construction
        (output / 'continuation.json').write_text(json.dumps(confirmation))
        return parent


def train(cfg, data, out, *, bare=False, resume=None):
    if out.exists() and any(out.iterdir()):
        raise ValueError('Use a new directory for each attempt.')
    out.mkdir(exist_ok=True)
    if bare and resume:
        raise ValueError('Use the managed checkpoint reader to resume.')
    fit = Fit(cfg, data, resume=resume, output=out)
    begin = fit.step
    log = meter = writer = None
    variant = 'local' if cfg['window'] else 'full'
    stopping = nullcontext()
    if not bare:
        from tuldok_log import Logger, PhaseSchedule, TrainingCost, WorkMeter, checkpoints
        from tuldok_log.checkpoint_stop import CheckpointStop

        stopping = CheckpointStop()

        log = Logger(out, final_step=fit.total)
        first = max(begin, WARMUP)
        save = PhaseSchedule(cfg['save_every'], offset=first % cfg['save_every'], skip_last=True, keep_last=1)
        writer = checkpoints.CheckpointWriter(out, compatibility=fit.key, parent=fit.parent, keep_last=save.keep_last)
        meter = WorkMeter('python-bytes', 'tokens', batch_size=cfg['batch'], context_length=cfg['context'],
                          measured_steps=fit.total - first, schedule={'checkpoint': save},
                          precision=cfg['precision'], synchronize=torch.cuda.synchronize if fit.device == 'cuda' else None,
                          training=TrainingCost(convention(cfg), variant, cost(cfg), 0 if resume else WARMUP))
    saved = []
    with log or nullcontext(), (out / 'trace.jsonl').open('x') as trace, stopping as stop:
        while fit.step < fit.total:
            if fit.step == max(begin, WARMUP):
                start = time.perf_counter()
            with meter.step() if meter and fit.step >= WARMUP else nullcontext() as measurement:
                row = fit.update(measurement)
            print(json.dumps(row, allow_nan=False), file=trace, flush=True)
            if log:
                log.log(fit.step, loss=row['loss'], grad=row['grad'], lr=row['lr'])
            if stop is not None and first < fit.step < fit.total and stop.requested():
                item = writer.save(fit.step, fit.write, window=meter.stop_window(fit.step))
                log.checkpoint(fit.step, item.path, loss=row['loss'])
                stop.finish(item)
            if fit.step < fit.total and fit.step % cfg['save_every'] == 0:
                when = time.perf_counter()
                if writer:
                    prefix = meter.checkpoint_window() if fit.step > WARMUP else None
                    with meter.phase('checkpoint') if fit.step > WARMUP else nullcontext() as phase:
                        item = writer.save(fit.step, fit.write, window=prefix)
                        log.checkpoint(fit.step, item.path, loss=row['loss'])
                        size = item.size
                        if phase:
                            phase.retain_total(size)
                    # A request can arrive while the scheduled save is being written.
                    if fit.step > first and stop.requested():
                        stop.finish(item)
                else:
                    with (out / 'state.pt').open('wb') as stream:
                        fit.write(stream)
                        stream.flush()
                        os.fsync(stream.fileno())
                        size = stream.tell()
                saved.append(dict(step=fit.step, seconds=time.perf_counter() - when, size=size))
                print(f'Saved update {fit.step}', flush=True)
    elapsed = time.perf_counter() - start
    tokens = (fit.total - max(begin, WARMUP)) * cfg['batch'] * cfg['context']
    save_file(fit.model.state_dict(), str(out / 'model.safetensors'),
              metadata={'settings': json.dumps(cfg, sort_keys=True), 'compatibility': fit.key})
    report = dict(parameters=sum(p.numel() for p in fit.model.parameters()), estimated_flops_per_step=cost(cfg),
                  timed_tokens=tokens, seconds=elapsed, tokens_per_second=tokens / elapsed, snapshots=saved,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, start_step=begin,
                  window=meter.publish() if meter else None)
    (out / 'fit.json').write_text(json.dumps(report, allow_nan=False, indent=2))
    print(json.dumps(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('settings', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--bare', action='store_true')
    parser.add_argument('--resume-from', type=Path)
    parser.add_argument('--step', type=int)
    parser.add_argument('--identity')
    args = parser.parse_args()
    selected = args.resume_from, args.step, args.identity
    if any(x is not None for x in selected) and None in selected:
        parser.error('Specify the source, step and identity together.')
    train(json.loads(args.settings.read_bytes()), args.data, args.output, bare=args.bare,
          resume=selected if args.resume_from else None)


if __name__ == '__main__':
    main()
