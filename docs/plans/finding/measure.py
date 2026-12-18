"""Score observed trial records after reviewing their scientific and timing evidence."""

import argparse
from decimal import Decimal
import json
import math
from pathlib import Path
import statistics

AUTHOR = 900
RECIPIENT = 600
_DIAGNOSTICS = {'diagnosis', 'recovery'}


def _timing(directory, recipient):
    events = []
    seen = set()
    repeated = False
    for line in (directory / 'marks').read_text().splitlines():
        event, timestamp = line.split()
        value = Decimal(timestamp)
        if not value.is_finite() or (events and value < events[-1][1]):
            raise ValueError(f'Check clock in {directory}: {event}')
        if event in seen:
            if not recipient or event not in _DIAGNOSTICS:
                raise ValueError(f'Duplicate mark in {directory}: {event}')
            repeated = True
        events.append((event, value))
        seen.add(event)
    if not events or events[0][0] != 'start':
        raise ValueError(f'Expected start first in {directory}')
    start = events[0][1]
    marks, diagnostics = {}, []
    for event, value in events:
        seconds = float(value - start)
        if repeated and event in _DIAGNOSTICS:
            diagnostics.append([event, seconds])
        else:
            marks[event] = seconds
    return dict(marks=marks, diagnostics=diagnostics) if repeated else dict(marks=marks)


def activity(begin, end, waits):
    """Subtract only reviewed unattended seconds inside the measured interval."""
    active = 0
    cursor = begin
    for left, right in sorted(waits):
        if not (math.isfinite(left) and math.isfinite(right) and 0 <= left <= right):
            raise ValueError('Invalid wait')
        active += max(0, min(end, left) - cursor)
        cursor = max(cursor, right)
    return active + max(0, end - cursor)


def measured(directory, *, recipient=False):
    start, end = map(Decimal, (directory / 'setup').read_text().splitlines())
    record = {'setup': float(end - start), **_timing(directory, recipient), 'commands': []}
    compute = directory / 'compute'
    if not compute.exists():
        return record
    for line in compute.read_text().splitlines():
        if line.startswith('Command '):
            continue  # GNU time emits a separate exit notice before the row
        name, wall, user, system, rss, code = line.split()
        record['commands'].append(dict(name=name, wall=float(wall), cpu=float(user) + float(system),
                                       peak_kib=int(rss), exit=int(code)))
    return record


def _ordered(marks, *events):
    previous = 0
    for event in events:
        if event not in marks or not previous <= marks[event]:
            return False
        previous = marks[event]
    return True


def _author_marks(marks):
    return (_ordered(marks, 'baseline', 'second', 'finish')
            and _ordered(marks, 'baseline', 'diagnosis', 'recovery', 'finish'))


def _peer_marks(marks):
    return _ordered(marks, 'explain', 'replay', 'finish')


def recipient_score(peer, review):
    marks = peer['marks'] if peer else {}
    complete = review['recipient'] and _peer_marks(marks) and marks['finish'] <= RECIPIENT
    if not complete:
        return dict(replay=RECIPIENT, active=RECIPIENT, complete=False)
    return dict(replay=marks['replay'], active=activity(0, marks['finish'], review['recipient_waits']), complete=True)


def score(author, peer, review):
    a = author['marks']
    baseline = a.get('baseline', AUTHOR) if review['baseline'] else AUTHOR
    second = a.get('second', AUTHOR) if review['second'] else AUTHOR
    success = (review['author'] and review['baseline'] and review['second']
               and _author_marks(a) and a['finish'] <= AUTHOR)
    recipient = recipient_score(peer, review)
    active = activity(baseline, a['finish'], review['author_waits']) if success else AUTHOR
    return dict(baseline=min(baseline, AUTHOR), second=min(second, AUTHOR),
                active=active + recipient['active'], complete=success and recipient['complete'])


def phases(author, peer, review):
    """Uncapped diagnostics for completed pairs only. The registered score includes failures."""
    return pair_record(author, peer, review)['phases']


def pair_record(author, peer, review, *, observed=False):
    """Keep the acceptance decision and actual work separate, even for a failed or late delivery."""
    result = score(author, peer, review)
    windows = None
    if result['complete'] or (observed and peer and _author_marks(author['marks']) and _peer_marks(peer['marks'])):
        windows = _windows(author, peer, review)
    record = dict(author=author, recipient=peer, score=result, phases=windows if result['complete'] else None)
    if observed:
        record['observed'] = None if windows is None else dict(
            phases=windows, active=sum(part['active'] for part in windows.values()))
    return record


def _windows(author, peer, review):
    def window(record, waits, start, end):
        lo = record['marks'][start] if start else 0
        hi = record['marks'][end]
        return {'elapsed': hi - lo, 'active': activity(lo, hi, waits)}

    return {
        'iteration': window(author, review['author_waits'], 'baseline', 'recovery'),
        'handoff': window(author, review['author_waits'], 'recovery', 'finish'),
        'explanation': window(peer, review['recipient_waits'], None, 'explain'),
        'reproduction': window(peer, review['recipient_waits'], 'explain', 'replay'),
        'extension': window(peer, review['recipient_waits'], 'replay', 'finish'),
    }


def summarize(rows, *, recipient_only=False):
    if len(rows) < 3:
        raise ValueError('At least three attempts required')
    summary = {'completed': sum(row['complete'] for row in rows), 'attempts': len(rows)}
    fields = ('replay', 'active') if recipient_only else ('baseline', 'second', 'active')
    for key in fields:
        values = [row[key] for row in rows]
        summary[key] = [min(values), statistics.median(values), max(values)]
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reviews', type=Path)
    parser.add_argument('root', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--observed', action='store_true', help='also show actual windows for timed pairs, including failures')
    mode.add_argument('--recipient-only', action='store_true', help='score the separate handoff repeat')
    args = parser.parse_args()
    trials = {}
    for label, review in json.loads(args.reviews.read_text()).items():
        if args.recipient_only:
            peer = measured(args.root / label, recipient=True)
            trials[label] = dict(recipient=peer, score=recipient_score(peer, review))
            continue
        author = measured(args.root / label)
        peer = measured(args.root / review['peer'], recipient=True) if review['peer'] else None
        trials[label] = pair_record(author, peer, review, observed=args.observed)
    summary = summarize([t['score'] for t in trials.values()], recipient_only=args.recipient_only)
    print(json.dumps(dict(trials=trials, summary=summary), allow_nan=False, indent=2))
