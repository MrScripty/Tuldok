"""Time layer drift reports on the five finite, FP32 G30 model comparisons."""
from importlib.util import module_from_spec, spec_from_file_location
from itertools import permutations
import json
import math
import os
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

import numpy as np
from safetensors import safe_open
import torch

from scripts.benchmark_research import require, tensors
from tuldok_project import inside_weights, v1


def tasks(root):
    home = Path(os.environ['TULDOK_PROJECT_HOME'])
    for study in json.loads(Path(__file__).with_name('g30-intervals.json').read_bytes()):
        name = study['study']
        project = root / name / 'project'
        runs = home / json.loads((project / 'tuldok.json').read_bytes())['id'] / 'runs'
        for file, digest in study['weights'].items():
            for run in (study['changed'], study['pilot']):
                require(tensors(runs / run / 'output' / file) == digest, name)
            yield name + '/' + file, runs, (project, study['changed'], file, study['pilot'], file)
        if name == 'character-flow':
            yield 'raw-vs-ema', runs, (project, study['changed'], 'raw.safetensors', study['changed'], 'ema.safetensors')


def block_norm(x):
    partial = []
    for start in range(0, len(x), 65536):
        partial.append(float(np.square(x[start:start+65536], dtype=np.float64).sum()))
    return math.sqrt(math.fsum(partial))


def direct(a, b, method):
    rows = {}
    framework = 'pt' if method in ('torch', 'mapped', 'blocks') else 'np'
    with safe_open(a, framework=framework) as left, safe_open(b, framework=framework) as right:
        require(set(left.keys()) == set(right.keys()), 'Names')
        for name in left.keys():
            x, y = (f.get_tensor(name).reshape(-1) for f in (left, right))
            require(x.shape == y.shape and x.dtype == y.dtype, name)
            if method in ('mapped', 'blocks'):
                x, y = x.numpy(), y.numpy()
            if method == 'torch':
                x, y = x.double(), y.double()
                delta = x - y
                first, second, distance = (torch.linalg.vector_norm(z).item() for z in (x, y, delta))
                dot, peak = torch.dot(x, y).item(), delta.abs().max().item()
            else:
                if method == 'blocks':
                    first = block_norm(x)
                    same = np.array_equal(x.view('u4'), y.view('u4'))
                else:
                    first = math.sqrt(np.einsum('i,i->', x, x, dtype=np.float64))
                    same = method in ('shared', 'mapped') and np.array_equal(x, y)
                if same:
                    second, distance, peak, dot = first, 0.0, 0.0, first * first
                else:
                    delta = np.subtract(x, y, dtype=np.float64)
                    second = math.sqrt(np.einsum('i,i->', y, y, dtype=np.float64))
                    distance = math.sqrt(np.einsum('i,i->', delta, delta))
                    dot = float(np.einsum('i,i->', x, y, dtype=np.float64))
                    peak = float(np.abs(delta).max())
            require(all(map(math.isfinite, (first, second, distance, dot, peak))), name)
            rows[name] = dict(parameters=len(x), norm=first, other_norm=second, difference_norm=distance,
                              largest_change=peak, relative_change=distance/second if second else None,
                              cosine=dot/(first*second) if first and second else None, nonfinite=0)
    return rows


def check(rows, expected):
    require(rows.keys() == expected.keys(), 'Tensor names')
    for key, reference in expected.items():
        require(rows[key].keys() == reference.keys(), key)
        for label, value in reference.items():
            got = rows[key][label]
            if value is None or label in ('parameters', 'nonfinite'):
                require(got == value, (key, label))
            else:
                require(got is not None and math.isclose(got, value, rel_tol=1e-10, abs_tol=1e-12),
                        (key, label, got, value))


def measure(name, runs, args, previous, mapped):
    left, right = (runs / args[i] / 'output' / args[i+1] for i in [1, 3])
    reference = direct(left, right, 'numpy')
    require(any(row['largest_change'] for row in reference.values()) == (name == 'raw-vs-ema'), name)
    readers = dict(original=previous.scan_weights, revised=inside_weights.scan_weights)
    methods = ['original', 'torch', 'revised', 'numpy', 'shared']
    orders = [methods[i:] + methods[:i] for i in range(5)]
    orders += [row[::-1] for row in orders]
    if mapped:
        methods = ['revised', 'shared', 'mapped', 'blocks']
        orders = list(permutations(methods))
    else:
        orders *= 2
    original = None
    times = []
    for order in [methods, *orders]:
        elapsed = {}
        for method in order:
            if method in readers:
                inside_weights.scan_weights = readers[method]
                try:
                    start = perf_counter_ns()
                    report = v1.compare_weights(*args, engine='numpy')
                    elapsed[method] = perf_counter_ns() - start
                finally:
                    inside_weights.scan_weights = readers['revised']
                if original is None:
                    original = report
                require(report == original and report['coverage']['complete'], name)
                rows = {r['array']: {k: v for k, v in r.items() if k != 'array'} for r in report['tensors']}
                require(len(rows) == len(report['tensors']), 'Duplicate tensors')
            else:
                start = perf_counter_ns()
                rows = direct(left, right, method)
                elapsed[method] = perf_counter_ns() - start
            check(rows, reference)
        times.append(elapsed)
    return dict(task=name, total=original['total'], count=len(reference),
                median_ms={m: median(row[m] for row in times[1:])/1e6 for m in methods},
                warmup_ns=times[0], rounds_ns=times[1:])


if __name__ == '__main__':
    root, old = map(Path, sys.argv[1:3])
    mapped = sys.argv[3:] == ['--mapped']
    spec = spec_from_file_location('tuldok_project.m13_before', old)
    previous = module_from_spec(spec)
    spec.loader.exec_module(previous)
    studies = list(tasks(root))
    for task in studies:
        print(json.dumps(measure(*task, previous, mapped), allow_nan=False), flush=True)
    require(studies == list(tasks(root)), 'G30 inputs changed')
