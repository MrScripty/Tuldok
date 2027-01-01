"""Compare retained confirmation checks with the original R44 readers on trusted R21 copies."""
from importlib.util import module_from_spec, spec_from_file_location
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from r44_restore import direct, require, selected
from tuldok_project import builds, run_lineage


def original_reader(checkout):
    # Only the restoration reader changed on this path. Share the launcher,
    # project opening, run history and hashing code to hold them constant.
    source = checkout/'tuldok_project/continuation.py'
    spec = spec_from_file_location('tuldok_project.r55_original', source)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)

    def original(folder, score):
        with builds.opened(folder) as project:
            row = builds.run_details(project, score)
            lineage = run_lineage.recorded_lineage(project, row, checkpoints=True)
            sources = module.restore_sources(project, lineage)
        report = module.verify_restores(row['id'], lineage, sources)
        require(report['status'] == 'verified', report)
        item, = report['checks']
        return [report['run'], item['fit'], item['run'], item['commit'], item['step'], item['identity'], item['bytes']]

    return original


def measure(root, original, record):
    name, expected = record['study'], record['answer']
    methods = original, selected, direct
    folder = root/name/'project'
    scores = json.loads((root/(name+'-runs.json')).read_bytes())
    score, = [r['id'] for r in scores if r['reference'] == 'benchmarks/validation']
    timings = []
    for order in [methods, *permutations(methods), *permutations(methods)]:
        times = {}
        for method in order:
            start = perf_counter_ns()
            answer = method(folder, score)
            times[method.__name__] = perf_counter_ns() - start
            require(answer == expected, (name, method.__name__, answer))
        timings.append(times)
    return dict(study=name, answer=expected, warmup_ns=timings[0], rounds_ns=timings[1:],
                median_ms={key: median(r[key] for r in timings[1:])/1e6 for key in timings[0]})


if __name__ == '__main__':
    previous = original_reader(Path(sys.argv[2]))
    for line in Path(__file__).with_name('r44-times.jsonl').read_text().splitlines():
        print(json.dumps(measure(Path(sys.argv[1]), previous, json.loads(line))), flush=True)
