"""Check W12 on three rebuilt quick studies against the original B10 case exports."""
import json
from pathlib import Path
import sys

from tuldok_project import v1


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def check(client, root, original):
    runs = client.call('runs')
    products = client.call('products')['products']
    archived = {p['subject']: p for p in read(original / 'products.json')['products'] if p['subject']}
    current = {p['subject']: p for p in products if p['subject']}
    fits = {p['reference']: p['run_id'] for p in products if not p['subject']}
    require(len(products) == 9 and len(current) == 4 and current.keys() == archived.keys(), 'Unexpected products.')
    design = (root / 'design.json').read_text()
    target = json.loads(design)['name'] + '-validation'
    report = client.call('matrix_report', benchmark=target, design_text=design)
    require(report['complete'] and report['seeds'] == [17, 29], 'Expected two complete pairs.')
    arm, = report['comparisons']
    comparison = report['comparisons'][arm]
    require(comparison['benchmark']['metric']['better'] == 'lower', 'Expected lower scores to be better.')
    raw, count = {}, 0
    for name, item in current.items():
        values = read(Path(item['directory']) / 'results.json')['values']
        require(values == read(original / archived[name]['run_id'] / 'results.json')['values'], 'Replay changed.')
        count += len(values)
        selected = [v for v in values if v['metric'] == report['metric']]
        raw[name] = {v['case']: v['value'] for v in selected}
        require(len(raw[name]) == len(selected) > 0, 'Expected one row per case.')
    keys = next(iter(raw.values())).keys()
    require(all(rows.keys() == keys for rows in raw.values()), 'Panel changed.')
    pairs = []
    for seed, pair in zip(report['seeds'], comparison['pairs'], strict=True):
        names = [f"{report['name']}-{side}-s{seed}" for side in [report['control'], arm]]
        for name, side in zip(names, ['baseline', 'candidate'], strict=True):
            expected = current[name]['run_id'], fits['recipes/' + name]
            require((pair[side]['run'], pair[side]['fit']['run']) == expected, 'Different producers.')
        pairs.append(names)
    differences = {key: [raw[b][key] - raw[a][key] for a, b in pairs] for key in keys}
    worse = [k for k, ds in differences.items() if sum(ds) > 0]
    mixed = [k for k, (a, b) in differences.items() if a < 0 < b or b < 0 < a]
    hidden = [k for k in mixed if k not in worse]
    every = sum(a > 0 and b > 0 for a, b in differences.values())
    result = report['regressions'][arm]
    check = result['seed_agreement']
    require((result['cases'], result['worse'], check['worse_every_seed'], check['mixed'], check['hidden']) ==
            (len(keys), len(worse), every, len(mixed), len(hidden)), 'Wrong counts.')
    inspected = 0
    for group, ordered in [(result, sorted(worse, key=lambda k: (-sum(differences[k]), k))),
                           (check, sorted(hidden, key=lambda k: (-max(differences[k]), k)))]:
        for example, key in zip(group['examples'], ordered[:5], strict=True):
            ds = differences[key]
            require((example['case'], example['difference'], example['paired_differences']) ==
                    (key, sum(ds) / 2, ds), 'Wrong rank or change.')
            if group is check:
                require(ds[example['worst_index']] == max(ds), 'Selected a different seed.')
            for a, b in pairs:
                left, right = current[a]['run_id'], current[b]['run_id']
                detail = client.call('inspect_cases', benchmark=target, metric=report['metric'], case=key,
                                     case_group='', baseline=a, subject=b, baseline_run=left, run=right)
                row, = detail['rows']
                require((row['case'], row['baseline'], row['value']) == (key, raw[a][key], raw[b][key]), 'Wrong row.')
                require([side['lineage'][0]['run'] for side in (detail['comparison'], detail)] == [left, right],
                        'Wrong evaluation runs.')
                inspected += 1
    require(client.call('runs') == runs, 'Inspection changed run history.')
    return dict(arm=arm, control=report['control'], metric=report['metric'], matched_values=count, inspected=inspected,
                cases=len(keys), worse_mean=len(worse), worse_every_seed=every, mixed=len(mixed), hidden=len(hidden),
                hidden_examples=check['examples'])


if __name__ == '__main__':
    base, saved = map(Path, sys.argv[1:])
    studies = {}
    for name in ['byte-decoder', 'character-flow', 'plume-world']:
        with v1.Project(base / name / 'project') as client:
            studies[name] = check(client, base / name, saved / name / 'outputs')
    print(json.dumps(studies, indent=2, allow_nan=False))
