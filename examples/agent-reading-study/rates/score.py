"""Audit order and prompt identity, then grade A21 responses against the frozen key."""
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import sys

from prepare import prompts


HERE = Path(__file__).resolve().parent
MODELS = {'qwen': 218, 'gemma': 219}
REAL = {'plume', 'image', 'decoder'}
VIEWS = ('summary', 'checks')


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError('Repeated key')
    return dict(pairs)


def match(actual, expected):
    if type(actual) is not type(expected):
        return False
    if type(expected) is list:
        return len(actual) == len(expected) and all(match(a, b) for a, b in zip(actual, expected))
    return actual == expected


def wrong(row, target):
    if 'error' in row or row.get('finish') != 'stop':
        return set(target) | {'incomplete'}
    try:
        answer = json.loads(row.get('answer'), object_pairs_hook=unique)
    except (TypeError, ValueError):
        answer = None
    if type(answer) is not dict:
        return set(target) | {'invalid_json'}
    failures = {k for k, v in target.items() if not match(answer.get(k), v)}
    if set(answer) != set(target):
        failures.add('fields')
    return failures


def audit(rows):
    key = json.loads((HERE/'key.json').read_bytes(), object_pairs_hook=unique)
    records = {}
    for model, seed in MODELS.items():
        ordered = list(prompts())
        random.Random(seed).shuffle(ordered)
        predictions = (r for r in rows if r['model'] == model)
        for row, p in zip(predictions, ordered, strict=True):
            label = model, p['item'], p['style']
            if (label != (model, row['item'], row['style']) or label in records or
                    row['prompt_sha256'] != sha256(p['prompt'].encode()).hexdigest()):
                raise ValueError('Check identity, order and prompt hashes')
            duration = row['elapsed_seconds']
            if type(duration) not in (float, int) or not 0 <= duration < math.inf:
                raise ValueError('Invalid duration')
            usage = row.get('usage')
            if 'error' not in row:
                for name in ('prompt_tokens', 'completion_tokens'):
                    if type(usage[name]) is not int or usage[name] < 0:
                        raise ValueError('Invalid usage')
            records[label] = dict(errors=wrong(row, key[p['item']]), usage=usage, seconds=duration)
    if len(rows) != len(records) or len(rows) != len(key)*len(VIEWS)*len(MODELS):
        raise ValueError('Unexpected response set')
    return records


def summarize(records, view, model=None):
    selected = [(item, r) for (m, item, v), r in records.items() if view == v and (not model or m == model)]
    passed = [item for item, r in selected if not r['errors']]

    def tokens(field):
        if all(r['usage'] for _, r in selected):
            return sum(r['usage'][field] for _, r in selected)

    return dict(exact=len(passed), real=sum(item in REAL for item in passed), attempts=len(selected),
                prompt=tokens('prompt_tokens'), output=tokens('completion_tokens'),
                seconds=round(sum(r['seconds'] for _, r in selected), 3),
                errors=Counter(k for _, r in selected for k in sorted(r['errors'])))


def score(rows):
    records = audit(rows)
    grouped = {m: {v: summarize(records, v, m) for v in VIEWS} for m in MODELS}
    base, added = [summarize(records, v) for v in VIEWS]
    changes = []
    for m, item, v in sorted(records):
        if v == 'summary':
            before = records[m, item, v]['errors']
            after = records[m, item, 'checks']['errors']
            changes.append(dict(model=m, item=item, gained=bool(before and not after), lost=bool(after and not before),
                                fixed=sorted(before-after), broken=sorted(after-before)))
    criteria = dict(more_exact=added['exact'] > base['exact'],
                    no_new_errors=not any(c['broken'] for c in changes),
                    no_model_decline=all(g['checks']['exact'] >= g['summary']['exact'] for g in grouped.values()),
                    real_gain=any(c['gained'] and c['item'] in REAL for c in changes),
                    budget=bool(added['prompt'] and base['prompt'] and 4*added['prompt'] <= 5*base['prompt']))
    return dict(summary=base, checks=added, models=grouped, changes=changes, criteria=criteria, passed=all(criteria.values()))


if __name__ == '__main__':
    files = [Path(p) for p in sys.argv[1:]] or [HERE/'predictions.jsonl']
    rows = [json.loads(line, object_pairs_hook=unique) for p in files for line in p.read_bytes().splitlines()]
    print(json.dumps(score(rows), indent=2, sort_keys=True))
