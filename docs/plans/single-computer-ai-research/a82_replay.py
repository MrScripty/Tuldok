"""A82. Check one paired filter against two stable verified reports on the shift archives."""
from hashlib import sha256
from importlib import util
import json
from pathlib import Path
from statistics import mean
import sys
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

from tuldok_project import integrity, v1

PINS = ['a8c5f33f7fba3bdcb2d9b214feb26fa5093d6604a2c738e033672e2404b074e8',
        'bebc849e7340105df317ebec247fd2d3fd8099a3bfb105ce65f754838c09f4e8']
METRICS = ['near', 'reverse', 'chosen', 'equal_near', 'equal_reverse', 'equal_chosen', 'short', 'deep']
PAIRS = [(p+a, p+b) for p in ('', 'equal_')
         for a, b in [('near', 'reverse'), ('near', 'chosen'), ('reverse', 'chosen')]]
PAIRS.extend([('short', 'deep'), ('short', 'equal_chosen')])


def encode(answer):
    return json.dumps(answer, allow_nan=False, separators=(',', ':'), sort_keys=True).encode()


def measure(root, index):
    def read(api, prefix, **options):
        return api.compare_saved_seed_metrics(
            root/'workspace/project', root/'scores', 'shift', METRICS, arms=['signal', 'clock'],
            case_subset=dict(prefix=prefix, count=2048, **options), paired_change='within-arm',
            metric_pairs=PAIRS, expect_inventory=PINS[index], reading_limit=786432)

    def separate():
        left, right = read(old, 'base-'), read(old, 'fast-')
        assert left['runs'] == right['runs'] and left['verified_inputs'] == right['verified_inputs']
        rows = []
        for a, b in zip(left['paired_changes'], right['paired_changes'], strict=True):
            x, y = a['by_seed'], b['by_seed']
            diff = [j-i for i, j in zip(x, y, strict=True)]
            flips = [k for k, (i, j) in enumerate(zip(x, y)) if i < 0 < j or j < 0 < i]
            rows.append([x, y, diff, mean(diff), flips])
        return rows

    def together():
        return read(v1, 'base-', paired_prefix='fast-')

    def extract(report):
        rows = []
        for a in report['paired_changes']:
            b = a['paired_subset']
            rows.append([a['by_seed'], b['by_seed'], b['difference']['by_seed'],
                         b['difference']['mean'], b['opposite_indices']])
        return rows

    with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture:
        result = together()
    assert capture.call_count == 24
    expected = encode(extract(result))
    prior = json.loads((root/'paired.json').read_bytes())
    for side, row in zip(prior['base']['paired_changes'], result['paired_changes'], strict=True):
        assert side == {k: v for k, v in row.items() if k != 'paired_subset'}
    for side, row in zip(prior['fast']['paired_changes'], result['paired_changes'], strict=True):
        assert all(side[k] == row['paired_subset'][k] for k in ('by_seed', 'mean', 'seed'))
    methods = dict(separate=separate, paired=lambda: extract(together()))
    times = {k: [] for k in methods}
    for i in [0, *range(6)]:
        for name in reversed(methods) if (i+index) % 2 else methods:
            integrity._files.close()
            old_integrity._files.close()
            cpu = process_time_ns()
            start = perf_counter_ns()
            answer = encode(methods[name]())
            times[name].append([perf_counter_ns()-start, process_time_ns()-cpu])
            assert answer == expected
            print(index, i, name, times[name][-1], file=sys.stderr, flush=True)
    return dict(pin=PINS[index], times_ns=times, report_sha256=sha256(encode(result)).hexdigest(),
                bytes=[sum(len(encode(v)) for v in prior.values()), len(encode(result))])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    checkout, archive = map(Path, sys.argv[1:])
    spec = util.spec_from_file_location('prior_project', checkout/'tuldok_project/__init__.py')
    module = util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    from prior_project import integrity as old_integrity, v1 as old
    for i, name in enumerate(('study', 'replay')):
        print(json.dumps(measure(archive/name, i)), flush=True)
