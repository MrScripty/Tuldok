"""Prepare a new CPU project or check its completed searches. See README.md."""
import argparse
from importlib import metadata
import json
from pathlib import Path
import shutil
import sys

from tuldok_project import v1

HERE = Path(__file__).resolve().parent
RATES = [0.002, 0.000001]
SCORE = 'val/loss'


def prepare(root):
    version = metadata.version('torch')
    if not version.endswith('+cpu'):
        raise SystemExit('Use CPU-only PyTorch for this example.')
    root.mkdir()
    code = root / 'code'
    code.mkdir()
    for file in ('fit.py', 'halving_fit.py'):
        shutil.copyfile(HERE / file, code / file)
    shutil.copytree(HERE.parents[1] / 'tuldok_log', code / 'tuldok_log', ignore=shutil.ignore_patterns('__pycache__'))
    project = root / 'project'
    v1.initialize(project, 'Attention learning rates', code_root='../code')

    def write(kind, name, **fields):
        path = project / (kind + 's') / (name + '.json')
        path.parent.mkdir(exist_ok=True)
        doc = dict(format='tuldok_definition_v1', kind=kind, title=name, **fields)
        path.write_text(json.dumps(doc, indent=2) + '\n', encoding='utf-8')

    write('environment', 'cpu', device='cpu', packages={'torch': version},
          python=f'{sys.version_info.major}.{sys.version_info.minor}')
    write('recipe', 'attention', run=dict(
        command=['python', 'halving_fit.py', '{settings}', '{output}'], environment='environments/cpu',
        settings=dict(rate=RATES[0]), resources=dict(cpu_threads=1, wall_hours=0.05),
        outputs=dict(weights=dict(path='weights.pt', role='weights')), sources=['fit.py', 'halving_fit.py', 'tuldok_log']))
    rule = dict(kind='halving', seed=1, metric=SCORE, better='lower', min=10, factor=2, observation='exact')
    for name, strategy, count in [('control', dict(kind='random', seed=1), 2), ('fresh', rule, 2), ('extend', rule, 1)]:
        write('sweep', name, recipe='recipes/attention', parameters=[dict(path='rate', values=RATES)],
              strategy=strategy, objectives=[dict(metric=SCORE, better='lower')], budget=dict(trials=count))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def curves(project, trial):
    data = project.call('training_series', run=trial['run_id'], series=[dict(name='loss'), dict(name=SCORE)])
    steps = trial['latest']['step']
    result = {}
    for item, every in zip(data['series'], [1, 20], strict=True):
        require(item['size'] == 1 and not item['nonfinite'], 'Expected unaggregated finite scores.')
        points = [(row[0], row[3]) for row in item['buckets']]
        require(points and [s for s, _ in points] == list(range(every, steps + 1, every)),
                'Missing or extra observations.')
        result[item['name']] = points
    require(result[SCORE][-1][1] == trial['objectives'][SCORE], 'Recorded objective differs from the log.')
    return result


def verify(root):
    folder = root / 'project'
    earlier = json.loads((root / 'first.json').read_bytes())
    old = v1.sweep(folder, 'extend', run=earlier['run']['id'])
    require(old['changed'] and old['run'] == earlier['run'] and old['trials'] == earlier['trials'],
            'Expected a changed budget and an intact first fit.')
    reports = {name: v1.sweep(folder, name) for name in ('control', 'fresh', 'extend')}
    reports['first'] = earlier
    summary = {}
    baseline = {}
    with v1.Project(folder) as project:
        for name, report in reports.items():
            trials = report['trials']
            require(report['run']['state'] == 'finished' and not report['changed'], f'Inspect {name} before comparing.')
            require([t['values']['rate'] for t in trials] == (RATES[:1] if name == 'first' else RATES),
                    f'{name} did not run the intended schedule.')
            require([t['reused'] for t in trials] == ([True, False] if name == 'extend' else [False] * len(trials)),
                    f'Unexpected reuse in {name}.')
            rows = []
            for t in trials:
                rate = t['values']['rate']
                scores = curves(project, t)
                if name == 'control':
                    require(t['state'] == 'completed' and t['latest']['step'] == 240, 'Incomplete control.')
                    baseline[rate] = scores
                for metric, points in scores.items():
                    require(points == baseline[rate][metric][:len(points)], f'{name} differs on {metric}.')
                decisions = [{k: r[k] for k in ('at', 'observed_step', 'value', 'n', 'kept', 'goes_on')}
                             for r in t['rungs']]
                rows.append(dict(rate=rate, fit=t['run_id'], state=t['state'], reused=t['reused'],
                                 logged_steps=t['latest']['step'], decisions=decisions,
                                 missed=[r['at'] for r in t['latest'].get('skipped_rungs', [])],
                                 validation=scores[SCORE]))
            summary[name] = dict(id=report['run']['id'], seconds=report['run']['seconds'], trials=rows,
                                 winner=report['best'], new_steps=sum(t['logged_steps'] for t in rows if not t['reused']))
    print(json.dumps(summary, indent=2, allow_nan=False))
    for name, result in summary.items():
        winner = result['winner']
        require(winner and winner['number'] == 1 and winner['value'] == baseline[RATES[0]][SCORE][-1][1],
                f'{name} did not select the expected final validation score.')
    launches = [t['fit'] for result in summary.values() for t in result['trials'] if not t['reused']]
    require(len(set(launches)) == 6, 'Expected six distinct fit IDs.')
    fresh, extended = (summary[name]['trials'] for name in ('fresh', 'extend'))
    require(extended[0]['fit'] == summary['first']['trials'][0]['fit'], 'First fit was replaced.')
    for index, (a, b) in enumerate(zip(fresh, extended, strict=True)):
        require(a['decisions'] == b['decisions'], 'The extension changed a decision.')
        expected = [(20, 2, 1, False)] if index else [(s, 1, 1, True) for s in (20, 40, 80, 160)]
        for t in (a, b):
            observed = [(r['at'], r['n'], r['kept'], r['goes_on']) for r in t['decisions']]
            require(t['missed'] == [10] and observed == expected, 'Unexpected comparison or missed step.')
            for point in t['decisions']:
                require(point['at'] == point['observed_step'] and dict(t['validation'])[point['at']] == point['value'],
                        'A decision used the wrong observation.')
    for rows in (fresh, extended):
        require(rows[0]['state'] == 'completed' and rows[0]['logged_steps'] == 240, 'Incomplete first fit.')
        require(rows[1]['state'] == 'pruned' and rows[1]['logged_steps'] < 240, 'No observed early stop.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'verify'))
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    (prepare if args.action == 'prepare' else verify)(args.directory.resolve())
