"""Compare trusted prior and current restart readers on private R48 histories."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import runpy
import sys
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

from tuldok_project import restart_trace, v1


def prior(directory, module):
    name = 'tuldok_project.prior_' + module
    spec = spec_from_file_location(name, directory / (module + '.py'))
    source = sys.modules[name] = module_from_spec(spec)
    spec.loader.exec_module(source)
    return source


def measure(root, evidence, readers):
    for series in range(2):
        for record in evidence[::1 if series == 0 else -1]:
            study, report = record['study'], record['report']
            project = root / study / 'project'
            args = project, report['attempts'][-1]['run'], root / (study + '-control.jsonl')
            for pair in range(13):
                for method in list(readers)[::1 if (pair + series) % 2 else -1]:
                    with patch.object(restart_trace, 'compare', readers[method]):
                        start = perf_counter_ns()
                        cpu = process_time_ns()
                        result = v1.check_restart_trace(*args, through=report['through'])
                        cpu = process_time_ns() - cpu
                        wall = perf_counter_ns() - start
                    if result != report:
                        raise ValueError(f'{method} disagrees with {study} evidence.')
                    print(json.dumps(dict(study=study, series=series+1, pair=pair, method=method,
                                          wall_ns=wall, cpu_ns=cpu)), flush=True)


if __name__ == '__main__':
    previous, root = map(Path, sys.argv[1:3])
    old = prior(previous, 'restart_trace')
    old.documents = prior(previous, 'documents')
    readers = {'original': old.compare, 'revised': restart_trace.compare}
    if sys.argv[3] in readers:
        restart_trace.compare = readers[sys.argv[3]]
        sys.argv[1:] = [str(root), 'check']
        runpy.run_path(str(Path(__file__).with_name('r48_scale.py')), run_name='__main__')
    else:
        measure(root, json.loads(Path(sys.argv[3]).read_bytes()), readers)
