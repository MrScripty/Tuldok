"""Compare all SafeTensors dtype pairs across block boundaries with the prior scanner."""
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
from pathlib import Path
import sys

import numpy as np

from m13_drift import check
from tuldok_project import inside_arrays, inside_weights


def encode(descr, count, rng):
    if descr == 'BF16':
        return (rng.normal(size=count).astype('<f4').view('<u4') >> 16).astype('<u2').tobytes()
    dtype = np.dtype(descr)
    if dtype.kind in 'iu':
        return rng.integers(np.iinfo(dtype).min, np.iinfo(dtype).max, count, dtype=dtype).tobytes()
    if dtype.kind == 'b':
        return rng.integers(0, 2, count, dtype='u1').tobytes()
    return rng.normal(size=count).astype(dtype).tobytes()


if __name__ == '__main__':
    spec = spec_from_file_location('tuldok_project.m17_old', Path(sys.argv[1]))
    prior = module_from_spec(spec)
    spec.loader.exec_module(prior)
    rng = np.random.default_rng(20270101)
    engines = [m._NumpyPieces(np, inside_weights._PIECE) for m in (prior, inside_weights)]
    count = 0
    types = dict(inside_arrays.SAFETENSORS_TYPES, BF16='BF16')
    for a, b in product(types.values(), repeat=2):
        for n in (1, 11, 8193, 65535, 65536, 65537, inside_weights._PIECE):
            x, y = encode(a, n, rng), encode(b, n, rng)
            for right in ((x, y) if a == b else (y,)):
                key = a, b, n
                before, after = [{key: worker.partial(x, right, a, b, n).result()} for worker in engines]
                check(after, before)
                count += 1
    print(count, 'matching comparisons')
