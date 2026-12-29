"""Replay all new individual choices alongside the retained operation-list answers."""
import json
from pathlib import Path
import sys

from score import score
from single import single


def prepare():
    rows, keys = single(compact=True)
    controls = [r for r in rows if r['style'] == 'after' and r['item'][0] in '12']
    return [r for r in rows if r not in controls], keys


def compare(new):
    old = [json.loads(s) for s in Path(__file__).with_name('single.jsonl').read_text().splitlines()]
    old_inputs, old_keys = single()
    inputs, keys = prepare()
    original = score(old_inputs, iter(old), old_keys)
    current = score(inputs, iter(new), keys, styles=('after', 'compact'))
    for key, results in original['details'].items():
        if key.endswith(' after'):
            current['details'][key] = results
    counts, false = {}, []
    for model in ('qwen', 'gemma'):
        for style in ('after', 'compact'):
            group = [r for r in old + new if r['model'] == model and r['style'] == style]
            assert len(group) == len(keys)
            outcomes = {k: current['details'][f'{model} {k} {style}'][0] for k in keys}
            counts[model, style] = dict(correct=sum(v == 'correct' for v in outcomes.values()),
                                        tokens=sum(r['usage']['prompt_tokens'] for r in group),
                                        cached=sum(r['usage']['prompt_tokens_details']['cached_tokens'] for r in group),
                                        outcomes=outcomes)
        for k in keys:
            if (counts[model, 'compact']['outcomes'][k] == 'unavailable'
                    and counts[model, 'after']['outcomes'][k] != 'unavailable'):
                false.append((model, k))
    totals = {s: sum(row['tokens'] for (m, style), row in counts.items() if style == s)
              for s in ('after', 'compact')}
    favorable = (not false and totals['compact'] < totals['after'] and not any(r['cached'] for r in counts.values())
                 and all(counts[m, 'compact']['correct'] >= counts[m, 'after']['correct'] for m in ('qwen','gemma')))
    return dict(counts={' '.join(k): v for k, v in counts.items()}, new_false=false, tokens=totals, favorable=favorable)


if __name__ == '__main__':
    result = prepare()[0] if len(sys.argv) == 1 else compare([json.loads(s) for s in Path(sys.argv[1]).read_text().splitlines()])
    print(json.dumps(result, indent=2, ensure_ascii=False))
