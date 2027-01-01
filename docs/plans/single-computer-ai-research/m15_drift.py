"""Compare the resolved scans separately from offline export verification on R14."""
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from itertools import permutations
import json
import math
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns
from unittest.mock import patch

import numpy as np
from safetensors import safe_open

from m13_drift import check, direct, require
from tuldok_project import inside, inside_weights, integrity, v1

LOCAL = 'c83e6af48d514bb0b4b561fb770f22ed'
FULL = '997cac18c2c84857a60a17b5ab0e67cc'
FILE = 'model.safetensors'


def tasks(r14, g30):
    def product(name, run):
        (folder,) = (g30/name/'tuldok.backup/payload/products').glob('*/runs/'+run+'/output')
        return folder

    decoder, image, _ = json.loads(Path(__file__).with_name('g30-intervals.json').read_bytes())
    changed = product('character-flow', image['changed'])
    return [
        ('windows', r14/LOCAL/FILE, r14/FULL/FILE),
        ('cadence', product('byte-decoder', decoder['changed'])/FILE, product('byte-decoder', decoder['pilot'])/FILE),
        ('ema', changed/'raw.safetensors', changed/'ema.safetensors'),
    ]


def parallel(left, right, method):
    """Two mapped-reader workers. Inputs here are known stable FP32 files."""
    def layer(pair):
        x, y = pair
        if method == 'mapped':
            first = math.sqrt(np.einsum('i,i->', x, x, dtype=np.float64))
            if np.array_equal(x, y):
                second, distance, peak, dot = first, 0.0, 0.0, first*first
            else:
                difference = np.subtract(x, y, dtype=np.float64)
                second = math.sqrt(np.einsum('i,i->', y, y, dtype=np.float64))
                distance = math.sqrt(np.einsum('i,i->', difference, difference))
                dot = float(np.einsum('i,i->', x, y, dtype=np.float64))
                peak = float(np.abs(difference).max())
        else:
            xx, yy, dd, xy, peak = [], [], [], [], 0.0
            for start in range(0, len(x), 65536):
                a = x[start:start+65536]
                b = y[start:start+65536]
                same = np.array_equal(a.view('u4'), b.view('u4'))
                a = a.astype('f8')
                xx.append(float(a @ a))
                if same:
                    yy.append(xx[-1])
                    dd.append(0.0)
                    xy.append(xx[-1])
                else:
                    b = b.astype('f8')
                    delta = a-b
                    yy.append(float(b @ b))
                    dd.append(float(delta @ delta))
                    xy.append(float(a @ b))
                    peak = max(peak, float(np.abs(delta).max()))
            first, second, distance = (math.sqrt(math.fsum(z)) for z in (xx, yy, dd))
            dot = math.fsum(xy)
        return dict(parameters=len(x), norm=first, other_norm=second, difference_norm=distance,
                    largest_change=peak, relative_change=distance/second if second else None,
                    cosine=dot/(first*second) if first and second else None, nonfinite=0)

    with safe_open(left, framework='pt') as a, safe_open(right, framework='pt') as b:
        keys = list(a.keys())
        require(set(keys) == set(b.keys()), 'Names')
        def pairs():
            for k in keys:
                x, y = (f.get_tensor(k).numpy().reshape(-1) for f in (a, b))
                require(x.shape == y.shape and x.dtype == y.dtype == np.float32, k)
                yield x, y
        with ThreadPoolExecutor(2) as pool:
            return dict(zip(keys, pool.map(layer, pairs()), strict=True))


def timed(methods, reverse, validate):
    orders = list(permutations(methods))
    if reverse:
        orders.reverse()
    elapsed = []
    for order in [tuple(methods), *orders]:
        row = {}
        for key in order:
            integrity._files.close()
            start = perf_counter_ns()
            answer = methods[key]()
            row[key] = perf_counter_ns()-start
            validate(key, answer)
        elapsed.append(row)
    return dict(median_ms={k: median(row[k] for row in elapsed[1:])/1e6 for k in methods},
                warmup_ns=elapsed[0], rounds_ns=elapsed[1:])


def measure(case, left, right, readers, reverse, baseline, control):
    a = inside.Product(left.parent.name, left.parent)
    b = inside.Product(right.parent.name, right.parent)
    opts = dict(path=left.name, other=b, other_path=right.name, engine='numpy')
    expected = readers['original'](a, **opts)
    reference = direct(left, right, 'numpy')
    require(expected['coverage']['complete'] and len(reference) == len(expected['tensors']), case)
    require(bool(expected['total']['difference_norm']) == (case != 'cadence'), case)

    def validate(name, result):
        if name in readers:
            require(result == expected, (case, name))
            result = {r['array']: {k: v for k, v in r.items() if k != 'array'} for r in result['tensors']}
        check(result, reference)

    validate('original', expected)
    print(json.dumps(dict(task=case, tensors=len(reference), total=expected['total'])), flush=True)
    if baseline:
        return
    methods = {k: lambda f=f: f(a, **opts) for k, f in readers.items()}
    methods.update({k: lambda k=k: control(left, right, k) for k in ('mapped', 'blocks')})
    result = timed(methods, reverse, validate)
    print(json.dumps(dict(task=case, reverse=reverse, **result)), flush=True)
    if case == 'windows':
        def saved(f):
            with patch.object(inside_weights, 'scan_weights', f):
                return v1.compare_saved_weights(left.parent.parent, LOCAL, FILE, FULL, FILE, engine='numpy')

        saved_methods = {k: lambda f=f: saved(f) for k, f in readers.items()}
        inventory = json.loads((left.parent.parent/'products.json').read_bytes())
        by_id = {r['run_id']: dict(r, project_id=inventory['project_id']) for r in inventory['products']}
        expected['saved_products'] = dict(candidate=by_id[LOCAL], baseline=by_id[FULL])
        result = timed(saved_methods, reverse, validate)
        print(json.dumps(dict(task='saved', reverse=reverse, **result)), flush=True)


if __name__ == '__main__':
    r14, g30, previous = map(Path, sys.argv[1:4])
    mode = sys.argv[4]
    spec = spec_from_file_location('tuldok_project.m15_before', previous)
    old = module_from_spec(spec)
    spec.loader.exec_module(old)
    readers = dict(original=old.scan_weights, revised=inside_weights.scan_weights)
    work = tasks(r14, g30)
    for task in reversed(work) if mode == 'reverse' else work:
        measure(*task, readers, mode == 'reverse', mode == 'baseline', parallel if '--pair' in sys.argv else direct)
