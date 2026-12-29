"""Grade frozen single-message predictions, including transport and formatting failures."""
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
MODELS = {'qwen': 218, 'gemma': 219}
STYLES = ('table', 'margins', 'checks')
REAL = {'commands', 'projection', 'sink'}
CONTROL = {'ties', 'higher', 'missing'}
PROTECTED = {'gain', 'protection', 'joint', 'mass_violation'}


def labels():
    with (HERE / 'key.csv').open(newline='', encoding='utf-8') as source:
        answers = {}
        for row in csv.DictReader(source):
            item = row.pop('item')
            for key in ('pairs', 'families', 'shared'):
                row[key] = json.loads(row[key])
            answers[item] = row
    return answers


def unique(fields):
    result = dict(fields)
    if len(fields) != len(result):
        raise ValueError('Repeated answer key')
    return result


def errors(prediction, expected):
    if 'error' in prediction or prediction.get('finish') != 'stop':
        return set(expected) | {'incomplete'}
    try:
        answer = json.loads(prediction['answer'], object_pairs_hook=unique)
    except (TypeError, ValueError, KeyError):
        answer = None
    if type(answer) is not dict:
        return set(expected) | {'invalid_json'}
    wrong = {k for k, v in expected.items() if type(answer.get(k)) is not type(v) or answer[k] != v}
    if set(answer) != set(expected):
        wrong.add('fields')
    return wrong


def index(prompts, rows):
    answers = labels()
    required = {(name, style) for name in REAL | CONTROL for style in STYLES}
    if len(prompts) != len(required) or {(p['item'], p['style']) for p in prompts} != required:
        raise ValueError('Need the full prompt set exactly once')
    records = {}
    for model, seed in MODELS.items():
        order = list(prompts)
        random.Random(seed).shuffle(order)
        seen = [r for r in rows if r['model'] == model]
        for p, r in zip(order, seen, strict=True):
            key = model, p['item'], p['style']
            digest = hashlib.sha256(p['prompt'].encode()).hexdigest()
            if key != (model, r['item'], r['style']) or digest != r['prompt_sha256']:
                raise ValueError('Prompt or order differs')
            duration = r['elapsed_seconds']
            if type(duration) not in (int, float) or not math.isfinite(duration) or duration < 0:
                raise ValueError('Invalid duration')
            if 'error' not in r:
                for name in ('prompt_tokens', 'completion_tokens'):
                    value = r['usage'][name]
                    if type(value) is not int or value < 0:
                        raise ValueError('Invalid token count')
            records[key] = dict(wrong=errors(r, answers[p['item']]), seconds=duration, usage=r.get('usage'))
    if len(rows) != len(records):
        raise ValueError('Unexpected model')
    return records


def aggregate(records, style, model=None):
    selected = {(m, item): r for (m, item, view), r in records.items()
                if style == view and (model is None or model == m)}

    def tokens(field):
        if all(r['usage'] for r in selected.values()):
            return sum(r['usage'][field] for r in selected.values())

    passed = [item for (_, item), r in selected.items() if not r['wrong']]
    return dict(exact=len(passed), real_exact=sum(i in REAL for i in passed),
                attempts=len(selected), prompt=tokens('prompt_tokens'), output=tokens('completion_tokens'),
                seconds=round(sum(r['seconds'] for r in selected.values()), 3),
                errors=dict(Counter(k for r in selected.values() for k in sorted(r['wrong']))))


def compare(records):
    totals = {style: aggregate(records, style) for style in STYLES}
    changes = []
    for model, item, style in records:
        if style != 'margins':
            continue
        before = records[model, item, style]['wrong']
        after = records[model, item, 'checks']['wrong']
        changes.append(dict(model=model, item=item, fixed=sorted(before-after), lost=sorted(after-before),
                            gained_pass=bool(before and not after), lost_pass=bool(after and not before)))
    a, b = totals['margins'], totals['checks']
    gates = dict(more_exact=b['exact'] > a['exact'],
                 protected_fields=not any(PROTECTED.intersection(c['lost']) for c in changes),
                 real_examples=not any(c['lost_pass'] and c['item'] in REAL for c in changes),
                 token_budget=bool(a['prompt'] and b['prompt'] and 4*b['prompt'] <= 5*a['prompt']))
    return dict(totals=totals, changes=changes, criteria=gates, eligible=all(gates.values()),
                by_model={m: {s: aggregate(records, s, m) for s in STYLES} for m in MODELS})


if __name__ == '__main__':
    prompts = json.loads(Path(sys.argv[1]).read_bytes())
    rows = [json.loads(line) for file in sys.argv[2:] for line in Path(file).read_bytes().splitlines()]
    print(json.dumps(compare(index(prompts, rows)), indent=2, sort_keys=True))
