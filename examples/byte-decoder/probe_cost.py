"""Time the decoder pilot's four memory snapshots at identical training states."""
import argparse
import json
from pathlib import Path
from time import perf_counter_ns, thread_time_ns

import torch

from pilot import sample_update
from train import Fit, WARMUP as FIT_WARMUP
from tuldok_log import MemoryMeter

WARMUP = 6
PAIRS = 50


class TimedMemory(MemoryMeter):
    """Measure host calls without adding synchronization between training phases."""
    def __init__(self, model, optimizer):
        super().__init__(model, optimizer)
        self.phases = {}

    def _time(self, phase, read, *args, **kwargs):
        start = perf_counter_ns()
        thread = thread_time_ns()
        result = read(*args, **kwargs)
        cpu = thread_time_ns() - thread
        self.phases[phase] = dict(wall_ns=perf_counter_ns() - start, thread_ns=cpu)
        return result

    def sample(self, phase, **kwargs):
        self._time(phase, super().sample, phase, **kwargs)

    def measure_summary(self):
        # Publication after timing calls summary again. Do not time that read.
        self._time('summary', self.summary)


def check_state(control, observed):
    if control.schedule.state_dict() != observed.schedule.state_dict():
        raise ValueError('Learning rate schedules diverged.')
    for a, b in zip(control.model.parameters(), observed.model.parameters(), strict=True):
        if not torch.equal(a, b) or not torch.equal(a.grad, b.grad):
            raise ValueError('Weights or gradients diverged.')
        first, second = control.optimizer.state[a], observed.optimizer.state[b]
        if first.keys() != second.keys() or any(not torch.equal(first[k], second[k]) for k in first):
            raise ValueError('AdamW state diverged.')


def measure(settings, every, *, bare_pair=False):
    cfg = dict(settings, steps=WARMUP + PAIRS - FIT_WARMUP)
    fits = [Fit(cfg, Path('train.bin')) for _ in range(2)]
    cuda = cfg['device'] == 'cuda'

    def rng():
        states = [torch.get_rng_state()]
        if cuda:
            states.append(torch.cuda.get_rng_state())
        return states

    samples, sampled_steps, snapshots = [], [], []
    for index in range(WARMUP + PAIRS):
        sample = not bare_pair and (index < WARMUP or (index + 1 - WARMUP) % every == 0)
        initial = rng()
        rows, states, times = [None, None], [None, None], [None, None]
        for mode in ((0, 1) if index % 2 == 0 else (1, 0)):
            fit = fits[mode]
            torch.set_rng_state(initial[0])
            if cuda:
                torch.cuda.set_rng_state(initial[1])
                torch.cuda.synchronize()
            start = perf_counter_ns()
            if mode and sample:
                meter = TimedMemory(fit.model, fit.optimizer)
                rows[mode] = sample_update(fit, meter)
                meter.measure_summary()
            else:
                rows[mode] = fit.update(None)
            if cuda:
                torch.cuda.synchronize()
            times[mode] = perf_counter_ns() - start
            states[mode] = rng()
        if rows[0] != rows[1] or any(not torch.equal(a, b) for a, b in zip(*states, strict=True)):
            raise ValueError(f'Training trace or random draws diverged at update {index + 1}.')
        if index >= WARMUP:
            if sample:
                if (list(meter.phases) != ['mlp', 'logits', 'backward', 'update', 'summary']
                        or sum(row['wall_ns'] for row in meter.phases.values()) > times[1]):
                    raise ValueError('Incomplete or inconsistent snapshot timing.')
                sampled_steps.append(index + 1 - WARMUP)
                snapshots.append(dict(step=sampled_steps[-1], phases=meter.phases))
            samples.append(times)

    peak = torch.cuda.max_memory_allocated() if cuda else None
    check_state(*fits)
    if not bare_pair:
        meter.publish()
    report = dict(torch=torch.__version__, updates=fits[0].step, every=every, sampled_steps=sampled_steps,
                  parameters=sum(p.numel() for p in fits[0].model.parameters()),
                  peak_allocated_bytes=peak, paired_ns=samples, snapshot_times=snapshots)
    if bare_pair:
        report['bare_pair'] = True
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--device', choices=('cpu', 'cuda'), required=True)
    parser.add_argument('--every', type=int, choices=(1, 5), default=1,
                        help='select every timed update or every fifth, after six warmups')
    parser.add_argument('--bare-pair', action='store_true',
                        help='run both fits without memory logging to measure background timing variation')
    args = parser.parse_args()
    settings = json.loads(Path('decoder.json').read_bytes())['run']['settings']
    if settings['device'] != args.device:
        parser.error('Requested device differs from the prepared recipe.')
    result = measure(settings, args.every, bare_pair=args.bare_pair)
    (args.output / 'cost.json').write_text(json.dumps(result, allow_nan=False))
