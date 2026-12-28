"""Compare extending a committed CPU sweep with reopening an Optuna study on disk."""
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
from statistics import median
import sys
import time

from scripts import benchmark_research as base
from scripts.benchmark_research import require

EXAMPLE = base.ROOT / 'examples/work-budget'
RATES = (0.002, 0.000001)
RUNGS = (20, 40, 80, 160)
ENGINES = ('tuldok', 'optuna')


def decisions(scores, previous):
    """Independent two-candidate oracle. Ties advance in both engines."""
    expected = []
    for step in RUNGS:
        if step not in scores:
            break
        keep = step not in previous or scores[step] <= previous[step]
        expected.append((step, keep))
        if not keep:
            break
    return expected


def check_extension(first, trials, expected):
    old, new = trials
    require(old == first and new['fit'] != old['fit'], 'Lost or reused the wrong fit.')
    require(new['decisions'] == expected, 'The second trial made a different decision.')
    at, keep = expected[-1]
    require(new['state'] == ('completed' if keep else 'pruned'), 'Unexpected trial outcome.')
    require(0 < new['steps'] <= 240 and new['steps'] >= at, 'Invalid final update.')
    if keep:
        require(new['steps'] == 240, 'Incomplete survivor.')
        return None
    return new['steps'] - at


def trace(folder):
    rows = [json.loads(line) for line in (folder / 'training/metrics.jsonl').read_bytes().splitlines()]
    return [(r['step'], r['loss'], r.get('val/loss')) for r in rows]


def scores(rows):
    return {step: value for step, _, value in rows if value is not None}


def control(root, rate):
    root.mkdir()
    base.write(root / 'settings.json', dict(rate=rate))
    base.invoke(root, sys.executable, EXAMPLE / 'halving_fit.py', 'settings.json', 'output', app=True)
    rows = trace(root / 'output')
    require([r[0] for r in rows] == list(range(1, 241))
            and list(scores(rows)) == list(range(20, 241, 20)), 'Incomplete direct control.')
    return rows


def optuna_fit(root, rate):
    """One process per budget increment. A pruned fit never publishes weights."""
    import optuna
    sys.path.insert(0, str(EXAMPLE))
    from halving_fit import fit

    def objective(trial):
        def report(step, value):
            trial.report(value, step)
            if trial.should_prune():
                raise optuna.TrialPruned()

        value = trial.suggest_categorical('rate', RATES)
        require(value == rate, 'Unexpected sampled learning rate.')
        return fit(dict(rate=value), root / str(trial.number), on_validation=report)

    study = optuna.create_study(storage='sqlite:///' + str(root / 'study.db'), study_name='rates',
                                direction='minimize', load_if_exists=True,
                                pruner=optuna.pruners.SuccessiveHalvingPruner(min_resource=20, reduction_factor=2))
    study.enqueue_trial(dict(rate=rate))
    study.optimize(objective, n_trials=1)


def optuna_results(root):
    import optuna
    study = optuna.load_study(storage='sqlite:///' + str(root / 'study.db'), study_name='rates')
    records = []
    for trial in study.trials:
        status = {'COMPLETE': 'completed', 'PRUNED': 'pruned'}[trial.state.name]
        folder = root / str(trial.number)
        rows = trace(folder)
        require(trial.intermediate_values == scores(rows), 'Stored scores differ from logged scores.')
        require((folder / 'weights.pt').exists() == (status == 'completed'), 'Unexpected weights.')
        points = [s for s in RUNGS if s in trial.intermediate_values]
        if status == 'pruned':
            require(trial.last_step == points[-1], 'Pruned outside a comparison point.')
        checks = [(s, status == 'completed' or s < trial.last_step) for s in points]
        records.append((trial.number, trial.params['rate'], status, checks, rows))
    return records, (study.best_params['rate'], study.best_value)


def tu(root, command, *args):
    return base.invoke(root, sys.executable, '-m', 'tuldok_project', command, 'project', *args, app=True)


def tuldok_results(root):
    report = json.loads(tu(root, 'sweep', 'extend', '--json'))
    require(report['run']['state'] == 'finished' and not report['changed'], 'Unfinished or outdated search.')
    records = []
    trials = report['trials']
    for trial in trials:
        run = trial['run_id']
        info = json.loads(tu(root, 'run', run, '--json'))
        rows = trace(Path(info['directory']) / 'output')
        recorded = scores(rows)
        require(trial['reused'] == (len(trials) == 2 and not records), 'Unexpected trial reuse.')
        require(trial['latest']['step'] == len(rows) and trial['objectives']['val/loss'] == recorded[max(recorded)],
                'Stale or missing trial observations.')
        checks = []
        for point in trial['rungs']:
            at = point['at']
            require(at == point['observed_step'] and recorded[at] == point['value'], 'Incorrect rung score.')
            checks.append((at, point['goes_on']))
        records.append((run, trial['values']['rate'], trial['state'], checks, rows))
    best = report['best']
    return records, (trials[best['number'] - 1]['values']['rate'], best['value'])


def prepare(root, rates):
    base.invoke(root.parent, sys.executable, EXAMPLE / 'halving.py', 'prepare', root, app=True)
    path = root / 'project/sweeps/extend.json'
    spec = base.read(path)
    spec['parameters'][0]['values'] = list(rates)
    spec['strategy']['min'] = RUNGS[0]
    base.write(path, spec)
    (root / '.gitignore').write_text('/products/\n/settings.local\n')
    base.invoke(root, 'git', 'init', '-q')
    revision = base.commit(root, 'Schedule one learning rate')
    tu(root, 'connect', 'cpu', sys.executable)
    return path, revision


def extend(root, engine, rates, controls):
    revisions = []
    if engine == 'tuldok':
        path, revision = prepare(root, rates)
        revisions.append(revision)
    else:
        root.mkdir()
    durations = []
    for count, rate in enumerate(rates, 1):
        if engine == 'tuldok' and count == 2:
            spec = base.read(path)
            spec['budget']['trials'] = 2
            base.write(path, spec)
            revisions.append(base.commit(root, 'Extend to two learning rates'))
        start = time.perf_counter()
        if engine == 'tuldok':
            tu(root, 'build', 'sweeps/extend', '--yes')
        else:
            base.invoke(root, sys.executable, '-c',
                        'from scripts.benchmark_halving import optuna_fit, Path, sys; '
                        'optuna_fit(Path.cwd(), float(sys.argv[1]))', str(rate), variables=dict(PYTHONPATH=str(base.ROOT)))
        durations.append(time.perf_counter() - start)
        records, winner = tuldok_results(root) if engine == 'tuldok' else optuna_results(root)
        require([item[1] for item in records] == list(rates[:count]), 'Wrong rate order.')
        trials = []
        for fit, value, state, checks, rows in records:
            require(rows == controls[value][:len(rows)], 'Training or validation differed from the direct control.')
            trials.append(dict(fit=fit, rate=value, state=state, decisions=checks, steps=len(rows),
                               trace=base.digest(rows)))
        require(winner == min(((v, scores(controls[v])[240]) for v in rates[:count]), key=lambda pair: pair[1]),
                'Different validation winner.')
        if count == 1:
            first, = trials
            require(first['state'] == 'completed' and first['steps'] == 240 and
                    first['decisions'] == decisions(scores(controls[rate]), {}), 'Unexpected first fit.')
    gap = check_extension(first, trials, decisions(scores(controls[rates[1]]), scores(controls[rates[0]])))
    return dict(first=durations[0], extension=durations[1], commits=revisions, trials=trials, winner=winner, gap=gap)


def summarize(blocks):
    summary = {}
    for label, rates in [('prune', RATES), ('keep', RATES[::-1])]:
        pairs = [block for block in blocks if tuple(block['rates']) == rates]
        require([tuple(block['order']) for block in pairs] == [ENGINES, ENGINES[::-1]], 'Missing crossover.')
        times = {engine: median(block[engine]['extension'] for block in pairs) for engine in ENGINES}
        summary[label] = dict(seconds=times, ratio=times['tuldok'] / times['optuna'],
                              gaps={engine: [block[engine]['gap'] for block in pairs] for engine in ENGINES})
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    root = parser.parse_args().destination.resolve()
    require(os.environ.get('TULDOK_DATABASE_URL'), 'Use a private test database.')
    versions = {key: metadata.version(key) for key in ('optuna', 'torch', 'numpy')}
    require(versions['torch'].endswith('+cpu'), 'Use CPU-only torch.')
    require(not root.is_relative_to(base.ROOT) and not any((p / '.git').exists() for p in root.parents),
            'Choose a new directory outside Git.')
    root.mkdir(mode=0o700)
    (root / 'home').mkdir()
    os.environ.update(HOME=str(root / 'home'), CUDA_VISIBLE_DEVICES='')
    controls = {rate: control(root / str(rate), rate) for rate in RATES}
    report = dict(versions=versions, harness=base.file_digest(Path(__file__)),
                  trainer=base.file_digest(EXAMPLE / 'halving_fit.py'), model=base.file_digest(EXAMPLE / 'fit.py'),
                  controls=[dict(rate=r, trace=base.digest(rows), validation=list(scores(rows).items()))
                            for r, rows in controls.items()], blocks=[])
    for rates in (RATES, RATES[::-1]):
        for order in (ENGINES, ENGINES[::-1]):
            block = dict(rates=rates, order=order)
            for engine in order:
                print(rates, engine, flush=True)
                block[engine] = extend(root / f"{len(report['blocks'])}-{engine}", engine, rates, controls)
            report['blocks'].append(block)
            base.write(root / 'progress.json', report)
    report['summary'] = summarize(report['blocks'])
    base.write(root / 'results.json', report)
    print(report['summary'], flush=True)


if __name__ == '__main__':
    main()
