"""Compare the saved-seed ranking step with a separate trusted checkout."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from random import Random
from statistics import median
import sys
from time import thread_time_ns

from tuldok_project import saved_conditions


def previous(checkout):
    spec = spec_from_file_location('prior_project', checkout/'tuldok_project/__init__.py')
    package = module_from_spec(spec)
    sys.modules[spec.name] = package
    spec.loader.exec_module(package)
    from prior_project import saved_conditions as prior
    return prior._regressions


def compare(readers, seeds, cases, deltas):
    random = Random(720301)
    names = [str(i) for i in range(cases)]
    matrix = [random.choices(deltas, k=cases) for _ in range(seeds)]
    args = names, matrix, 'lower', 20, None
    baseline = readers[0](*args)
    result = readers[1](*args)
    extra = result[0].pop('seed_disagreement')
    assert baseline == result
    times = []
    for i in range(20):
        row = [0, 0]
        for index in (i % 2, 1-i % 2):
            start = thread_time_ns()
            readers[index](*args)
            row[index] = thread_time_ns()-start
        times.append(row)
    return dict(seeds=seeds, cases=cases, deltas=deltas, times=times,
                median_ns=list(map(median, zip(*times))), extra=extra)


if __name__ == '__main__':
    readers = previous(Path(sys.argv[1])), saved_conditions._regressions
    for shape in [(24, 2048), (24, 8192), (2, 100000)]:
        for deltas in ([0]*22+[-1, 1], [-1, 1], [-1, 0]):
            print(json.dumps(compare(readers, *shape, deltas)), flush=True)
