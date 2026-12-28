"""Paired CPU timings for four storage snapshots. Use a CPU-only torch environment."""
import copy
import json
import os
import statistics
import time

import torch

from fit import Decoder, update
from tuldok_log import MemoryMeter


def main():
    if torch.version.cuda is not None:
        raise SystemExit('Choose a CPU-only torch build for this measurement.')
    os.environ.pop('TULDOK_MEMORY_REPORT', None)
    torch.set_num_threads(1)
    torch.manual_seed(1729)
    base = Decoder()
    models = [base, copy.deepcopy(base)]
    optimizers = [torch.optim.AdamW(model.parameters(), lr=0.003) for model in models]
    samples = []
    for index in range(110):
        tokens = (torch.randint(0, 256, (8, 1)) + torch.arange(97)) % 256
        times, losses = [None, None], [None, None]
        for mode in ((0, 1) if index % 2 else (1, 0)):
            model, optimizer = models[mode], optimizers[mode]
            start = time.perf_counter_ns()
            if mode:
                with MemoryMeter(model, optimizer) as meter:
                    losses[mode] = update(model, optimizer, tokens, 'fp32', meter)
            else:
                losses[mode] = update(model, optimizer, tokens, 'fp32')
            times[mode] = time.perf_counter_ns() - start
        if losses[0] != losses[1]:
            raise ValueError('Loss changed during measurement.')
        if index >= 10:
            samples.append(times)

    for a, b in zip(models[0].parameters(), models[1].parameters(), strict=True):
        if not torch.equal(a, b) or not torch.equal(a.grad, b.grad):
            raise ValueError('Model or gradient changed during measurement.')
        left, right = optimizers[0].state[a], optimizers[1].state[b]
        if left.keys() != right.keys() or any(not torch.equal(left[k], right[k]) for k in left):
            raise ValueError('Optimizer tensor state changed during measurement.')
    baseline, observed = (statistics.median(column) for column in zip(*samples))
    extra = statistics.median(b - a for a, b in samples)
    print(json.dumps(dict(torch=torch.__version__, pairs=len(samples), baseline_ms=baseline / 1e6,
                          observed_ms=observed / 1e6, paired_extra_ms=extra / 1e6, ratio=observed / baseline,
                          identical=True, paired_ns=samples), indent=2))


if __name__ == '__main__':
    main()
