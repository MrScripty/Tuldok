"""B22. Time sequential and concurrent local evaluator edits on disposable CPU clones."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from importlib import metadata
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time

from scripts import benchmark_research as b1

ENGINES = ('direct', 'serial', 'parallel')
STUDIES = {'byte-decoder': 'nll', 'character-flow': 'energy', 'plume-world': 'endpoint'}


def cli(root, command, *args):
    return subprocess.run([sys.executable, '-m', 'tuldok_project', command, 'project', *args],
                          check=True, cwd=root, text=True, stdout=subprocess.PIPE,
                          stdin=subprocess.DEVNULL, timeout=180).stdout


def fingerprint(directory, metric, count):
    doc = b1.read(directory / 'results.json')
    cases = [v for v in doc['values'] if v['metric'] == metric]
    expected = sorted(cases, key=lambda v: (-v['value'], v['case']))[:count]
    b1.require(len(expected) == count, 'Missing primary cases.')
    if count:
        b1.require(b1.read(directory / 'worst.json') == expected, 'Incorrect diagnostic ordering.')
    # NPZ snapshots use a fixed member timestamp in NumPy. Include all fields and images.
    files = {p.name: b1.file_digest(p) for p in directory.iterdir()
             if p.name not in ('sampling.json', 'timing.json', 'results.json', 'worst.json')}
    return b1.digest([doc['subject'], doc['benchmark'], doc['values'], files])


def inventory(root):
    products = json.loads(cli(root, 'products', '--json'))
    fits = {p['reference']: p for p in products if not p['subject']}
    scores = {p['subject']: p for p in products if p['subject']}
    b1.require(len(products) == 9 and len(fits) == 5 and len(scores) == 4, 'Expected four current evaluations.')
    return fits, scores


def direct(root, benchmark, doc, fits, target):
    run = doc['run']
    values = {'{benchmark.name}': benchmark}
    for key, spec in run['inputs'].items():
        product = fits[spec['from']]
        path = Path(product['directory']) / product['outputs'][spec['output']]['path']
        values['{inputs.' + key + '}'] = str(path)

    def score(subject):
        name = subject['name']
        output = target / name
        output.mkdir()
        arguments = dict(values)
        arguments['{subject.name}'] = name
        arguments['{subject}'] = subject['argument'].replace('{recipe}', fits[subject['recipe']]['directory'])
        arguments['{output}'] = str(output)
        argv = [sys.executable, *(arguments.get(token, token) for token in run['command'][1:])]
        subprocess.run(argv, cwd=root / 'code', env=dict(os.environ, **run['env']), check=True,
                       stdin=subprocess.DEVNULL, timeout=max(.01, deadline - time.monotonic()))

    deadline = time.monotonic() + 180
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(score, doc['subjects']))


def measure(root, metric):
    definition, = (root / 'project/benchmarks').glob('*-validation.json')
    doc = b1.read(definition)
    target = 'benchmarks/' + definition.stem
    fits, scores = inventory(root)
    fixed = {key: row['run_id'] for key, row in fits.items()}
    expected = {key: fingerprint(Path(row['directory']), metric, 0) for key, row in scores.items()}
    evaluator = root / 'code/evaluate.py'
    original = evaluator.read_text()
    durations = {name: [] for name in ENGINES}
    for index in range(3):
        for engine in ENGINES[index:] + ENGINES[:index]:
            count = index + 1
            # Change the derived ranking each round. An inert label forces reevaluation between methods.
            evaluator.write_text(original + f"""
if __name__ == '__main__':
    # {engine} comparison
    folder = Path(sys.argv[-1])
    panel = json.loads((folder / 'results.json').read_bytes())
    scores = [v for v in panel['values'] if v['metric'] == {metric!r}]
    scores.sort(key=lambda item: (-item['value'], item['case']))
    (folder / 'worst.json').write_text(json.dumps(scores[:{count}]))
""")
            revision = b1.commit(root, f'Report {count} cases for {engine}')
            out = root.parent / f'{root.name}-{index}'
            if engine == 'direct':
                out.mkdir()
                start = time.perf_counter()
                direct(root, definition.stem, doc, fits, out)
                seconds = time.perf_counter() - start
                paths = {k: out / k for k in scores}
            else:
                args = [] if engine == 'serial' else ['--evaluation-jobs', '2']
                start = time.perf_counter()
                text = cli(root, 'build', target, '--yes', *args)
                seconds = time.perf_counter() - start
                upstream, current = inventory(root)
                b1.require(fixed == {k: p['run_id'] for k, p in upstream.items()}, 'Upstream run changed.')
                launched = [line.split() for line in text.splitlines() if line.startswith('start  ')]
                b1.require(len(launched) == 4 and {row[-1] for row in launched} ==
                           {p['run_id'] for p in current.values()}, 'Unexpected run set.')
                b1.require(all(row['commit'] == revision and row['run_id'] != scores[k]['run_id']
                               for k, row in current.items()), 'Reused an earlier evaluation.')
                scores = current
                paths = {k: Path(row['directory']) for k, row in scores.items()}
            b1.require({k: fingerprint(path, metric, count) for k, path in paths.items()} == expected,
                       'Changed measurements or artifacts.')
            durations[engine].append(seconds)
            print(root.name, count, engine, seconds, flush=True)
            b1.write(root.parent / f'{root.name}-progress.json', durations)
    typical = {name: median(sample) for name, sample in durations.items()}
    return dict(seconds=durations, medians=typical, parallel_over_serial=typical['parallel']/typical['serial'],
                parallel_over_direct=typical['parallel']/typical['direct'], fingerprints=expected, reused=fixed)


def compare(base):
    report = dict(protocol='B22', python=sys.version.split()[0], torch=metadata.version('torch'),
                  cpus=sorted(os.sched_getaffinity(0)), order=ENGINES, script=b1.file_digest(Path(__file__)), studies={})
    for name, metric in STUDIES.items():
        report['studies'][name] = measure(base / name, metric)
        b1.write(base / 'b22.json', report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundles', type=Path, help='case-replay collection with one trusted study.bundle per study')
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    base = args.destination.resolve()
    b1.require(metadata.version('torch').endswith('+cpu') and os.environ.get('CUDA_VISIBLE_DEVICES') == '',
               'Choose a CPU-only interpreter and hide CUDA.')
    b1.require(not any((p / '.git').exists() for p in base.parents), 'Choose a new directory outside Git.')
    base.mkdir(mode=0o700)
    for name in STUDIES:
        folder = base / name
        subprocess.run(['git', 'clone', '--quiet', args.bundles / name / 'study.bundle', folder], check=True)
        cli(folder, 'connect', 'python', sys.executable)
        panel, = (folder / 'project/benchmarks').glob('*-validation.json')
        cli(folder, 'build', 'benchmarks/' + panel.stem, '--yes')
    compare(base)
