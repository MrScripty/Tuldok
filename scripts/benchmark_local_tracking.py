"""Compare local diagnosis on trusted, newly built quick validation projects.

Run as a module. The separate reader processes time imports and first access
as well as repeated queries against an open client. Only registration copies
data into MLflow. No tracking service or external account is used.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time


READERS = ('python', 'mlflow', 'tuldok')
SEEDS = ('17', '29')
REQUESTS = SEEDS + SEEDS + SEEDS + ('17',)
STUDIES = {'byte-decoder': ('nll', 32), 'character-flow': ('energy', 10), 'plume-world': ('endpoint', 12)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def verified(path, digest):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, 'Result bytes changed.')
    return data


def rank(task, panels):
    """The same postprocessing for an indexed JSON file or a tracked MLflow artifact."""
    scores = []
    for arm, data in zip(task['arms'], panels, strict=True):
        result = json.loads(data)
        require(result['subject'] == arm and 'benchmarks/' + result['benchmark'] == task['benchmark'],
                'Wrong subject or benchmark.')
        values = {}
        for row in result['values']:
            if row['metric'] == task['metric']:
                case, value = row['case'], row['value']
                require(case and not row.get('group') and case not in values and type(value) in (int, float)
                        and math.isfinite(value), 'Expected one finite primary value per case.')
                values[case] = value
        scores.append(values)
    left, right = scores
    require(len(left) == task['count'] and left.keys() == right.keys(), 'Unmatched cases.')
    rows = [[k, left[k], right[k], right[k] - left[k]] for k in left]
    require(all(math.isfinite(row[-1]) for row in rows), 'Unrepresentable change.')
    return sorted(rows, key=lambda row: (-row[-1], row[0]))


def check_answer(expected, actual):
    require(expected == actual, 'Changed case, value, rank or producer.')


def local_client(folder):
    from mlflow.tracking import MlflowClient
    uri = 'sqlite:///' + str(folder / 'tracking.db')
    return MlflowClient(tracking_uri=uri, registry_uri=uri)


def register(folder, records):
    """Use a dedicated experiment for each study, with one exact artifact per subject."""
    start = time.perf_counter()
    write(folder / 'index.json', records)
    index_seconds = time.perf_counter() - start
    start = time.perf_counter()
    client = local_client(folder)
    experiment = client.create_experiment(folder.name, artifact_location=(folder / 'artifacts').as_uri())
    for seed, pair in records.items():
        for item in pair:
            tags = {k: v for k, v in item.items() if k != 'path'}
            run = client.create_run(experiment, tags=dict(tags, seed=seed))
            client.log_artifact(run.info.run_id, item['path'])
            client.set_terminated(run.info.run_id)
    return experiment, dict(python=index_seconds, mlflow=time.perf_counter() - start)


def tracked(client, experiment, seed, task):
    runs = client.search_runs([experiment], f"tags.seed = '{seed}'", max_results=3)
    require(len(runs) == 2 and all(r.info.status == 'FINISHED' for r in runs), 'Missing or ambiguous pair.')
    items = {r.data.tags['subject']: r for r in runs}
    require(set(items) == set(task['arms']), 'Wrong tracked subjects.')
    for arm in task['arms']:
        run = items[arm]
        path = client.download_artifacts(run.info.run_id, 'results.json')
        yield dict(run.data.tags, path=path)


def query(reader, folder, spec, client, seed):
    task = spec['tasks'][seed]
    if reader == 'tuldok':
        left, right = task['arms']
        page = client.compare(task['benchmark'], right, left, task['metric'], rank='regression')
        require(page['total'] == len(page['rows']) == task['count'],
                'Incomplete comparison.')
        producers = []
        for arm, side in ((left, page['comparison']), (right, page)):
            lineage = {entry['reference']: entry['run'] for entry in side['lineage']}
            producers.append([lineage['recipes/' + arm], lineage[task['benchmark']]])
        rows = [[r['case'], r['baseline'], r['value'], r['difference']] for r in page['rows']]
    else:
        if reader == 'mlflow':
            items = list(tracked(client, spec['experiment'], seed, task))
        else:
            items = read(folder / 'index.json')[seed]
        producers = [[item['fit'], item['evaluation']] for item in items]
        rows = rank(task, [verified(Path(item['path']), item['digest']) for item in items])
    return dict(producers=producers, rows=rows)


def measure(reader, folder):
    from contextlib import ExitStack
    spec = read(folder / 'tasks.json')
    with ExitStack() as stack:
        client = None
        if reader == 'mlflow':
            client = local_client(folder)
        elif reader == 'tuldok':
            from tuldok_project import v1
            client = stack.enter_context(v1.Project(spec['project']))
        results = []
        for seed in REQUESTS:
            start = time.perf_counter()
            answer = query(reader, folder, spec, client, seed)
            end = time.perf_counter()
            if not results:
                first = end
            results.append(dict(answer=answer, seconds=end - start))
    return dict(first=first, results=results)


def inventory(project):
    from tuldok_project import v1
    with v1.Project(project) as client:
        runs = client.call('runs', limit=500)['runs']
        products = client.call('products')['products']
    require(len(products) == len(runs) == 9 and all(r['state'] == 'succeeded' for r in runs)
            and {p['run_id'] for p in products if not p['scratch']} == {r['id'] for r in runs},
            'Expected a fresh committed quick study with nine completed runs.')
    return {r['id']: r for r in runs}, {(p['reference'], p['subject']): p for p in products}


def snapshot(root):
    """Join original run inputs to the raw evaluation files independently of all three readers."""
    design = read(root / 'design.json')
    project = root / 'project'
    runs, products = inventory(project)
    metric, count = STUDIES[root.name]
    name = design['name']
    benchmark = f'benchmarks/{name}-validation'
    definition = read(project / (benchmark + '.json'))
    require(design['metric'] == metric and design['seeds'] == [17, 29] and len(design['arms']) == 2
            and any(m['id'] == metric and m['better'] == 'lower' for m in definition['metrics']),
            'Expected the original lower-is-better quick validation design.')
    tasks, records, answers = {}, {}, {}
    for seed in SEEDS:
        arms = [f"{name}-{a['name']}-s{seed}" for a in design['arms']]
        tasks[seed] = dict(metric=metric, benchmark=benchmark, count=count, arms=arms)
        pair, values, producers = [], [], []
        for arm in arms:
            product = products[benchmark, arm]
            evaluation = product['run_id']
            fit = runs[evaluation]['inputs']['{recipe}']['run_id']
            require(runs[fit]['reference'] == 'recipes/' + arm, 'Unexpected producer.')
            path = Path(product['directory']) / 'results.json'
            data = path.read_bytes()
            rows = [r for r in json.loads(data)['values'] if r['metric'] == metric]
            require(len(rows) == count == len({r['case'] for r in rows}), 'Missing or duplicate source case.')
            values.append(sorted(rows, key=lambda r: r['case']))
            producers.append([fit, evaluation])
            pair.append(dict(subject=arm, fit=fit, evaluation=evaluation, path=str(path),
                             digest=hashlib.sha256(data).hexdigest()))
        expected = []
        for left, right in zip(*values, strict=True):
            require(left['case'] == right['case'], 'Cases differ between fits.')
            expected.append([left['case'], left['value'], right['value'], right['value'] - left['value']])
        expected.sort(key=lambda r: r[3], reverse=True)
        answers[seed] = dict(rows=expected, producers=producers)
        records[seed] = pair
    return tasks, records, answers, sorted(runs)


def trial(reader, folder, answers):
    # CPython on Linux uses the same monotonic performance clock across processes.
    command = [sys.executable, '-m', 'scripts.benchmark_local_tracking', str(folder), '--reader', reader]
    start = time.perf_counter()
    result = json.loads(subprocess.check_output(command, timeout=90))
    cold = result['first'] - start
    warm = []
    for seed, item in zip(REQUESTS, result['results'], strict=True):
        check_answer(answers[seed], item['answer'])
        warm.append(item['seconds'])
    return dict(reader=reader, first=cold, warm=warm[1:])


def summary(trials):
    order = [r for i in range(3) for r in READERS[i:] + READERS[:i]]
    require([r['reader'] for r in trials] == order, 'Unexpected order or missing process.')
    for row in trials:
        require(len(row['warm']) == 6 and all(math.isfinite(t) and 0 < t < 90 for t in [row['first'], *row['warm']]),
                'Incomplete or invalid timing.')
    report = {}
    for phase in ('first', 'warm'):
        seconds = {reader: median((r['first'] if phase == 'first' else median(r['warm']))
                                  for r in trials if r['reader'] == reader) for reader in READERS}
        fastest = min(seconds['python'], seconds['mlflow'])
        report[phase] = dict(seconds=seconds, win=seconds['tuldok'] <= 0.90 * fastest)
    return report


def compare(root, folder):
    tasks, records, answers, before = snapshot(root)
    folder.mkdir()
    experiment, setup = register(folder, records)
    write(folder / 'tasks.json', dict(project=str(root / 'project'), tasks=tasks, experiment=experiment))
    trials = []
    for i in range(3):
        for reader in READERS[i:] + READERS[:i]:
            trials.append(trial(reader, folder, answers))
    require(snapshot(root) == (tasks, records, answers, before), 'Runs or source measurements changed.')
    result = {}
    for seed, answer in answers.items():
        rows = answer['rows']
        result[seed] = dict(producers=answer['producers'], count=len(rows),
                            worse=sum(r[3] > 0 for r in rows), worst=rows[0] if rows[0][3] > 0 else None,
                            digest=hashlib.sha256(json.dumps(rows, allow_nan=False).encode()).hexdigest())
    return dict(registration=setup, cases=result, trials=trials, summary=summary(trials))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--projects', type=Path, help='Parent of three disposable quick projects')
    mode.add_argument('--reader', choices=READERS, help=argparse.SUPPRESS)
    args = parser.parse_args()
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == '', 'Hide CUDA before running the benchmark.')
    os.environ.update(MLFLOW_DISABLE_TELEMETRY='true', MLFLOW_ENABLE_ARTIFACTS_PROGRESS_BAR='false')
    folder = args.folder.resolve()
    if args.reader:
        print(json.dumps(measure(args.reader, folder), allow_nan=False))
        return

    from importlib.metadata import version
    folder.mkdir(mode=0o700)
    studies = {}
    for name in STUDIES:
        studies[name] = compare(args.projects.resolve() / name, folder / name)
        write(folder / (name + '.json'), studies[name])
        print(name, studies[name]['summary'], flush=True)
    write(folder / 'results.json', dict(mlflow=version('mlflow-skinny'), studies=studies))


if __name__ == '__main__':
    main()
