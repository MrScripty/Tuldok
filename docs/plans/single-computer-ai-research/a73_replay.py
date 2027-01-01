"""Check F18 saved case ranks and replay common suffixes on trusted local exports."""
import json
import math
from pathlib import Path
import sys

import numpy as np

from tuldok_project import v1


def losses(states, actions):
    position, speed = states.astype(float).T
    result = []
    for command in actions.astype(float).T:
        speed = .9 * speed + .045 * command
        position = position + speed
        result.append(position**2 + .4 * speed**2 + .002 * command**2)
    return np.stack(result, axis=1)


def panel(data, number, before, scores):
    def read(field):
        return data[f'{number}_{field}'][:512]

    states = read('states')
    a, b = read(before+'_actions'), read('lookahead_actions')
    base = losses(states, read('zero')).sum(1)
    original, changed = losses(states, a), losses(states, b)
    ids = [f'p{number}-{i}' for i in range(512)]
    for key, path in [(before, original), ('lookahead', changed)]:
        actual = [scores[key, case] for case in ids]
        np.testing.assert_allclose(base-path.sum(1), actual, atol=1e-5, rtol=0)

    first = np.where(a != b, np.arange(10), 10).min(1)
    early = np.arange(10) < first[:, None]+2
    held_a = losses(states, np.where(early, b, a))
    held_b = losses(states, np.where(early, a, b))
    difference = original-changed
    assert np.all(difference[np.arange(10) < first[:, None]] == 0)
    return {case: dict(step=int(first[i])+1, baseline=a[i].tolist(), lookahead=b[i].tolist(),
                       first_two=float(difference[i, early[i]].sum()), later=float(difference[i, ~early[i]].sum()),
                       baseline_suffix=float((original[i]-held_a[i]).sum()),
                       lookahead_suffix=float((held_b[i]-changed[i]).sum()))
            for i, case in enumerate(ids) if first[i] < 10}


def contrast(project, outputs, run, before):
    report = v1.compare_saved_cases(project, outputs, 'lookahead', run['subject'], None, 'lookahead',
                                    baseline_metric=before)
    assert report['evaluation']['run_id'] == run['run_id']
    assert report['evaluation']['content_sha256'] == run['content_sha256']
    root = outputs/run['run_id']
    values = json.loads((root/'results.json').read_bytes())['values']
    scores = {(v['metric'], v['case']): v['value'] for v in values}
    assert len(scores) == len(values) == 4*2048
    events = {}
    with np.load(root/'episodes.npz', allow_pickle=False) as data:
        for number in range(717201, 717205):
            events.update(panel(data, number, before, scores))
    changes = {case: value-scores[before, case] for (metric, case), value in scores.items() if metric == 'lookahead'}
    assert math.fsum(changes.values()) < 0
    ranking = report['ranking']
    assert ranking['complete'] and ranking['omitted'] == 2048-20
    signs = dict(regressed=0, improved=0, tied=0)
    for case, delta in changes.items():
        signs['regressed' if delta < 0 else 'improved' if delta > 0 else 'tied'] += 1
        if case not in events:
            assert delta == 0
        else:
            event = events[case]
            assert abs(delta-event['first_two']-event['later']) <= 1e-5
    assert all(ranking['counts'][k] == n for k, n in signs.items())
    worst = sorted(changes, key=lambda case: (changes[case], case))[:20]
    for row, case in zip(ranking['rows'], worst, strict=True):
        assert row == dict(case=case, group='', candidate=scores['lookahead', case],
                           baseline=scores[before, case], difference=changes[case])

    controls = dict(both_lost=0, both_gained=0, mixed=0, near_zero=0)
    for case, delta in changes.items():
        if delta < 0:
            a, b = events[case]['baseline_suffix'], events[case]['lookahead_suffix']
            if min(abs(a), abs(b)) <= 1e-8:
                controls['near_zero'] += 1
            elif max(a, b) < 0:
                controls['both_lost'] += 1
            elif min(a, b) > 0:
                controls['both_gained'] += 1
            else:
                controls['mixed'] += 1
    return dict(before=before, mean=math.fsum(changes.values())/2048, **signs, controls=controls,
                top_20=worst, worst=dict(case=worst[0], difference=changes[worst[0]], **events[worst[0]]))


def inspect(copy):
    outputs = copy/'outputs'
    verified = v1.verify_saved_benchmark_inputs(outputs, 'lookahead')
    runs = {r['subject']: r for r in verified['products'] if r['run_id'] in verified['roots']}
    assert len(runs) == 64
    result = {}
    for seed in (202, 228, 208, 214, 224):
        run = runs[f'timing-clock-{seed}']
        result[seed] = contrast(copy/'workspace/project', outputs, run, 'cheap' if seed in (202, 228) else 'intact')
    assert v1.verify_saved_benchmark_inputs(outputs, 'lookahead') == verified
    return result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to check the replay.')
    first, second = map(inspect, map(Path, sys.argv[1:]))
    assert first == second
    print(json.dumps(first, indent=2, allow_nan=False))
