"""Compare staged recovery and verified in-place readers on a trusted B48 CPU archive."""
from importlib.metadata import version
import os
from pathlib import Path
import resource
from statistics import median
import sys
import tempfile
from time import perf_counter

from scripts import benchmark_checkpoint_budget as budget, benchmark_research as base
from scripts.benchmark_restarts import Trainer
from scripts.profile_decoder import pressure
from tuldok_log import checkpoints

METHODS = ('managed', 'managed_empty', 'pytorch', 'pytorch_empty', 'accelerate', 'accelerate_empty')
CLOCKS = ('restored', 'first', 'caught_up', 'progress')
REFERENCE = base.ROOT/'docs/plans/single-computer-ai-research/b48-starts.json'


def launches():
    for name in METHODS:
        yield 0, name
    for offset in range(6):
        for position in (0, 1, 5, 2, 4, 3):
            yield offset + 1, METHODS[(offset + position) % 6]


def prepare(root, output):
    """Export the verified PyTorch state for Accelerate without training again."""
    sys.path.insert(0, str(root/'template/code'))
    import train

    spec = base.read(root/'restore.json')
    fit = train.Fit(spec['settings'], root/'train.bin')
    direct = Trainer(fit, 'pytorch', root)
    direct.restore(spec['receipt'])
    expected = direct.state()
    converted = Trainer(fit, 'accelerate', output)
    base.require(converted.state() == expected, 'Accelerate preparation changed the training state.')
    receipt = converted.save()
    base.require(converted.state() == expected, 'Saving changed the training state.')
    base.write(output/'converted.json', dict(receipt=receipt, state=expected))


def worker(root, output, attempt, name, started):
    sys.path.insert(0, str(root/'template/code'))
    import torch
    import train

    spec = base.read(root/'restore.json')
    cfg = spec['settings']
    if name.endswith('_empty'):
        # Each launch owns its interpreter. Only change allocation before loading the saved parameters.
        original = train.Decoder

        def allocate(settings):
            with torch.device('meta'):
                model = original(settings)
            return model.to_empty(device='cpu')

        train.Decoder = allocate

    engine = name.split('_')[0]
    if engine == 'managed':
        fit = train.Fit(cfg, root/'train.bin', resume=(attempt, 24, spec['identity']), output=attempt)
    else:
        fit = train.Fit(cfg, root/'train.bin')
        folder = root if engine == 'pytorch' else output
        receipt = spec['receipt'] if engine == 'pytorch' else base.read(output/'converted.json')['receipt']
        Trainer(fit, engine, folder).restore(receipt)
    clocks = dict(restored=perf_counter() - started)
    trace = []
    for key in CLOCKS[1:]:
        trace.append(fit.update(None))
        clocks[key] = perf_counter() - started
    state = Trainer(fit, 'pytorch', root).state()
    base.write(attempt/'result.json', dict(name=name, trace=trace, state=state, clocks=clocks,
                                           peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))


def run(root, output, block, name):
    with tempfile.TemporaryDirectory(dir=output) as path:
        attempt = Path(path)
        before = pressure()
        start = perf_counter()
        if name.startswith('managed'):
            item = checkpoints.inspect_checkpoint(root, 24)
            checkpoints.stage_checkpoint(root, attempt, item)
        launch = perf_counter()
        flags = ['-I', '-X', 'pycache_prefix='+str(output/'cache')]
        if block:
            flags.append('-B')
        base.invoke(root, sys.executable, *flags, '-c',
                    'import sys; sys.path.insert(0, sys.argv[1]); '
                    'from scripts.benchmark_decoder_staging import worker, Path; '
                    'worker(Path.cwd(), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], float(sys.argv[5]))',
                    base.ROOT, output, attempt, name, str(launch))
        row = base.read(attempt/'result.json')
        base.require(row['name'] == name and 0 < row['peak_kib'] <= 3*1024**2,
                     'Unexpected trainer or excessive memory use.')
        if name.startswith('managed'):
            receipt = base.read(attempt/'continuation.json')
            base.require(receipt['parent_checkpoint'] == item.identity and receipt['restored_step'] == 24,
                         'Continuation identity mismatch.')
        return dict(row, block=block, pressure=before, stage=launch-start if name.startswith('managed') else 0.0)


def summarize(rows):
    base.require([(r['block'], r['name']) for r in rows] == list(launches()), 'Incomplete or reordered series.')
    result = {}
    for name in METHODS:
        group = [r for r in rows if r['block'] and r['name'] == name]
        result[name] = dict(stage=median(r['stage'] for r in group))
        for label in ('trainer', 'total'):
            result[name][label] = {k: median(r['clocks'][k] + (r['stage'] if label == 'total' else 0)
                                             for r in group) for k in CLOCKS}
    progress = {name: times['total']['progress'] for name, times in result.items()}
    fastest = min(METHODS[2:], key=progress.get)
    return dict(seconds=result, fastest_control=fastest,
                internal_ratio=progress['managed_empty']/progress['managed'],
                competitive_ratio=progress['managed_empty']/progress[fastest])


def measure(root, output):
    cores = sorted(os.sched_getaffinity(0))
    reference = base.read(REFERENCE)
    spec = base.read(root/'restore.json')
    base.require(cores == reference['cores'] and spec['settings']['device'] == 'cpu'
                 and spec['settings']['save_every'] == 24 and spec['settings']['threads'] == 1,
                 'Use the reference CPU settings and affinity.')
    base.require(budget.sources(root/'template') == reference['sources']
                 and base.file_digest(root/'saved/state.pt') == reference['control']['checkpoint']
                 and checkpoints.inspect_checkpoint(root, 24).sha256 == reference['control']['checkpoint'],
                 'Changed benchmark inputs.')
    packages = {key: version(key) for key in ('torch', 'accelerate', 'numpy', 'safetensors')}
    base.require(packages['torch'].endswith('+cpu') and packages['accelerate'] == '1.16.0',
                 'Use the CPU comparison environment.')
    base.require(not output.is_relative_to(base.ROOT) and not output.is_relative_to(root),
                 'Use new storage outside the repository and inputs.')
    output.mkdir(mode=0o700)
    base.invoke(root, sys.executable, '-I', '-B', '-c',
                'import sys; sys.path.insert(0,sys.argv[1]); '
                'from scripts.benchmark_decoder_staging import prepare, Path; '
                'prepare(Path.cwd(), Path(sys.argv[2]))', base.ROOT, output)
    report = dict(cores=cores, packages=packages, python=sys.version.split()[0], trials=[],
                  sources=reference['sources'], trace=reference['trace'], harness=base.file_digest(Path(__file__)),
                  initial=base.read(output/'converted.json')['state'])
    for block, name in launches():
        row = run(root, output, block, name)
        base.require(row.pop('trace') == reference['trace'], 'Uninterrupted trace mismatch.')
        state = row.pop('state')
        base.require(state == report.setdefault('final', state), 'Final state mismatch.')
        report['trials'].append(row)
        base.write(output/'progress.json', report)
        print(block, name, row['stage'], row['clocks']['progress'], flush=True)
    report['summary'] = summarize(report['trials'])
    base.write(output/'results.json', report)


if __name__ == '__main__':
    measure(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve())
