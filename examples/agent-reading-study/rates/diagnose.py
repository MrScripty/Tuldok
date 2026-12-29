"""Post hoc formatting check. The main scorer always grades the original response."""
from collections import Counter
import json
from pathlib import Path
import sys

import score


def inspect(rows):
    score.audit(rows)
    for model in score.MODELS:
        for style in score.VIEWS:
            subset = [r for r in rows if (r['model'], r['style']) == (model, style)]
            completed = [r for r in subset if 'usage' in r]
            print(model, style, 'reported', len(completed), 'of', len(subset),
                  'input', sum(r['usage']['prompt_tokens'] for r in completed),
                  'output', sum(r['usage']['completion_tokens'] for r in completed),
                  'cached', sum(r['usage']['prompt_tokens_details']['cached_tokens'] for r in completed))
    key = json.loads((score.HERE/'key.json').read_bytes())
    failures = Counter()
    stripped = 0
    for r in rows:
        if r['model'] != 'gemma':
            continue
        text = r.get('answer', '').strip()
        if text.startswith('```json\n') and text.endswith('\n```'):
            r = dict(r, answer=text[8:-4])
            stripped += 1
        errors = sorted(score.wrong(r, key[r['item']]))
        print(r['item'], r['style'], errors)
        failures.update(errors)
    print('Fences removed', stripped, 'errors including timeouts', failures)


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else score.HERE/'predictions.jsonl'
    inspect([json.loads(line, object_pairs_hook=score.unique) for line in path.read_bytes().splitlines()])
