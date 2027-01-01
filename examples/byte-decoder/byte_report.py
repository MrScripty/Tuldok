"""Locate differences between local and full attention in a pinned validation export."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean

from tuldok_project import integrity, v1


def require(ok, message):
    if not ok:
        raise ValueError(message)


def capture(root, row):
    try:
        files = integrity.verified_files(root / row['run_id'], row['content_sha256'],
                                         ['predictions.json', 'results.json'], limit=4*1024**2)
    except OSError as exc:
        raise ValueError('Check the export and rebuild validation with the byte trace evaluator.') from exc
    scores = json.loads(files['results.json'])['values']
    by_id = {r['case']: r['value'] for r in scores if r['metric'] == 'nll'}
    require(len(by_id) == len(scores) == 32, 'Expected 32 distinct byte windows.')
    return panel(json.loads(files['predictions.json']), by_id)


def panel(points, scores):
    rows = {key: {} for key in scores}
    for point in points:
        step, case = point['step'], point['case']
        target, guess = point['target'], point['prediction']
        require(case in rows and type(step) is int and 1 <= step <= 512 and step not in rows[case],
                'Unknown case, repeated or invalid step.')
        require(type(target) is int and 0 <= target < 256 and type(guess) is int and 0 <= guess < 258,
                'Expected one byte target and a decoder token.')
        for value in point['byte_nll'], point['nll']:
            require(type(value) in (int, float) and math.isfinite(value) and value >= 0, 'Invalid byte loss.')
        rows[case][step] = point
    result = {}
    for case, steps in rows.items():
        require(len(steps) in (128, 512) and sorted(steps) == list(range(1, len(steps)+1)),
                'Expected a complete 128 or 512 byte trace.')
        total = 0.0
        for step in range(1, len(steps)+1):
            total += steps[step]['byte_nll']
            require(abs(steps[step]['nll'] - total/step) <= 1e-10, 'Prefix and individual losses disagree.')
        require(steps[len(steps)]['nll'] == scores[case], 'Terminal loss differs from the recorded score.')
        result[case] = [steps[i] for i in sorted(steps)]
    return result


def describe(pairs, window):
    first = pairs[0]['full']
    cases = sorted(first)
    length = len(first[cases[0]])
    require(type(window) is int and 0 < window < length, 'Expected a shorter local window.')
    differences, summaries = [], []
    for pair in pairs:
        for arm in ('full', 'local'):
            data = pair[arm]
            require(sorted(data) == cases, 'The case IDs differ between runs.')
            for case in cases:
                require(len(data[case]) == length and
                        [p['target'] for p in data[case]] == [p['target'] for p in first[case]],
                        'Window lengths or target bytes differ between runs.')
        delta = {c: [b['byte_nll']-a['byte_nll'] for a, b in zip(pair['full'][c], pair['local'][c], strict=True)]
                 for c in cases}
        differences.append(delta)
        summaries.append(dict(seed=pair['seed'], mean=fmean(fmean(delta[c]) for c in cases),
                              inside=fmean(fmean(delta[c][:window]) for c in cases),
                              beyond=fmean(fmean(delta[c][window:]) for c in cases)))
    by_case = {c: fmean(fmean(delta[c]) for delta in differences) for c in cases}
    case = min(cases, key=lambda c: (-by_case[c], c))
    profile = [fmean(column) for column in zip(*(delta[case] for delta in differences), strict=True)]
    index = max(range(length), key=profile.__getitem__)
    details = []
    for pair, delta in zip(pairs, differences, strict=True):
        values = delta[case]
        details.append(dict(seed=pair['seed'], full=pair['full'][case][index]['prediction'],
                            local=pair['local'][case][index]['prediction'], mean=fmean(values),
                            at_position=values[index], without_position=fmean(values[:index]+values[index+1:])))
    return dict(window=window, length=length, cases=len(cases), seeds=summaries,
                mean=fmean(by_case.values()), worse=sum(v > 0 for v in by_case.values()),
                largest=dict(case=case, mean=by_case[case], step=index+1, target=first[case][index]['target'],
                             at_position=profile[index], without_position=fmean(profile[:index]+profile[index+1:]),
                             by_seed=details))


def analyse(project, root, pin):
    report = v1.compare_saved_matrix(project, root, 'design.json', expect_inventory=pin)
    require(report['metric'] == 'nll' and report['arms'] == ['full', 'local'] and
            report['benchmark'] == 'benchmarks/span-validation', 'Choose the decoder span validation study.')
    design = (project.parent / 'design.json').read_bytes()
    require(hashlib.sha256(design).hexdigest() == report['design_sha256'],
            'Use the study checkout matching the evaluated design.')
    window = json.loads(design)['arms'][1]['settings']['window']
    pairs = [dict(seed=run['seed'], **{key: capture(root, row) for key, row in run['arms'].items()})
             for run in report['runs']]
    result = describe(pairs, window)
    for row, expected in zip(result['seeds'], report['comparisons'][0]['by_seed'], strict=True):
        require(abs(row['mean'] - expected) <= 1e-10, 'Byte differences do not reproduce the matrix.')
    result.update(matrix=report['matrix_id'], revision=report['commit'], inventory=pin,
                  units='local minus full, nats per byte',
                  scope='Descriptive on the same selected validation cases and fitted models.')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('inventory', help='previously recorded SHA-256 of products.json')
    args = parser.parse_args()
    try:
        result = analyse(args.project, args.outputs, args.inventory)
    except (v1.Error, ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))
