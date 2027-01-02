"""Time each stage of a complete saved decoder comparison on the trusted M16 export."""
from importlib import util
import json
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

from m13_drift import check, direct, require
from m15_drift import FULL, LOCAL, FILE
from m16_replay import locate
from m17_drift import total
from tuldok_project import inside_weights, integrity, saved_products, v1


def read(root, refs, select):
    steps = []

    def timed(function):
        def call(*args, **kwargs):
            start, cpu = perf_counter_ns(), process_time_ns()
            result = function(*args, **kwargs)
            steps.append([perf_counter_ns() - start, process_time_ns() - cpu])
            return result
        return call

    with patch.object(saved_products, 'selected_pair', timed(select)), \
            patch.object(inside_weights, 'scan_weights', timed(inside_weights.scan_weights)):
        report = timed(v1.compare_saved_weights)(root, refs[0], FILE, refs[1], FILE, engine='numpy')
    return report, dict(zip(('initial', 'scan', 'final', 'total'), steps, strict=True))


def profile(root, prior, order):
    require(order in ('forward', 'reverse', 'check'), 'Choose forward, reverse or check.')
    spec = util.spec_from_file_location('tuldok_project.m21_prior', prior)
    previous = util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    refs = ('recipes/local', 'recipes/decoder')
    origins = locate([root, root], refs)
    require([row['run_id'] for row in origins] == [LOCAL, FULL], 'Wrong producer.')
    expected = direct(root/LOCAL/FILE, root/FULL/FILE, 'numpy')
    combined = total(expected)
    require(len(expected) == 132 and combined['parameters'] == 50_563_072, 'Wrong models.')
    original, _ = read(root, refs, previous.selected_pair)
    require(original['coverage']['complete'], 'Incomplete comparison.')
    require(original['saved_products'] == dict(candidate=origins[0], baseline=origins[1]), 'Wrong origins.')
    methods = [('prior', previous.selected_pair), ('current', saved_products.selected_pair)]
    for pair in range(1 if order == 'check' else 11):
        reverse = (pair % 2 == 0) != (order == 'reverse')
        for label, select in reversed(methods) if reverse else methods:
            integrity._files.close()
            results = [read(root, refs, select) for _ in range(2)]
            for cache, (report, ns) in zip(('cleared', 'repeat'), results, strict=True):
                require(report == original, 'Changed report.')
                values = {r['array']: {k: v for k, v in r.items() if k != 'array'} for r in report['tensors']}
                check(values, expected)
                check({'total': report['total']}, {'total': combined})
                print(json.dumps(dict(order=order, pair=pair, reader=label, cache=cache, ns=ns)), flush=True)


if __name__ == '__main__':
    profile(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
