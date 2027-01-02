"""Repeat the R14 saved decoder comparison with two labels per implementation."""
from importlib import util
from itertools import permutations
import json
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns

from m21_profile import read, locate, require, LOCAL, FULL, saved_products


def measure(root, prior, mode):
    require(mode in ('walk', 'scan'), 'Choose walk or scan.')
    spec = util.spec_from_file_location('tuldok_project.m21_prior', prior)
    previous = util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    refs = ('recipes/local', 'recipes/decoder')
    expected = locate([root, root], refs)
    require([row['run_id'] for row in expected] == [LOCAL, FULL], 'Wrong producer.')
    methods = {f'{name}{k}': module.selected_pair for k in (1, 2)
               for name, module in [('prior', previous), ('current', saved_products)]}
    original, _ = read(root, refs, previous.selected_pair)
    require(original['saved_products'] == dict(candidate=expected[0], baseline=expected[1]), 'Wrong origins.')
    size = 50 if mode == 'walk' else 1
    orders = list(permutations(methods))
    series = [orders, orders[::-1]] if mode == 'walk' else [orders]
    for index, sequence in enumerate(series):
        for i, order in enumerate([sequence[0], *sequence]):
            for label in order:
                method = methods[label]
                if mode == 'walk':
                    elapsed, cpu = perf_counter_ns(), process_time_ns()
                    answers = [method(root, refs[0], root, refs[1]) for _ in range(size)]
                    ns = dict(total=[perf_counter_ns() - elapsed, process_time_ns() - cpu])
                    require(all(rows == expected for rows in answers), 'Changed origins.')
                    del answers
                else:
                    report, ns = read(root, refs, method)
                    require(report == original, 'Changed comparison.')
                print(json.dumps(dict(mode=mode, series=index, block=i, label=label, size=size, ns=ns)), flush=True)


if __name__ == '__main__':
    measure(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
