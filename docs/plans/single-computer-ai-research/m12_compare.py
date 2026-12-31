"""Compare the restored G30 projects with independent CPU SafeTensors readers."""
import argparse
from itertools import permutations
import json
import os
from pathlib import Path
from time import perf_counter

from scripts.benchmark_research import require, tensors
from tuldok_project import inside, inside_weights, v1


def pairs(root, home):
    for study in json.loads(Path(__file__).with_name('g30-intervals.json').read_text()):
        folder = root / study['study'] / 'project'
        products = home / json.loads((folder/'tuldok.json').read_text())['id'] / 'runs'

        def product(key):
            run = study[key]
            return inside.Product(run, products/run/'output')

        a, b = product('changed'), product('pilot')
        for name, digest in study['weights'].items():
            for side in (a, b):
                require(tensors(Path(side.root)/name) == digest, 'G30 source mismatch.')
            yield study['study'] + '/' + name, folder, a, name, b, name
        if study['study'] == 'character-flow':
            yield 'raw-vs-ema', folder, a, 'raw.safetensors', a, 'ema.safetensors'


def direct(framework, left, right):
    import numpy as np
    import torch
    from safetensors import safe_open
    rows = {}
    with safe_open(left, framework=framework) as a, safe_open(right, framework=framework) as b:
        require(set(a.keys()) == set(b.keys()), 'Different names.')
        for key in a.keys():
            x, y = a.get_tensor(key), b.get_tensor(key)
            require(x.dtype == y.dtype and x.shape == y.shape, 'Different type or shape.')
            if framework == 'pt':
                equal = torch.equal(x.reshape(-1).view(torch.uint8), y.reshape(-1).view(torch.uint8))
                rows[key] = (x.numel(), equal)
            else:
                rows[key] = (x.size, np.array_equal(x.reshape(-1).view('u1'), y.reshape(-1).view('u1')))
    return rows


def answer(result, numeric=False):
    require(result['coverage']['complete'], 'Incomplete comparison.')
    rows = {r['array']: (r['parameters'], r['largest_change'] == 0 if numeric else r['identical'])
            for r in result['tensors']}
    require(len(rows) == len(result['tensors']) and sum(x[0] for x in rows.values()) == result['total']['parameters'],
            'Incomplete count.')
    if not numeric:
        require(result['total']['identical'] == all(x[1] for x in rows.values()), 'Wrong conclusion.')
    return rows


def measure(task, folder, a, path, b, other, numeric):
    left, right = Path(a.root)/path, Path(b.root)/other
    expected = direct('pt', left, right)
    require(expected == direct('np', left, right), 'Independent readers disagree.')
    different = sorted(key for key, (_, same) in expected.items() if not same)
    require(bool(different) == (task == 'raw-vs-ema'), 'Unexpected positive control.')
    print(json.dumps(dict(task=task, tensors=len(expected), parameters=sum(x[0] for x in expected.values()),
                          changed=different)), flush=True)
    calls = dict(torch=lambda: direct('pt', left, right), numpy=lambda: direct('np', left, right),
                 scan=lambda: answer(inside_weights.scan_weights(a, path=path, other=b, other_path=other, engine='exact')),
                 live=lambda: answer(v1.compare_weights(folder, a.run_id, path, b.run_id, other, engine='exact')))
    if numeric:
        calls = dict(numeric=lambda: answer(v1.compare_weights(folder, a.run_id, path, b.run_id, other, engine='numpy'),
                                             numeric=True))
    for index, order in enumerate([tuple(calls), *permutations(calls)]):
        for method in order:
            started = perf_counter()
            actual = calls[method]()
            elapsed = perf_counter() - started
            require(actual == expected, 'Incorrect answer.')
            print(json.dumps(dict(task=task, round=index, method=method, seconds=elapsed)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--numeric', action='store_true')
    args = parser.parse_args()
    for pair in pairs(args.root, Path(os.environ['TULDOK_PROJECT_HOME'])):
        measure(*pair, args.numeric)
