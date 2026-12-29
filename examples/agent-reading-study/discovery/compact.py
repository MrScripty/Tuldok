"""Replay all new individual choices alongside the retained operation-list answers."""
import json
from pathlib import Path
import sys

from score import collect
from single import single


def prepare():
    rows, keys = single(compact=True)
    controls = [r for r in rows if r['style'] == 'after' and r['item'][0] in '12']
    return [r for r in rows if r not in controls], keys


def compare(new):
    old = [json.loads(s) for s in Path(__file__).with_name('single.jsonl').read_text().splitlines()]
    old_inputs, old_keys = single()
    inputs, keys = prepare()
    previous, controls = collect(old_inputs, iter(old), old_keys)
    totals, details = collect(inputs, iter(new), keys)
    for (model, style), counts in previous.items():
        if style == 'after':
            totals[model, style].update(counts)
    details.update({key: value for key, value in controls.items() if key[2] == 'after'})
    models = ('qwen', 'gemma')
    false = [(m, k) for m in models for k in keys
             if details[m, k, 'compact'] == ['unavailable'] and details[m, k, 'after'] != ['unavailable']]
    tokens = {s: sum(totals[m, s]['tokens'] for m in models) for s in ('after', 'compact')}
    favorable = (not false and tokens['compact'] < tokens['after']
                 and not any(t['cached'] or t['missing_usage'] for t in totals.values())
                 and all(totals[m, 'compact']['correct'] >= totals[m, 'after']['correct'] for m in models))
    return dict(counts={' '.join(k): v for k, v in totals.items()}, new_false=false, tokens=tokens,
                outcomes={' '.join(k): v[0] for k, v in details.items()}, favorable=favorable)


if __name__ == '__main__':
    result = prepare()[0] if len(sys.argv) == 1 else compare([json.loads(s) for s in Path(sys.argv[1]).read_text().splitlines()])
    print(json.dumps(result, indent=2, ensure_ascii=False))
