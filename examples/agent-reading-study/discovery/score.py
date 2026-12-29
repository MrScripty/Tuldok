"""Grade all six menus per model without stripping punctuation or repairing answers."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
import sys


def grade(row, panel):
    answer = row.get('answer')
    choices = answer.split() if isinstance(answer, str) else []
    expected = panel['answers']
    if (row.get('finish') != 'stop' or 'error' in row or len(choices) != len(expected)
            or any(choice != 'none' and choice not in panel['available'] for choice in choices)):
        return ['invalid'] * len(expected)
    return ['correct' if truth == choice else
            'unavailable' if truth == 'none' else
            'denied' if choice == 'none' else 'wrong'
            for truth, choice in zip(expected, choices, strict=True)]


def collect(inputs, rows, panels):
    totals = defaultdict(Counter)
    details = {}
    for model, seed in [('qwen', 218), ('gemma', 219)]:
        order = inputs.copy()
        random.Random(seed).shuffle(order)
        for item in order:
            row = next(rows, None)
            key = model, item['item'], item['style']
            if (not row or (row['model'], row['item'], row['style']) != key
                    or row['prompt_sha256'] != hashlib.sha256(item['prompt'].encode()).hexdigest()):
                raise ValueError(f'Missing or mismatched prediction for {key}')
            panel = panels[item['item']]
            results = grade(row, panel)
            details[key] = results
            counts = totals[model, item['style']]
            counts.update(results)
            usage = row.get('usage', {})
            if 'prompt_tokens' in usage:
                counts['tokens'] += usage['prompt_tokens']
                counts['cached'] += usage['prompt_tokens_details']['cached_tokens']
            else:
                counts['missing_usage'] += 1
    if next(rows, None) is not None:
        raise ValueError('Extra predictions')
    return totals, details


def score(inputs, rows, panels):
    totals, details = collect(inputs, rows, panels)
    styles = ('before', 'after')
    before, after = [sum((t for (_, k), t in totals.items() if k == style), Counter())
                     for style in styles]
    new_false = [(m, p, i+1) for (m, p, s), results in details.items() if s == styles[1]
                 for i, result in enumerate(results)
                 if result == 'unavailable' and details[m, p, styles[0]][i] != result]
    passed = (after['correct'] > before['correct'] and not new_false
              and all(totals[m, styles[1]]['correct'] >= totals[m, styles[0]]['correct'] for m in ('qwen', 'gemma'))
              and not before['missing_usage'] and not after['missing_usage']
              and not before['cached'] and not after['cached'] and 2*after['tokens'] <= 3*before['tokens'])
    return dict(by_model={' '.join(k): v for k, v in totals.items()},
                details={' '.join(k): v for k, v in details.items()}, before=before, after=after,
                new_false_availability=new_false, passed=passed)


if __name__ == '__main__':
    panels = json.loads(Path(__file__).with_name('before.json').read_bytes())
    result = score(json.loads(Path(sys.argv[1]).read_bytes()), map(json.loads, Path(sys.argv[2]).read_text().splitlines()),
                   {p['profile']: p for p in panels})
    print(json.dumps(result, indent=2))
