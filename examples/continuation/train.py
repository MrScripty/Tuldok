"""A small CPU regression fit that can resume in the middle of a gradient accumulation cycle."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import time

import torch

from tuldok_log import Logger, checkpoints
from tuldok_log.checkpoint_stop import CheckpointStop

STEPS = 24
ACCUMULATE = 3
SAVE_EVERY = 8
BATCH = 4


class Fit:
    def __init__(self, seed):
        # The source defines the architecture, optimizer, synthetic data and training schedule.
        source = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        self.key = f'regression-v1/{source}/{torch.__version__}/cpu/{seed}'
        torch.manual_seed(seed)
        self.inputs = torch.randn(40, 8, generator=torch.Generator().manual_seed(seed))
        self.targets = self.inputs.square().mean(1)
        self.sampler = torch.Generator().manual_seed(seed + 1)
        self.order = torch.randperm(len(self.inputs), generator=self.sampler)
        self.cursor = self.step = self.updates = 0
        self.model = torch.nn.Sequential(torch.nn.Linear(8, 16), torch.nn.Tanh(), torch.nn.Dropout(0.2),
                                         torch.nn.Linear(16, 1))
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=0.01)
        self.scheduler = torch.optim.lr_scheduler.StepLR(self.optimizer, step_size=2, gamma=0.8)
        self.scaler = torch.amp.GradScaler('cpu', init_scale=8, growth_interval=2)
        self.parent = None

    def save(self, writer):
        state = dict(step=self.step, updates=self.updates, model=self.model.state_dict(),
                     optimizer=self.optimizer.state_dict(), scheduler=self.scheduler.state_dict(),
                     scaler=self.scaler.state_dict(), rng=torch.get_rng_state(), sampler=self.sampler.get_state(),
                     order=self.order, cursor=self.cursor, gradients=[p.grad for p in self.model.parameters()])
        return writer.save(self.step, lambda f: torch.save(state, f))

    def restore(self, source, step, identity):
        started = time.perf_counter()
        selected = checkpoints.inspect_checkpoint(source, step)
        if selected.identity != identity:
            raise checkpoints.CheckpointError('The requested checkpoint identity changed.')
        with checkpoints.open_checkpoint(source, step, identity=identity, compatibility=self.key) as stream:
            state = torch.load(stream, map_location='cpu', weights_only=True)
        if state['step'] != step or state['updates'] != step // ACCUMULATE:
            raise ValueError('The training clocks disagree with the selected checkpoint.')
        self.model.load_state_dict(state['model'])
        self.optimizer.load_state_dict(state['optimizer'])
        self.scheduler.load_state_dict(state['scheduler'])
        self.scaler.load_state_dict(state['scaler'])
        self.step, self.updates = step, state['updates']
        self.order, self.cursor = state['order'], state['cursor']
        self.sampler.set_state(state['sampler'])
        for param, grad in zip(self.model.parameters(), state['gradients'], strict=True):
            if (grad is None) != (step % ACCUMULATE == 0):
                raise ValueError('The saved gradients disagree with the accumulation position.')
            param.grad = grad
        # Restore dropout's RNG last, after all initialization that might draw random numbers.
        torch.set_rng_state(state['rng'])
        self.parent = selected
        return dict(parent_checkpoint=selected.identity, parent_run=selected.run_id, restored_step=step,
                    restore_seconds=time.perf_counter() - started)

    def advance(self):
        if self.cursor == len(self.inputs):
            self.order = torch.randperm(len(self.inputs), generator=self.sampler)
            self.cursor = 0
        indices = self.order[self.cursor:self.cursor + BATCH]
        self.cursor += BATCH
        with torch.autocast('cpu', dtype=torch.bfloat16):
            predictions = self.model(self.inputs[indices]).flatten()
            loss = torch.nn.functional.mse_loss(predictions, self.targets[indices])
        self.scaler.scale(loss / ACCUMULATE).backward()
        self.step += 1
        if self.step % ACCUMULATE == 0:
            self.scaler.step(self.optimizer)
            self.scaler.update()
            self.scheduler.step()
            self.optimizer.zero_grad(set_to_none=True)
            self.updates += 1
        # Small, exact per-step comparison evidence for this example.
        weights = torch.nn.utils.parameters_to_vector(self.model.parameters()).detach()
        checksum = hashlib.sha256(struct.pack(f'<{weights.numel()}f', *weights.tolist())).hexdigest()
        return dict(step=self.step, samples=indices.tolist(), loss=loss.item(), updates=self.updates,
                    scale=self.scaler.get_scale(), lr=self.scheduler.get_last_lr()[0], weights=checksum)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--seed', type=int, default=7)
    parser.add_argument('--resume-from', type=Path)
    parser.add_argument('--step', type=int)
    parser.add_argument('--identity')
    parser.add_argument('--stop-after', type=int, choices=range(SAVE_EVERY, STEPS + 1, SAVE_EVERY), default=STEPS)
    args = parser.parse_args()
    selection = (args.resume_from, args.step, args.identity)
    if any(value is not None for value in selection) and not all(value is not None for value in selection):
        parser.error('To resume supply --resume-from, --step and --identity together.')
    if args.output.exists() and any(args.output.iterdir()):
        parser.error('Choose a fresh output directory for each attempt.')
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    fit = Fit(args.seed)
    report = None
    if args.resume_from is not None:
        if args.step >= args.stop_after:
            parser.error('The resume step must precede --stop-after.')
        try:
            report = fit.restore(*selection)
        except (ValueError, OSError, KeyError, RuntimeError) as exc:
            parser.error(f'Cannot resume the selected checkpoint. {exc}')
    args.output.mkdir(exist_ok=True)
    if report:
        with (args.output / 'continuation.json').open('x') as handle:
            json.dump(report, handle, allow_nan=False)
    writer = checkpoints.CheckpointWriter(args.output, compatibility=fit.key, parent=fit.parent, keep_last=2)
    with (Logger(args.output) as log, (args.output / 'trace.jsonl').open('x') as trace,
          CheckpointStop() as stop):
        while fit.step < args.stop_after:
            row = fit.advance()
            print(json.dumps(row, allow_nan=False), file=trace, flush=True)
            log.log(fit.step, loss=row['loss'], lr=row['lr'], updates=fit.updates)
            stopping = fit.step < args.stop_after and stop.requested()
            if stopping or fit.step % SAVE_EVERY == 0:
                item = fit.save(writer)
                log.checkpoint(fit.step, item.path, loss=row['loss'])
                print(f'Saved step {fit.step} with identity {item.identity}', flush=True)
                if fit.step < args.stop_after and stop.requested():
                    stop.finish(item)


if __name__ == '__main__':
    main()
