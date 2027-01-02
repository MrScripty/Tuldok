"""Run the B3 counterbalanced first-build comparison on one Linux CPU core."""
import argparse
from importlib import metadata
import os
from pathlib import Path
import shutil
from statistics import median
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import benchmark_checkpoint_budget as budget, benchmark_research as b1, profile_decoder  # noqa: E402

REFERENCE = b1.ROOT / 'docs/plans/single-computer-ai-research/b1-cpu.json'
# d00e7a78 extracted the GPU instrumentation while keeping the CPU defaults.
SHARED_RUNNER = '4e30b9d78403bed84ba529480fccde0fa85edd39ffb1f905b98e6aaeb342b93b'
# af1d57b5 adds an opt-in GPU stage wrapper. CPU prepare still uses the original markers.
DECODER_GPU_RUNNER = '7ba945d1a2226464d4c9194ca22407061e839a0993ac7882d0361f13f255f217'
VALIDATION_TRACE_RECORDS = ('l4-decoder.json', 'g50-decoder.json', 'g52-decoder.json', 'g50-g52-decoder.json',
                            'r63-decoder.json', 'r63-joint-decoder.json')
REFERENCE_RUNNERS = {'b19-decoder.json': DECODER_GPU_RUNNER, 'b16-decoder.json': DECODER_GPU_RUNNER,
                     'b36-decoder.json': DECODER_GPU_RUNNER, 'r21-decoder.json': DECODER_GPU_RUNNER,
                     'r23-decoder.json': DECODER_GPU_RUNNER, 'b39-decoder.json': DECODER_GPU_RUNNER,
                     'r28-decoder.json': DECODER_GPU_RUNNER, 'r28-memory-decoder.json': DECODER_GPU_RUNNER,
                     'b48-decoder.json': DECODER_GPU_RUNNER, 'b48-joint-decoder.json': DECODER_GPU_RUNNER,
                     'g39-decoder.json': DECODER_GPU_RUNNER, 'r39-decoder.json': DECODER_GPU_RUNNER,
                     'r43-decoder.json': DECODER_GPU_RUNNER, 'r58-decoder.json': DECODER_GPU_RUNNER,
                     'g44-decoder.json': DECODER_GPU_RUNNER,
                     **dict.fromkeys(VALIDATION_TRACE_RECORDS, DECODER_GPU_RUNNER),
                     'g23a-decoder.json': SHARED_RUNNER}
RECOMPUTATION_RECORDS = (*REFERENCE_RUNNERS, 'l3-decoder.json', 'g18-decoder.json', 'l2-decoder.json')


def verified_runner(original):
    runner = b1.file_digest(Path(b1.__file__))
    b1.require(runner in (original['script'], SHARED_RUNNER, DECODER_GPU_RUNNER), 'The B1 runner changed.')
    return runner


def quiet_start():
    deadline = time.monotonic() + 180
    while True:
        readings = profile_decoder.pressure()
        if all(0 <= row['avg10'] < 1 for row in readings.values()):
            return readings
        if time.monotonic() >= deadline:
            raise RuntimeError('Host still busy after 180 s. Keep the measurements so far.')
        time.sleep(2)


def assess(host, fit, engine, core):
    phases, window = host['phases'], host['window']
    b1.require(host['affinity'] == [core] and phases['update']['count'] == fit['updates'] - 2,
               'Unexpected training affinity or update count.')
    b1.require(phases['serialize']['count'] == 1 and phases['sync']['count'] >= 1
               and phases['hash']['count'] == int(engine == 'tuldok'), 'Missing checkpoint phase.')
    b1.require(0 < window['wall'] <= fit['seconds'] and 0 < window['process']
               and sum(row['seconds'] for row in phases.values()) <= window['wall'],
               'Invalid or overlapping measurements.')
    flags = []
    if fit['peak_rss_kib'] > 4 * 1024**2:
        flags.append('trainer RSS above 4 GiB')
    for key in ('cpu', 'io', 'waiting'):
        value = window[key]
        if value is not None and value > 0.05 * window['wall']:
            flags.append(key + ' above 5%')
    return flags


def summary(rows):
    b1.require(len(rows) == 9, 'Require all three rounds.')
    by_engine = {e: [] for e in b1.ENGINES}
    flags = []
    for i, row in enumerate(rows):
        index, position = divmod(i, 3)
        engine = b1.order(index)[position]
        b1.require(row['engine'] == engine and row['round'] == index + 1, 'Unbalanced execution order.')
        by_engine[engine].append(row['training']['rate'])
        flags.extend(f'{engine} round {index + 1} {flag}' for flag in row['flags'])
    rates = {e: median(values) for e, values in by_engine.items()}
    ratios = {e: rate / rates['direct'] for e, rate in rates.items()}
    for e, ratio in ratios.items():
        if ratio < 0.90:
            flags.append(e + ' median below 90% of direct')
    rounds = []
    for index in range(3):
        rounds.append([e for e, values in by_engine.items() if values[index] < 0.90 * by_engine['direct'][index]])
    return dict(median_rate=rates, relative_rate=ratios, below_floor_by_round=rounds, flags=flags)


def verified_reference(sources, original, *, recompute=False):
    """Bind each instrumented source tree to its independently checked checkpoint."""
    if sources == original['sources'] and not recompute:
        return original
    report = b1.read(REFERENCE.with_name('g10-decoder.json'))
    if sources != report['sources'] or recompute:
        return recomputation_reference(sources, original, recompute)
    # The checkpoint embeds a compatibility key derived from the trainer source.
    # Every scientific result and the worst-case ranking must still match B1.
    result = dict(original['fingerprint'], checkpoint=report['first']['sha256'])
    ranking = original['workflows']['direct']['requests'][0]['ranking']
    b1.require(report['protocol'] == 'G10' and report['baseline'] == b1.file_digest(REFERENCE)
               and report['sources'] == sources and report['settings'] == original['settings']
               and report['control'] == report['managed'] == dict(result, cases=ranking),
               'Unknown decoder source or inconsistent reference evidence.')
    return dict(original, sources=sources, fingerprint=result)


def recomputation_reference(sources, original, recompute):
    for name in RECOMPUTATION_RECORDS:
        report = b1.read(REFERENCE.with_name(name))
        if report['sources'] == sources:
            break
    else:
        raise ValueError('Unknown decoder source. Repeat the checkpoint comparison on this revision.')
    if name in REFERENCE_RUNNERS:
        b1.require(report.get('runner') == REFERENCE_RUNNERS[name], 'Unexpected decoder reference runner.')
    b1.require(report['protocol'] == 'L2' and report['baseline'] == b1.file_digest(REFERENCE)
               and report['settings'] == original['settings']
               and 'summary' in report and len(report['trials']) == 8,
               'Unknown decoder source or inconsistent reference evidence.')
    if name in VALIDATION_TRACE_RECORDS:
        expected = '6833b98358a804e713ec8733e46f380932480ada0dae8402e95fbb758c49810c'
        b1.require(all(r.get('validation_trace') == expected for r in report['trials']),
                   'Missing or changed validation trace.')
    ranking = original['workflows']['direct']['requests'][0]['ranking']
    pairs = [(1, 'direct'), (2, 'tuldok'), (3, 'direct'), (4, 'tuldok')]
    for mode in ('standard', 'recompute'):
        fingerprint = report[mode]
        rows = [r for r in report['trials'] if r['mode'] == mode]
        b1.require(fingerprint == dict(original['fingerprint'], checkpoint=fingerprint['checkpoint'])
                   and report['standard']['checkpoint'] != report['recompute']['checkpoint']
                   and [(r['pair'], r['engine']) for r in rows] == pairs
                   and all(r['fingerprint'] == b1.digest(fingerprint) and r['ranking'] == ranking for r in rows),
                   'Missing or inconsistent decoder comparisons.')
    settings = dict(original['settings'])
    if recompute:
        settings['recompute_blocks'] = True
    fingerprint = report['recompute' if recompute else 'standard']
    return dict(original, sources=sources, fingerprint=fingerprint, settings=settings)


def run_trial(base, engine, options, expected):
    template, jobs, design, bench = b1.prepare(base, 'byte-decoder', 'reference', None)
    sources = budget.sources(template)
    expected = verified_reference(sources, expected)
    b1.require(jobs['fit']['settings'] == expected['settings'], 'Study settings differ from B1.')
    row, verified = profile_fit(template, jobs, design, bench, engine, options.core, options.dvc)
    b1.require(verified == expected['fingerprint']
               and row['ranking'] == expected['workflows']['direct']['requests'][0]['ranking'],
               'Results differ from the verified decoder reference.')
    return dict(row, sources=sources)


def profile_fit(template, jobs, design, bench, engine, core, dvc=None, *, verify_only=False):
    recipe = template / 'project/recipes/decoder.json'
    doc = b1.read(recipe)
    job = jobs['fit']
    shutil.copyfile(profile_decoder.__file__, template / 'code/profile_decoder.py')
    job['sources'].append('profile_decoder.py')
    job['command'][1:2] = ['profile_decoder.py', str(core)]
    doc['run'] = job
    b1.write(recipe, doc)
    flow = b1.Workflow(template, engine, jobs, design, dvc)
    initial = profile_decoder.pressure() if verify_only else quiet_start()
    b1.require(shutil.disk_usage(template).free >= 6 << 30, 'Need at least 6 GiB free before a build.')
    dirs, row = flow.request('first')
    verified, fit = b1.verify_fit(dirs, jobs, 'tokens')
    panel = b1.verify_results(dirs['evaluate'], bench, design['metric'], 1)
    ranking = panel.pop('cases')
    verified.update(panel)
    host = b1.read(dirs['fit'] / 'host.json')
    save, = b1.read(dirs['fit'] / 'fit.json')['snapshots']
    predictions = b1.file_digest(dirs['evaluate'] / 'predictions.json')
    return dict(engine=engine, setup_seconds=flow.setup, initial=initial, build=row, host=host,
                validation_trace=predictions,
                save=save, training=fit, fingerprint=b1.digest(verified), ranking=ranking,
                flags=assess(host, fit, engine, core)), verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='new directory outside Git for results')
    parser.add_argument('--dvc', type=Path, required=True, help='absolute DVC 3.68.0 executable path')
    parser.add_argument('--core', type=int, required=True, help='permitted logical CPU number for all trainers')
    options = parser.parse_args()
    root = options.destination.resolve()
    b1.require(not root.is_relative_to(b1.ROOT) and not any((p / '.git').exists() for p in root.parents),
               'Choose a new directory outside Git.')
    b1.require(options.dvc.is_absolute() and options.core in os.sched_getaffinity(0), 'Check DVC path and core.')
    b1.require(os.environ.get('TULDOK_DATABASE_URL'), 'Configure a disposable database.')
    original = b1.read(REFERENCE)
    packages = {key: metadata.version(key) for key in original['packages']}
    b1.require(packages == original['packages'] and packages['torch'].endswith('+cpu'), 'Use the B1 CPU environment.')
    runner = verified_runner(original)
    root.mkdir(mode=0o700)
    (root / 'home').mkdir()
    os.environ.update(HOME=str(root / 'home'), CUDA_VISIBLE_DEVICES='')
    b1.require(b1.invoke(root, options.dvc, '--version').strip() == original['dvc'], 'Use DVC 3.68.0.')
    report = dict(protocol='B3', core=options.core, reference=b1.file_digest(REFERENCE), runner=runner,
                  harness=b1.file_digest(Path(__file__)), profile=b1.file_digest(Path(profile_decoder.__file__)),
                  packages=packages, trials=[])
    for index in range(3):
        for engine in b1.order(index):
            print(f'Round {index+1} {engine}', flush=True)
            with tempfile.TemporaryDirectory(dir=root) as temp:
                row = run_trial(Path(temp), engine, options, original['studies']['byte-decoder'])
                report['trials'].append(dict(round=index + 1, **row))
                b1.write(root / 'progress.json', report)
                print(row['training']['rate'], row['flags'], flush=True)
    report['summary'] = summary(report['trials'])
    b1.write(root / 'report.json', report)
    print(report['summary'])


if __name__ == '__main__':
    main()
