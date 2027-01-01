"""Replay known R14 and L3 decoder schedules without running the models."""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
import re
import sys
import unicodedata

import numpy as np
import torch

import corpus
from train import Packed
import validation_audit
import verify
from tuldok_project import contamination, integrity

PLAN = Path(__file__).parent
WIDTHS = (3, 5)
R14 = 'd784993a1668090a76406a503887be68cd9dc7ab2b9faf9a0be5eb30eff86411'


def require(condition, label):
    if not condition:
        raise ValueError(label)


def read(path):
    return json.loads(path.read_bytes())


def schedules(packed, seed, length, batch, steps):
    stream = Packed(packed, dict(seed=seed, context=length, batch=batch))
    opt = torch.optim.AdamW([torch.zeros(1)], lr=0.0004)
    cosine = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, eta_min=0.0004 / 10)
    rows = []
    for step in range(steps):
        offsets = [stream.offset(step * batch + i) for i in range(batch)]
        rows.append((offsets, opt.param_groups[0]['lr']))
        opt.step()
        cosine.step()
    return rows


def retained(root):
    # Only read trusted archived paths. Pin the inventory, then each file used.
    checks = (root / 'SHA256SUMS').read_bytes()
    require(sha256(checks).hexdigest() == R14, 'R14 checksum list')
    for line in checks.decode().splitlines():
        digest, name = line.split('  ', 1)
        if name.startswith(('./outputs/', './attempts/')) and Path(name).name in {
                'products.json', 'trace.jsonl', 'continuation.json', 'validation.npz', 'train.bin', 'results.json'}:
            require(sha256((root / name).read_bytes()).hexdigest() == digest, name)

    outputs = root / 'outputs'
    runs = {(r['reference'], r['subject']): outputs / r['run_id']
            for r in read(outputs / 'products.json')['products']}
    dataset = runs['datasets/python', '']
    full, local = (runs['recipes/' + arm, ''] for arm in ('decoder', 'local'))
    segments = [(full, 16)]
    for step in (32, 16):
        parent = read(segments[0][0] / 'continuation.json')
        require(parent['restored_step'] == step, 'Wrong continuation boundary')
        segments.insert(0, (root / 'attempts' / parent['parent_run'] / 'output', 16))
    expected = schedules(dataset / 'train.bin', 17, 128, 2, 48)
    for chain in (segments, [(local, 48)]):
        rows = verify.trace(chain)
        require([(r['offsets'], r['lr']) for r in rows] == expected, 'Changed effective sample order')
    scores = {}
    for key, arm in [('full', 'decoder'), ('local', 'local')]:
        values = read(runs['benchmarks/validation', arm] / 'results.json')['values']
        scores[key] = {r['case']: r['value'] for r in values if r['metric'] == 'nll'}
        require(len(scores[key]) == 32, 'Missing validation score')
    return dataset, expected, scores


def long_schedules(packed, study):
    protocol = study['protocol']
    require(sha256(packed.read_bytes()).hexdigest() == study['identical']['packed_sha256'], 'L3 data')
    for seed in protocol['seeds']:
        rows = schedules(packed, seed, protocol['context'], protocol['batch'], protocol['steps'])
        for arm in protocol['arms']:
            fit = study['identical']['fits'][f'span-{arm}-s{seed}']
            require(fit['schedule'] == verify.digest(rows) and len(rows) == fit['updates'], 'L3 schedule')
        yield seed, rows


def words(text):
    return unicodedata.normalize('NFKC', text).casefold().split()


def spans(raw, first):
    """Each normalized word needs its whole pre-normalization source token."""
    text = raw.decode()
    cursor = first
    items = []
    for part in re.findall(r'\S+|\s+', text):
        end = cursor + len(part.encode())
        items.extend((w, cursor, end) for w in words(part))
        cursor = end
    require([w for w, _, _ in items] == words(text), 'Ambiguous normalization boundary')
    require(cursor == first + len(raw), 'Invalid UTF-8 boundaries')
    return items


def reference(cases):
    queries = defaultdict(list)
    for case, text in cases.items():
        tokens = words(text)
        for width in WIDTHS:
            for i in range(len(tokens) - width + 1):
                queries[tuple(tokens[i:i+width])].append((case, i))
    return queries


def index(docs, wanted):
    """Find complete phrase intervals. Cross-check by building windows from each block separately."""
    occurrences = defaultdict(list)
    replay = defaultdict(set)
    offset = 0
    for raw in docs:
        items = spans(raw, offset + 1)
        offset += len(raw) + 1
        for width in WIDTHS:
            for i in range(len(items) - width + 1):
                key = tuple(w for w, _, _ in items[i:i+width])
                if key in wanted:
                    occurrences[key].append((items[i][1], items[i+width-1][2]))
        starts = [start for _, start, _ in items]
        ends = [end for _, _, end in items]
        for length in (128, 512):
            for block in range((offset - len(raw) - 1) // length * length, offset, length):
                left = bisect_left(starts, block)
                for target in (0, 1):
                    # A final one-byte word can begin on the next block's first byte.
                    right = bisect_right(ends, block + length + target)
                    tokens = [w for w, _, _ in items[left:right]]
                    for width in WIDTHS:
                        for key in zip(*(tokens[k:] for k in range(width))):
                            if key in wanted:
                                replay[length, target, block].add(key)
    return occurrences, replay, offset


def selected(indexes, length, blocks, target):
    occurrences, replay = indexes
    matched = set()
    for key, spans_for_key in occurrences.items():
        for left, right in spans_for_key:
            block = left // length * length
            if block in blocks and right <= block + length + target:
                matched.add(key)
                break
    control = set()
    for block in blocks:
        control.update(replay.get((length, target, block), ()))
    require(control == matched, 'Phrase incidence differs across calculations')
    return matched


def counts(queries, found):
    results = {}
    for width in WIDTHS:
        hits = {(case, i) for key in found if len(key) == width for case, i in queries.get(key, ())}
        covered = {(case, j) for case, i in hits for j in range(i, i + width)}
        results[str(width)] = dict(cases=len({name for name, _ in hits}), windows=len(hits), words=len(covered))
    return results


def measure(queries, indexes, length, rows):
    blocks = {block for batch, _ in rows for block in batch}
    result = dict(steps=len(rows), distinct_blocks=len(blocks), schedule=verify.digest(rows))
    for target, name in enumerate(['inputs', 'including_last_target']):
        found = selected(indexes, length, blocks, target)
        result[name] = {panel: counts(q, found) for panel, q in queries.items()}
    return result


def panel_check(root, pinned, sensitivity, scores, length):
    records = [json.loads(line) for line in (root / 'records.jsonl').read_bytes().splitlines()]
    cases = {r['id']: r['text'] for r in records if r['split'] == 'validation'}
    names = {r['id']: r['meta']['case'] for r in records if r['split'] == 'validation'}
    require(len(cases) == 32, 'Incomplete panel')
    tree = integrity.tree_digest(root)
    product = dict(id=pinned['audit_run'], directory=str(root), reference='datasets/validation-audit',
                   content_sha256=tree)
    checks = {}
    for item in pinned['checks']:
        width = item['report']['phrase_words']
        result = contamination.compare(product, product, train_split='train', benchmark_split='validation',
                                       group_by=['meta.source'], phrase_words=width, limit=32)
        checks[width] = {r['benchmark'] for r in result['examples'] if 'phrase' in r['training_by_reason']}
        if length == 128:
            require(item['report'] == result, 'D11 report changed')
            matched = {names[k] for k in checks[width]}
            view, = (x for x in sensitivity['sensitivity'] if x['phrase_words'] == width)
            for sample, keys in [(sensitivity['primary'], set(names.values())), (view['matched'], matched),
                                 (view['remaining'], set(names.values()) - matched)]:
                row, = (r for r in sample['by_seed'] if r['seed'] == 17)
                for arm, values in scores.items():
                    require(set(names.values()) == set(values), 'R14 panel')
                    mean = fsum(values[k] for k in keys) / len(keys)
                    require(abs(mean - row[arm]) < 1e-12, 'D12 score')
    return cases, checks, tree, set(names.values())


def run(archive, work):
    work.mkdir()
    dataset, small, scores = retained(archive)
    study = read(PLAN / 'l3-results.json')
    pinned = read(PLAN / 'd11-decoder.json')
    sensitivity = read(PLAN / 'd12-sensitivity.json')
    packed = dataset / 'train.bin'
    long = dict(long_schedules(packed, study))
    records, sources = corpus.collect()
    train = [sources[r['name']] for r in records if r['split'] == 'train']
    np.savez(work / 'long.npz', **corpus.panel(records, sources, 'validation', train, length=512))
    queries, checks, evidence = {}, {}, {}
    for tag, length, panel in [('short', 128, dataset / 'validation.npz'), ('long', 512, work / 'long.npz')]:
        destination = work / tag
        validation_audit.build(records, packed, panel, destination)
        cases, checks[tag], tree, ids = panel_check(destination, pinned, sensitivity, scores, length)
        if tag == 'long':
            examples = study['identical']['validation']['regressions']['examples']
            require({x['case'] for x in examples} <= ids, 'Published L3 cases')
        queries[tag] = reference(cases)
        evidence[tag] = dict(tree=tree, words=sum(len(words(s)) for s in cases.values()), length=length)
    ordered = [json.loads(line) for line in (work / 'short/records.jsonl').read_bytes().splitlines()]
    docs = [(work / 'short' / r['path']).read_bytes() for r in ordered if r['split'] == 'train']
    occurrences, replay, pairs = index(docs, queries['short'].keys() | queries['long'].keys())
    require(pairs * 4 == packed.stat().st_size, 'Packed length')
    for tag, q in queries.items():
        for width in WIDTHS:
            found = {name for key in occurrences if len(key) == width for name, _ in q.get(key, ())}
            require(found == checks[tag][width], 'Different matched cases')
        evidence[tag]['corpus'] = counts(q, occurrences)
    indexes = occurrences, replay
    return dict(panels=evidence, r14=measure(queries, indexes, 128, small),
                l3={seed: [measure(queries, indexes, 512, rows[:48]), measure(queries, indexes, 512, rows)]
                    for seed, rows in long.items()})


if __name__ == '__main__':
    print(json.dumps(run(*map(Path, sys.argv[1:])), indent=2))
