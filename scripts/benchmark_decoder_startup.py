"""Time installed CPU trainers using a trusted local benchmark_recovery directory and an offline uv cache."""
import argparse
from itertools import permutations
import json
import os
from pathlib import Path
import resource
import shutil
from statistics import median
import sys
from time import perf_counter

from scripts import benchmark_checkpoint_budget, benchmark_decoder, benchmark_research as base, benchmark_restarts
from scripts.profile_decoder import pressure
from tuldok_log import checkpoints

PACKAGES = """filelock==4.6.1
fsspec==2026.9.0
jinja2==3.1.6
markupsafe==3.0.3
mpmath==1.3.0
networkx==3.7
numpy==2.3.5
pillow==12.3.0
safetensors==0.8.0
setuptools==78.1.0
sympy==1.14.0
torch==2.14.0+cpu
typing-extensions==4.16.0
"""
MODES = ('ordinary', 'compiled', 'direct')


def install(project, cache):
    folder = project / 'environments'
    definition = base.read(folder / 'python.json')
    definition['install'] = dict(requirements='requirements.txt', index_urls=['https://download.pytorch.org/whl/cpu'])
    (project.parent / 'code/requirements.txt').write_text(PACKAGES)
    tools, records = {}, {}
    env = dict(UV_OFFLINE='1', UV_LINK_MODE='copy', UV_PYTHON_DOWNLOADS='never', UV_NO_CONFIG='1',
               UV_CACHE_DIR=str(cache))
    for mode in MODES[:2]:
        base.write(folder / f'{mode}.json', definition)
    for mode in MODES[:2]:
        options = ['--compile-bytecode'] if mode == 'compiled' else []
        args = (sys.executable, '-m', 'tuldok_project', 'set-up', project, mode, '--json', *options)
        preview = json.loads(base.invoke(project.parent, *args, '--dry-run', app=True, variables=env))
        start = perf_counter()
        result = json.loads(base.invoke(project.parent, *args, app=True, variables=env))
        seconds = perf_counter() - start
        base.require(result['ok'] and result['commands'] == preview['commands'], 'Installation differed from preview.')
        tools[mode] = python = Path(result['interpreter'])
        found = base.invoke(project.parent, 'uv', 'pip', 'freeze', '--python', python, '--quiet', variables=env)
        base.require(sorted(found.lower().splitlines()) == PACKAGES.splitlines(), 'Unexpected installed packages.')
        site = python.parents[1] / 'lib/python3.12/site-packages'
        files = [p.stat().st_size for p in site.rglob('*.pyc')]
        records[mode] = dict(seconds=seconds, files=len(files), size=sum(files))
        print(mode, records[mode], flush=True)
    base.require(records['compiled']['size'] > records['ordinary']['size'], 'No distinct package caches.')
    tools['direct'] = tools['compiled']
    return tools, records


def prepare(root, recovery):
    template, jobs, _, _ = base.prepare(root, 'byte-decoder', 'reference', None)
    sources = benchmark_checkpoint_budget.sources(template)
    original = base.read(benchmark_decoder.REFERENCE)['studies']['byte-decoder']
    expected = benchmark_decoder.verified_reference(sources, original)
    products = recovery / 'direct/products'
    dirs = {name: products / name for name in ('data', 'fit')}
    observed, _ = base.verify_fit(dirs, jobs, 'tokens')
    base.require(all(expected['fingerprint'][key] == value for key, value in observed.items()),
                 'Control does not match the reference decoder.')
    saved = base.read(recovery / 'report.json')['selection']
    parent, = (recovery / 'tuldok/products').glob('*/runs/' + saved['run'] + '/output')
    item = checkpoints.inspect_checkpoint(parent, 24)
    base.require(item.run_id == saved['run'] and item.identity == saved['identity'] and saved['step'] == 24
                 and item.sha256 == observed['checkpoint'], 'Wrong managed checkpoint.')
    checkpoints.stage_checkpoint(parent, root, item)
    direct = benchmark_restarts.publish(root, 24, item.compatibility,
                                        lambda path: shutil.copyfile(dirs['fit'] / 'state.pt', path / 'state.pt'))
    base.write(root / 'spec.json', dict(identity=item.identity, direct=direct, settings=jobs['fit']['settings']))
    shutil.copyfile(dirs['data'] / 'train.bin', root / 'train.bin')
    trace = [json.loads(line) for line in (dirs['fit'] / 'trace.jsonl').read_text().splitlines()]
    return sources, observed, trace[24:27]


def worker(mode, started):
    root = Path.cwd()
    sys.path.insert(0, str(root / 'template/code'))
    import train

    imported = perf_counter()
    spec = base.read(root / 'spec.json')
    fit = train.Fit(spec['settings'], root / 'train.bin')
    direct = mode == 'direct'
    trainer = benchmark_restarts.Trainer(fit, 'pytorch' if direct else 'tuldok', root)
    train.torch.manual_seed(987654)
    built = perf_counter()
    trainer.restore(spec['direct'] if direct else spec)
    restored = perf_counter()
    rows = [fit.update(None)]
    first = perf_counter()
    rows.extend(fit.update(None) for _ in range(2))
    print(json.dumps(dict(mode=mode, startup=imported-started, construction=built-imported, restore=restored-built,
                          update=first-restored, first=first-started, past=perf_counter()-started,
                          peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          python=sys.version.split()[0], trace=rows)))


def measure(root, recovery, cache):
    root.mkdir(mode=0o700)
    sources, observed, trace = prepare(root, recovery)
    tools, installs = install(root / 'template/project', cache)
    result = dict(sources=sources, control=observed, trace=trace, packages=PACKAGES.splitlines(), installs=installs,
                  uv=base.invoke(root, 'uv', '--version').strip(), affinity=sorted(os.sched_getaffinity(0)),
                  script=base.file_digest(Path(__file__)), trials=[])
    code = ('import sys; sys.path.insert(0,sys.argv[1]); from scripts.benchmark_decoder_startup import worker; '
            'worker(sys.argv[2], float(sys.argv[3]))')
    for order in permutations(MODES):
        for mode in order:
            initial = pressure()
            record = json.loads(base.invoke(root, tools[mode], '-IB', '-c', code, base.ROOT, mode, str(perf_counter())))
            base.require(record.pop('trace') == trace and record['mode'] == mode, 'Resumed updates diverged.')
            result['trials'].append(dict(record, initial=initial))
            base.write(root / 'progress.json', result)
            print(mode, record['first'], flush=True)
    base.require(not list((root / 'template/code').rglob('*.pyc')), 'Study code was cached.')
    result['median'] = {mode: median(row['first'] for row in result['trials'] if row['mode'] == mode)
                        for mode in MODES}
    base.write(root / 'report.json', result)
    print(result['median'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('recovery', type=Path)
    parser.add_argument('cache', type=Path)
    args = parser.parse_args()
    target = args.destination.resolve()
    base.require(os.environ.get('TULDOK_DATABASE_URL') and not target.is_relative_to(base.ROOT)
                 and not target.is_relative_to(args.recovery.resolve()), 'Use a new external folder and disposable DB.')
    measure(target, args.recovery.resolve(), args.cache.resolve(strict=True))
