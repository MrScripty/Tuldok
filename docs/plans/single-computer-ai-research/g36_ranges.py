"""Compare CPU reader memory use on synthetic storage ranges, without allocating tensors."""
import gc
from importlib.util import module_from_spec, spec_from_file_location
import json
import random
import sys
import tracemalloc

from tuldok_log import memory


class Device:
    type = 'cpu'

    def __str__(self):
        return self.type


class Tensor:
    device = Device()
    layout = 'strided'
    is_nested = False

    def __init__(self, base, size):
        self.base = base
        self.size = size

    def untyped_storage(self):
        return self

    def nbytes(self):
        return self.size

    def data_ptr(self):
        return self.base


class Binding:
    strided = 'strided'


def read(reader, ranges):
    census = reader._Census(Binding)
    census.present.update(memory.GROUPS)
    for start, size, group in ranges:
        census._tensor(group, Tensor(start, size))
    return census.finish('fixture')['devices']['cpu']


def peak(reader, ranges):
    gc.collect()
    tracemalloc.start()
    try:
        amounts = read(reader, ranges)
        return amounts, tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def check(previous):
    rng = random.Random(362)
    for label, size in [('disjoint', 8), ('overlap', 25)]:
        ranges = [(2**40 + index * 8, size, index % 7) for index in range(100_000)]
        rng.shuffle(ranges)
        old, before = peak(previous, ranges)
        new, after = peak(memory, ranges)
        if old != new or new['tensor_bytes'] != 99_999 * 8 + size:
            raise ValueError('Storage counts disagree.')
        print(json.dumps(dict(layout=label, original_bytes=before, revised_bytes=after, amounts=new)))


if __name__ == '__main__':
    spec = spec_from_file_location('tuldok_log.previous', sys.argv[1])
    previous = module_from_spec(spec)
    spec.loader.exec_module(previous)
    check(previous)
