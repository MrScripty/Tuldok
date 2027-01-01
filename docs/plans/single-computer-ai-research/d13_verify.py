"""Verify D13 with literal word tuples and the D11 packed inputs. Run from repository root."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns
import unicodedata

from tuldok_project import contamination, integrity


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rebuild(packed, root, history):
    import corpus
    import validation_audit

    for name, expected in history['packed_sha256'].items():
        require(sha256((packed / name).read_bytes()).hexdigest() == expected, name)
    validation_audit.build(corpus.collect()[0], packed / 'train.bin', packed / 'validation.npz', root)


def literal(root, width):
    queries = {}
    docs = {}

    def words(text):
        return unicodedata.normalize('NFKC', text).casefold().split()

    def windows(items):
        return zip(*(items[i:] for i in range(width)))

    for line in (root / 'records.jsonl').read_bytes().splitlines():
        row = json.loads(line)
        if row['split'] == 'validation':
            queries[row['id']] = words(row['text'])
        else:
            require(row['split'] == 'train', 'Unexpected split')
            docs[row['id']] = root / row['path']
    wanted = {key for items in queries.values() for key in windows(items)}
    first = {}
    for name, path in sorted(docs.items()):
        for start, key in enumerate(windows(words(path.read_text(encoding='utf-8')))):
            if key in wanted:
                first.setdefault(key, (name, start))
    totals = dict(words=0, covered_words=0, matched_windows=0)
    shown = []
    for name, items in sorted(queries.items()):
        hits = [(first[key][0], i, first[key][1]) for i, key in enumerate(windows(items)) if key in first]
        positions = {position for _, i, _ in hits for position in range(i, i + width)}
        counts = dict(words=len(items), covered_words=len(positions), matched_windows=len(hits))
        for key in totals:
            totals[key] += counts[key]
        if hits:
            training, i, j = min(hits)
            detail = dict(**counts, benchmark=dict(passage='inline', start=i), training=dict(passage='file', start=j))
            shown.append(dict(benchmark=name, training_by_reason={'phrase': training}, phrase_detail=detail))
    return totals, shown


def check(root, report, previous):
    width = report['phrase_words']
    old = report['training']
    require(integrity.tree_digest(root) == old['content_sha256'], 'Different training or validation data')
    product = dict(id=old['run'], directory=str(root), reference=old['reference'], content_sha256=old['content_sha256'])
    args = dict(train_split='train', benchmark_split='validation', group_by=['meta.source'], phrase_words=width)
    totals, shown = literal(root, width)
    expected = dict(report, phrase_coverage=totals, examples=shown)
    page = contamination.compare(product, product, **args, phrase_details=True, limit=1)
    require(page == dict(expected, examples=shown[:1], truncated=True), 'Page')
    methods = dict(previous=previous.compare, default=contamination.compare, detailed=contamination.compare)
    times = []
    for order in [tuple(methods), *permutations(methods)]:
        row = {}
        for name in order:
            extra = dict(phrase_details=True) if name == 'detailed' else {}
            integrity._files.close()
            start = perf_counter_ns()
            result = methods[name](product, product, **args, limit=32, **extra)
            row[name] = perf_counter_ns() - start
            require(result == (expected if extra else report), f'{name} at {width}')
        times.append(row)
    return dict(width=width, coverage=totals, examples=shown, warmup_ns=times[0], rounds_ns=times[1:],
                median_ms={k: median(t[k] for t in times[1:]) / 1e6 for k in methods})


if __name__ == '__main__':
    packed, root, source = map(Path, sys.argv[1:])
    history = json.loads(Path(__file__).with_name('d11-decoder.json').read_bytes())
    spec = spec_from_file_location('tuldok_project.d13_original', source)
    previous = module_from_spec(spec)
    spec.loader.exec_module(previous)
    rebuild(packed, root, history)
    print(json.dumps([check(root, item['report'], previous) for item in history['checks']], indent=2))
