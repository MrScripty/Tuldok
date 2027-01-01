"""Time delivering the same within-arm report with counts for two ungrouped steering studies."""
from hashlib import sha256
from importlib import util
import json
from pathlib import Path
from statistics import mean
import sys
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

from tuldok_project import integrity, v1

PINS = {
    'gate': ['43cab4afcdbe0bc0604b68165029a24d138ed307deb6a5c65c0c1095ed560d9c',
             '6c34322891aa8683eebaaff5d315305ca556bb3066336716c3d7d1ced5d9eb1f'],
    'choice': ['f08a9a31a18ec9f0bc98045c472c412fe4200d097b46a959c446f47a281e2909',
               '66b2b50b2cdabfec02055b72e79cf64aa720a65d47968ae1506dcd8ad9e17ce5'],
}


def independent(report, directory, metrics):
    rows, gains, losses, opposite = [], [], [], []
    for i, run in enumerate(report['runs']):
        path = directory/run['arms']['clock']['run_id']/'results.json'
        raw = json.loads(path.read_bytes())['values']
        a, b = [{r['case']: r['value'] for r in raw if r['metric'] == key} for key in metrics]
        assert a.keys() == b.keys() and len(a) == 2048
        gaps = [a[k]-b[k] for k in a]
        wins, lost = [x for x in gaps if x > 0], [-x for x in gaps if x < 0]
        gains.extend(wins)
        losses.extend(lost)
        rows.append(dict(improved=len(wins), worsened=len(lost), tied=gaps.count(0)))
        if (len(wins)-len(lost))*sum(gaps) < 0:
            opposite.append(i)
    report['paired_change']['case_counts'] = dict(by_seed=rows, mean_gain=mean(gains),
                                                 mean_loss=mean(losses), opposite_indices=opposite)
    return report


def encode(doc):
    return json.dumps(doc, sort_keys=True, allow_nan=False, separators=(',', ':')).encode()


def measure(task, base, replay):
    copy = base/('replay' if replay else 'study')
    metrics = ['near_full', 'reverse_full'] if task == 'gate' else ['near', 'reverse']
    directory = copy/'scores'

    def read(api):
        return api.compare_saved_seed_metrics(copy/'workspace/project', directory, task, metrics,
                                              arms=['signal', 'clock'], paired_change='within-arm',
                                              expect_inventory=PINS[task][replay])

    def separate():
        return independent(read(old), directory, metrics)

    with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture:
        doc = read(v1)
    assert len(doc['runs']) == capture.call_count == 24
    expected = encode(doc)
    stats = doc['paired_change'].pop('case_counts')
    prior = encode(doc)
    assert encode(read(old)) == prior
    timings = dict(separate=[], combined=[])
    methods = dict(separate=separate, combined=lambda: read(v1))
    for i in [0, *range(6)]:
        for key in reversed(methods) if (i+replay) % 2 else methods:
            integrity._files.close()
            old_integrity._files.close()
            cpu = process_time_ns()
            start = perf_counter_ns()
            answer = encode(methods[key]())
            timings[key].append([perf_counter_ns()-start, process_time_ns()-cpu])
            assert answer == expected
    return dict(study=task, replay=replay, bytes=[len(prior), len(expected)], times_ns=timings,
                sha256=sha256(expected).hexdigest(), case_counts=stats)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    prior, gate, choice = map(Path, sys.argv[1:])
    spec = util.spec_from_file_location('prior_project', prior/'tuldok_project/__init__.py')
    module = util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    from prior_project import integrity as old_integrity, v1 as old
    for replay in (False, True):
        tasks = [('gate', gate), ('choice', choice)]
        for name, directory in reversed(tasks) if replay else tasks:
            print(json.dumps(measure(name, directory, replay)), flush=True)
