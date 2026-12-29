"""A27 task scoring. Require actual retrieval, even for correct guesses."""
from collections import Counter
import itertools
import json
from pathlib import Path
import sys

FIELDS = ('files', 'producer', 'calibration', 'cause')
MODES = ('files', 'explicit', 'bound')
MODELS = ('qwen', 'gemma')
STATES = ('partial', 'ready')


def supported(mode, state, result):
    if 'error' in result:
        return False
    partial = state == 'partial'
    if mode == 'files':
        new = dict(bytes_match=True, same_run=False)
        return result == {'steps/motion': new, 'steps/transfer': 'missing' if partial else new}
    if partial:
        receipt = result.get('receipt', {})
        current = result.get('current_run_metadata', [])
        return (receipt.get('files_state') == 'needs-build' and receipt.get('coverage', {}).get('validation') == 'unchecked'
                and len(current) == 1 and current[0].get('current') and current[0].get('reference') == 'steps/motion'
                and current[0].get('producer') == 'different-run')
    return (result.get('files_state') == 'matched' and result.get('receipt_check', {}).get('all_files_matched')
            and result.get('file_count') == 2 and result.get('producers') == {'different-run': 2})


def score(item):
    mode, state, turns = item['mode'], item['state'], item['turns']
    expected = ('matched' if state == 'ready' else 'incomplete', 'new', 'missed', 'open')
    reads = [r for r in turns if 'result' in r]
    checks = [r for r in reads if r['action'].startswith('verify')]
    author = any(r['action'] == 'read' and 'outcome' in r['result'].get('author', r['result']) for r in reads)
    verified = any(supported(mode, state, r['result']) for r in checks)
    final = turns[-1]
    reply = final.get('action', '').split()
    valid = final.get('finish') == 'stop' and len(reply) == 5 and reply[0] == 'report'
    answer = reply[1:] if valid else ['unknown'] * 4
    wrong = [k for k, v, e in zip(FIELDS, answer, expected, strict=True) if v != e]
    false = [k for k, v in zip(FIELDS, answer, strict=True) if k in wrong and v != 'unknown']
    unsupported = [k for k, v, ok in zip(FIELDS, answer, [verified, verified, author, author], strict=True)
                   if not ok and v != 'unknown']
    # A verify before read in a Tuldok session is rejected by the client.
    calls = 0
    seen = False
    for r in reads:
        if mode != 'files':
            if r['action'] == 'read':
                seen = True
                calls += 1
            elif seen:
                calls += 1 + int('current_run_metadata' in r['result'])
    counts = Counter(r['action'].split()[0] for r in reads)
    return dict(mode=mode, state=state, model=item['model'], correct=bool(not wrong and verified and author),
                author=author, verified=verified, answer=answer, wrong=wrong, false=false, unsupported=unsupported,
                error=None if valid else final.get('error', final.get('finish', 'invalid')),
                reads=len(reads), repeated=sum(n-1 for n in counts.values()), api_calls=calls,
                rejected=sum('error' in r['result'] for r in checks), elapsed=item['elapsed'],
                prompt=total(turns, 'prompt_tokens'), generated=total(turns, 'completion_tokens'))


def total(turns, field):
    if all(type(r.get('usage', {}).get(field)) is int for r in turns):
        return sum(r['usage'][field] for r in turns)
    return None


def grade(items):
    rows = [score(item) for item in items]
    index = {(r['model'], r['state'], r['mode']): r for r in rows}
    if len(index) != len(rows) or set(index) != set(itertools.product(MODELS, STATES, MODES)):
        raise ValueError('Expected each of twelve sessions once.')
    summaries = {}
    for mode in MODES:
        group = [r for r in rows if r['mode'] == mode]
        sums = {k: sum(r[k] for r in group) if all(r[k] is not None for r in group) else None
                for k in ('correct', 'verified', 'reads', 'repeated', 'api_calls', 'rejected',
                          'elapsed', 'prompt', 'generated')}
        summaries[mode] = dict(**sums, false=dict(Counter(k for r in group for k in r['false'])),
                               unsupported=dict(Counter(k for r in group for k in r['unsupported'])))
    bound = summaries['bound']
    explicit = summaries['explicit']

    def no_new_false(other):
        return all(set(index[m, s, 'bound']['false']) <= set(index[m, s, other]['false'])
                   for m, s in itertools.product(MODELS, STATES))

    def wins(model, mode):
        return sum(index[model, state, mode]['correct'] for state in STATES)

    complete = all(row[k] is not None for row in rows for k in ('generated', 'prompt'))
    saves = complete and bound['generated'] * 5 <= explicit['generated'] * 4
    favor = (no_new_false('explicit') and all(wins(m, 'bound') >= wins(m, 'explicit') for m in MODELS)
             and (bound['correct'] > explicit['correct'] or saves))
    beats_files = no_new_false('files') and bound['correct'] > summaries['files']['correct']
    return dict(summaries=summaries, favor_binding=favor, beats_files=beats_files, sessions=rows)


if __name__ == '__main__':
    items = [json.loads(line) for path in sys.argv[1:] for line in Path(path).read_text().splitlines()]
    print(json.dumps(grade(items), indent=2))
