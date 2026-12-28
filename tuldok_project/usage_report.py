"""The page that shows where the time recorded by usage.py went.

    python -m tuldok_project.usage_report LOG [-o usage.html]

Reads the log and the one it was rotated from, and writes one HTML file that
needs no network and can be opened from disk. Lines that are not records of a
known form are counted and left out.
"""
import argparse
import json
import math
import os
import sys

from .usage import CALLERS, STAGES

OUTCOMES = ('done', 'refused', 'failed')


def _call(line):
    """[at, surface, name, caller, session, outcome, ms, stage ms in the order of STAGES], or None."""
    try:
        record = json.loads(line)
        stages = record['stages']
        numbers = [record['at'], record['ms'], *(stages.get(name, 0) for name in STAGES)]
        texts = [record[name] for name in ('surface', 'name', 'caller', 'session', 'outcome')]
        if record['v'] != 1 or not all(type(n) in (int, float) and math.isfinite(n) and n >= 0 for n in numbers):
            return None
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
        return None
    if (not all(isinstance(text, str) and len(text) <= 200 for text in texts)
            or texts[2] not in CALLERS or texts[4] not in OUTCOMES):
        return None
    return [numbers[0], *texts, *numbers[1:2], numbers[2:]]


def read(path):
    """(calls, oldest first, and how many lines were not understood)."""
    calls, skipped, found = [], 0, False
    for name in (path + '.1', path):
        try:
            with open(name, encoding='utf-8', errors='replace') as lines:
                found = True
                for line in lines:
                    call = _call(line)
                    if call is None:
                        skipped += 1
                    else:
                        calls.append(call)
        except FileNotFoundError:
            continue
    if not found:
        raise FileNotFoundError(path)
    return sorted(calls, key=lambda call: call[0]), skipped


def page(calls, skipped=0):
    data = json.dumps({'calls': calls, 'skipped': skipped}, separators=(',', ':')).replace('<', '\\u003c')
    with open(os.path.join(os.path.dirname(__file__), 'usage_report.html'), encoding='utf-8') as template:
        return template.read().replace('/*DATA*/null', data)


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python -m tuldok_project.usage_report',
                                     description='Draw where the time recorded in a usage log went.')
    parser.add_argument('log', help='the file that TULDOK_USAGE_LOG names')
    parser.add_argument('-o', '--output', default='tuldok-usage.html', help='the page to write (default: %(default)s)')
    arguments = parser.parse_args(argv)
    try:
        calls, skipped = read(arguments.log)
        with open(arguments.output, 'w', encoding='utf-8') as output:
            output.write(page(calls, skipped))
    except OSError as exc:
        print(f'{exc.filename}: {exc.strerror}', file=sys.stderr)
        return 1
    print(f'{len(calls)} calls drawn in {os.path.abspath(arguments.output)}'
          + (f'; {skipped} lines were not understood' if skipped else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
