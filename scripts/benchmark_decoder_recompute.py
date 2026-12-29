"""Measure CPU activation storage, peak RSS and throughput with and without block recomputation."""
import argparse
from importlib import metadata
import os
from pathlib import Path
from statistics import median
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import benchmark_decoder as decoder, benchmark_research as b1  # noqa: E402
from scripts.benchmark_checkpoint_budget import sources  # noqa: E402

PAIRS = [('direct', False), ('tuldok', False), ('direct', True), ('tuldok', True)]


def saved_storage(cfg, data):
    """Count distinct underlying CPU allocations retained for backward, excluding parameters."""
    import torch
    from train import Fit

    fit = Fit(cfg, data)
    x, y, _ = fit.stream.fetch(0, 'cpu')
    parameters = {p.untyped_storage().data_ptr() for p in fit.model.parameters()}
    retained = {}

    def pack(tensor):
        storage = tensor.untyped_storage()
        pointer = storage.data_ptr()
        if pointer and pointer not in parameters:
            retained[pointer] = storage.nbytes()
        return tensor.detach()

    with torch.autograd.graph.saved_tensors_hooks(pack, lambda t: t):
        logits = fit.model(x)
        loss = torch.nn.functional.cross_entropy(logits.flatten(0, 1), y.flatten())
    b1.require(torch.isfinite(loss).item() and retained, 'Invalid forward observation.')
    return dict(bytes=sum(retained.values()), allocations=len(retained), loss=loss.item())


def compare(root, core, reference, *, verify_only=False):
    original = reference['studies']['byte-decoder']
    ranking = original['workflows']['direct']['requests'][0]['ranking']
    report = dict(protocol='L2', baseline=b1.file_digest(decoder.REFERENCE), settings=original['settings'],
                  packages=reference['packages'], core=core, harness=b1.file_digest(Path(__file__)),
                  runner=decoder.verified_runner(reference),
                  profile=b1.file_digest(Path(decoder.profile_decoder.__file__)), storage={}, trials=[])
    if verify_only:
        report['verification_only'] = True
    for pair, (engine, reverse) in enumerate(PAIRS, 1):
        for enabled in (reverse, not reverse):
            mode = 'recompute' if enabled else 'standard'
            print(f'Pair {pair} {engine} {mode}', flush=True)
            with tempfile.TemporaryDirectory(dir=root) as temp:
                base = Path(temp)
                template, jobs, design, bench = b1.prepare(base, 'byte-decoder', 'reference', None)
                source = sources(template)
                cfg = jobs['fit']['settings']
                b1.require(source == report.setdefault('sources', source) and cfg == original['settings'],
                           'Decoder source or settings changed.')
                if enabled:
                    cfg['recompute_blocks'] = True
                row, fingerprint = decoder.profile_fit(template, jobs, design, bench, engine, core, verify_only=verify_only)
                expected = dict(original['fingerprint'], checkpoint=fingerprint['checkpoint'])
                b1.require(fingerprint == expected and row['ranking'] == ranking,
                           'Trace, weights, data, evaluation or case ranking changed.')
                b1.require(report.setdefault(mode, fingerprint) == fingerprint, 'Checkpoint changed within a mode.')
                if pair == 1:
                    data = base / 'direct/products/data/train.bin'
                    report['storage'][mode] = saved_storage(cfg, data)
                report['trials'].append(dict(pair=pair, mode=mode, **row))
                b1.write(root / 'progress.json', report)
                print(row['training'], row['flags'], flush=True)
    report['summary'] = summarize(report)
    return report


def summarize(report):
    modes = ('standard', 'recompute')
    expected = [(pair, engine, mode) for pair, (engine, reverse) in enumerate(PAIRS, 1)
                for mode in (modes[::-1] if reverse else modes)]
    rows = report['trials']
    b1.require([(r['pair'], r['engine'], r['mode']) for r in rows] == expected, 'Missing or reordered pairs.')
    a, b = (report['storage'][mode] for mode in modes)
    b1.require(a['loss'] == b['loss'] and 0 < b['bytes'] < a['bytes'], 'Check saved tensors and loss.')
    b1.require(report['standard']['checkpoint'] != report['recompute']['checkpoint'],
               'The two modes must have different continuation keys.')
    summary = dict(saved_fraction=1 - b['bytes'] / a['bytes'])
    if report.get('verification_only'):
        return summary
    for engine in ('direct', 'tuldok'):
        def middle(mode, key):
            return median(r['training'][key] for r in rows if r['mode'] == mode and r['engine'] == engine)

        summary[engine] = dict(peak_fraction_saved=1 - middle('recompute', 'peak_rss_kib') /
                               middle('standard', 'peak_rss_kib'),
                               relative_rate=middle('recompute', 'rate') / middle('standard', 'rate'))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--core', type=int, required=True)
    parser.add_argument('--verify-only', action='store_true',
                        help='check scientific outputs under current host load, omitting performance comparisons')
    options = parser.parse_args()
    root = options.destination.resolve()
    b1.require(not root.is_relative_to(b1.ROOT) and not any((p / '.git').exists() for p in root.parents),
               'Choose a new directory outside Git.')
    b1.require(options.core in os.sched_getaffinity(0), 'Choose a permitted core.')
    b1.require(os.environ.get('TULDOK_DATABASE_URL'), 'Use a disposable local database.')
    original = b1.read(decoder.REFERENCE)
    packages = {key: metadata.version(key) for key in original['packages']}
    b1.require(packages == original['packages'] and packages['torch'].endswith('+cpu'), 'Use the B1 CPU environment.')
    decoder.verified_runner(original)
    root.mkdir(mode=0o700)
    (root / 'home').mkdir()
    os.environ.update(HOME=str(root / 'home'), CUDA_VISIBLE_DEVICES='')
    sys.path.insert(0, str(b1.ROOT / 'examples/byte-decoder/code'))
    report = compare(root, options.core, original, verify_only=options.verify_only)
    b1.write(root / 'report.json', report)
    print(report['summary'])


if __name__ == '__main__':
    main()
