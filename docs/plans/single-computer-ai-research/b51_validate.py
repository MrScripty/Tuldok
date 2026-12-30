"""Compare two result readers on saved evaluations and varied group distributions."""
import gc
import importlib.util
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from tuldok_project import result_rows


def original(root):
    name = 'tuldok_project.previous_rows'
    spec = importlib.util.spec_from_file_location(name, root/'tuldok_project/result_rows.py')
    module = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def saved(archive):
    root = archive/'six/study'
    definition = json.loads((root/'workspace/project/benchmarks/test.json').read_bytes())
    rows = json.loads((root/'outputs/products.json').read_bytes())['products']
    sources = [(root/'outputs'/r['run_id']/'results.json').read_bytes()
               for r in rows if r['reference'] == 'benchmarks/test']
    if len(sources) != len(definition['subjects']):
        raise ValueError('Restore all evaluation products before measuring.')
    return definition, sources


def synthetic(style):
    definition = dict(subjects=[dict(name='arm')], metrics=[dict(id='error')], summary=dict(group_by=['a', 'b']))
    values = [dict(case=str(i), metric='error', value=i/100) for i in range(20000)]
    for i, row in enumerate(values):
        if style == 'unique':
            row['group'] = dict(a=str(i))
        if style == 'multiple':
            row['group'] = dict(b=i % 9, a=bool(i % 2))
    raw = json.dumps(dict(format='tuldok_results_v1', benchmark='test', subject='arm', commit='',
                          produced='2026-12-30', values=values)).encode()
    return definition, [raw]


def measure(name, task, previous):
    definition, sources = task

    def validate(reader):
        return [reader.check_values(raw, lambda _: definition) for raw in sources]

    times = dict(before=[], after=[])
    for i in range(13):
        results = {}
        for key in (times if i % 2 else reversed(times)):
            reader = previous if key == 'before' else result_rows
            gc.collect()
            start = perf_counter()
            results[key] = validate(reader)
            elapsed = perf_counter() - start
            if i:
                times[key].append(elapsed)
        count = 0
        for (a, errors), (b, issues) in zip(results['before'], results['after'], strict=True):
            if errors or issues or vars(a).keys() != vars(b).keys():
                raise ValueError((errors, issues))
            for field in vars(a):
                if field != 'values' and getattr(a, field) != getattr(b, field):
                    raise ValueError(field)
            for x, y in zip(a.values, b.values, strict=True):
                if vars(x) != vars(y):
                    raise ValueError((x, y))
                count += 1
        if count != {'w63': 73728, 'w64': 32768}.get(name, 20000):
            raise ValueError(f'Unexpected row count in {name}: {count}')
        del results
    print(json.dumps(dict(panel=name, rows=count, seconds=times,
                          reduction=1-median(times['after'])/median(times['before']))), flush=True)


if __name__ == '__main__':
    reference, w63, w64 = map(Path, sys.argv[1:])
    old = original(reference)
    for label, folder in [('w63', w63), ('w64', w64)]:
        measure(label, saved(folder), old)
    for style in ('ungrouped', 'unique', 'multiple'):
        measure(style, synthetic(style), old)
