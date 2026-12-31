"""Additional M12 controls for the trusted, verified FP32 G30 fixtures only."""
from itertools import permutations
import json
from math import prod
import os
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from safetensors import safe_open
import torch

from m12_compare import answer, direct, pairs, require, v1


def words(left, right, numpy):
    rows = {}
    with safe_open(left, framework='pt') as a, safe_open(right, framework='pt') as b:
        require(set(a.keys()) == set(b.keys()), 'Different names.')
        for name in a.keys():
            x, y = a.get_tensor(name), b.get_tensor(name)
            require(x.dtype == y.dtype == torch.float32 and x.shape == y.shape, 'Different inputs.')
            x, y = x.view(torch.int32), y.view(torch.int32)
            equal = np.array_equal(x.numpy(), y.numpy()) if numpy else torch.equal(x, y)
            rows[name] = x.numel(), equal
    return rows


def header(stream):
    size = int.from_bytes(stream.read(8), 'little')
    require(0 < size <= 16 << 20, 'Header size.')
    entries = json.loads(stream.read(size))
    entries.pop('__metadata__', None)
    return stream.tell(), entries


def chunks(left, right):
    rows = {}
    with left.open('rb') as a, right.open('rb') as b:
        start, here = header(a)
        other_start, there = header(b)
        require(here.keys() == there.keys(), 'Different names.')
        for name, x in here.items():
            y = there[name]
            require(x['dtype'] == y['dtype'] == 'F32' and x['shape'] == y['shape'], 'Unexpected layout.')
            count = prod(x['shape'])
            i, j = x['data_offsets']
            k, last = y['data_offsets']
            require(j-i == last-k == count*4, 'Unexpected size.')
            a.seek(start+i)
            b.seek(other_start+k)
            same = True
            while i < j:
                size = min(262144, j-i)
                first, second = a.read(size), b.read(size)
                require(len(first) == len(second) == size, 'Short read.')
                if first != second:
                    same = False
                i += size
            rows[name] = count, same
    return rows


def compare(task, folder, a, path, b, other):
    left, right = Path(a.root)/path, Path(b.root)/other
    expected = direct('pt', left, right)
    methods = dict(torch32=lambda: words(left, right, False), numpy32=lambda: words(left, right, True),
                   chunks=lambda: chunks(left, right),
                   live=lambda: answer(v1.compare_weights(folder, a.run_id, path, b.run_id, other, engine='exact')))
    for index, order in enumerate([tuple(methods), *permutations(methods)]):
        for method in order:
            start = perf_counter()
            result = methods[method]()
            elapsed = perf_counter()-start
            require(result == expected, 'Different result.')
            print(json.dumps(dict(task=task, round=index, method=method, seconds=elapsed)), flush=True)


if __name__ == '__main__':
    for pair in pairs(Path(sys.argv[1]), Path(os.environ['TULDOK_PROJECT_HOME'])):
        compare(*pair)
