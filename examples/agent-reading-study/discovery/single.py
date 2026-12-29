"""Post hoc check of one permissions or version question per request."""
import json
from pathlib import Path
import sys

from score import score
from tasks import TASKS


def single():
    rows, keys = [], {}
    for question, profiles in [(0, ['inspect', 'limited']), (1, ['editor', 'inspect'])]:
        for profile in profiles:
            item = f'{question+1}-{profile}'
            for style in ('before', 'after'):
                menus = json.loads(Path(__file__).with_name(style + '.json').read_bytes())
                panel = next(p for p in menus if p['profile'] == profile)
                prompt = (panel['menu'] + '\n\nTask: ' + TASKS[question][0] +
                          '\nWhich single specialist group should I load for this task? '
                          'If that operation is unavailable in this menu, answer none. '
                          'Reply with just the group name or none.')
                rows.append(dict(item=item, style=style, prompt=prompt))
                key = dict(answers=[panel['answers'][question]], available=panel['available'])
                if keys.setdefault(item, key) != key:
                    raise ValueError('Mismatched contracts')
    return rows, keys


if __name__ == '__main__':
    rows, keys = single()
    if len(sys.argv) == 1:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        results = score(rows, map(json.loads, Path(sys.argv[1]).read_text().splitlines()), keys)
        del results['passed']
        results['distinctions'] = {
            f'{model} {style} {q}': all(results['details'][f'{model} {item} {style}'] == ['correct']
                                       for item in keys if item.startswith(q))
            for model in ('qwen', 'gemma') for style in ('before', 'after') for q in ('1', '2')}
        print(json.dumps(results, indent=2))
