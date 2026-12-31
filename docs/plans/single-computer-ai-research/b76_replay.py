"""Compare historical lookup in two checkouts and a reader with trusted assignments on B42 exports."""
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter_ns
from unittest.mock import patch

from b58_replay import TASKS, compact, direct, encoded, load, roster
from tuldok_project import integrity, snapshot, v1


def study(key, project, archive, metric, previous, reverse):
    from before.tuldok_project import integrity as old_integrity, snapshot as old_snapshot

    root = archive/key/'lineage'
    name, kind, arms = TASKS[key]
    doc = load(project/'benchmarks'/(name+'.json'))
    specs = {m['id']: m['better'] for m in doc['metrics'] if m['id'] == metric}
    labels = roster(project, doc, arms[0])

    def report(api):
        return api.compare_saved_seed_metrics(project, root, name, [metric], arms=arms, arm_type=kind, limit=200)

    def compare(api):
        result = report(api)
        return compact(result['runs'], result['metrics'])

    calls = {}
    for label, api, source in [('old', previous, old_snapshot), ('new', v1, snapshot)]:
        with patch.object(source, '_git', wraps=source._git) as git:
            data = report(api)
        calls[label] = [call.args[2] for call in git.call_args_list]
        if label == 'old':
            original = data
        else:
            assert original == data

    methods = dict(old=lambda: compare(previous), new=lambda: compare(v1),
                   direct=lambda: direct(root, name, specs, labels, arms))
    expected = compact(data['runs'], data['metrics'])
    times = {k: [] for k in methods}
    orders = list(permutations(methods))*4
    if reverse:
        orders.reverse()
    for order in [tuple(methods), *orders]:
        for method in order:
            old_integrity._files.close()
            integrity._files.close()
            start = perf_counter_ns()
            answer = methods[method]()
            elapsed = perf_counter_ns()-start
            assert answer == expected
            times[method].append(elapsed)
    print(key, {k: len(v) for k, v in calls.items()},
          {k: round(median(ns[1:])/1e6, 3) for k, ns in times.items()}, flush=True)
    return dict(study=key, reverse=reverse, calls=calls, times_ns=times,
                report_sha256=sha256(encoded(original)).hexdigest(), answer_sha256=sha256(expected).hexdigest())


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions for this comparison.')
    before, archive, output = map(Path, sys.argv[1:])
    sys.path.insert(0, str(before.parent))
    from before.tuldok_project import v1 as previous
    assert Path(previous.__file__).is_relative_to(before.resolve())
    tasks = [('byte-decoder', 'nll'), ('character-flow', 'energy'), ('plume-world', 'endpoint')]
    with tempfile.TemporaryDirectory() as tmp, output.open('x') as stream:
        for key, _ in tasks:
            subprocess.run(['git', 'clone', '-q', archive/key/'study.bundle', Path(tmp)/key], check=True)
        for reverse in (False, True):
            for key, metric in reversed(tasks) if reverse else tasks:
                row = study(key, Path(tmp)/key/'project', archive, metric, previous, reverse)
                print(json.dumps(row, separators=(',', ':')), file=stream, flush=True)
