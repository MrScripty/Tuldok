"""Check category attribution on overlapping CPU storage hidden by fresh containers."""
from collections.abc import Mapping
from random import Random

import torch

from tuldok_log import MemoryMeter


class Rows(Mapping):
    def __init__(self, tensors, wrap):
        self.tensors = tensors
        self.wrap = wrap

    def __len__(self):
        return len(self.tensors)

    def __getitem__(self, index):
        return self.wrap(self.tensors[index])

    def __iter__(self):
        return iter(range(len(self)))


def group(source, count, rng):
    tensors, occupied = [], set()
    for _ in range(count):
        start = rng.randrange(len(source) - 63)
        size = rng.randint(1, 64)
        tensors.append(torch.frombuffer(source, dtype=torch.uint8, offset=start, count=size))
        occupied.update(range(start, start + size))
    return tensors, occupied


def check(rng):
    source = bytearray(16384)
    inputs, a = group(source, 88, rng)
    activations, b = group(source, 32, rng)
    temporary, c = group(source, 46, rng)
    meter = MemoryMeter(torch.nn.Module())
    meter.sample('probe', inputs=Rows(inputs, lambda v: {'tensor': v}),
                 activations=Rows(activations, lambda v: [v]), temporary=Rows(temporary, lambda v: (v,)))
    record, = meter.summary()['samples']
    actual = record['devices']['cpu']
    counts = [actual[key + '_bytes'] for key in ('inputs', 'activations', 'temporary', 'tensor')]
    return not record['skipped_tensors'] and counts == [len(a), len(b-a), len(c-a-b), len(a | b | c)]


if __name__ == '__main__':
    rng = Random(805933)
    failures = sum(not check(rng) for _ in range(100))
    print(f'{failures} of 100 records disagreed with the independent byte oracle')
    raise SystemExit(int(failures > 0))
