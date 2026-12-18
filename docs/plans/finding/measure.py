"""Score observed trial records after reviewing their scientific and timing evidence."""

import argparse
from decimal import Decimal
import json
import math
from pathlib import Path
import statistics

AUTHOR = 900
RECIPIENT = 600


def marks(directory):
    events = {}
    for line in (directory / 'marks').read_text().splitlines():
        event, timestamp = line.split()
        value = Decimal(timestamp)
        if event in events or not value.is_finite() or (events and value < max(events.values())):
            raise ValueError(f'Check clock or duplicate mark in {directory}: {event}')
        events[event] = value
    start = events['start']
    return {key: float(value - start) for key, value in events.items()}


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


def measured(directory):
    start, end = map(Decimal, (directory / 'setup').read_text().splitlines())
    record = {'setup': float(end - start), 'marks': marks(directory), 'commands': []}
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


def recipient_score(peer, review):
    marks = peer['marks'] if peer else {}
    complete = (review['recipient'] and 0 <= marks.get('explain', -1) <= marks.get('replay', -1)
                <= marks.get('finish', -1) <= RECIPIENT and 'explain' in marks and 'replay' in marks)
    if not complete:
        return dict(replay=RECIPIENT, active=RECIPIENT, complete=False)
    return dict(replay=marks['replay'], active=activity(0, marks['finish'], review['recipient_waits']), complete=True)


def score(author, peer, review):
    a = author['marks']
    baseline = a.get('baseline', AUTHOR) if review['baseline'] else AUTHOR
    second = a.get('second', AUTHOR) if review['second'] else AUTHOR
    success = (review['author'] and 0 <= baseline <= second <= a.get('finish', -1) <= AUTHOR
               and 'baseline' in a and 'second' in a and review['baseline'] and review['second']
               and baseline <= a.get('diagnosis', -1) <= a.get('recovery', -1) <= a['finish']
               and 'diagnosis' in a)
    recipient = recipient_score(peer, review)
    active = activity(baseline, a['finish'], review['author_waits']) if success else AUTHOR
    return dict(baseline=min(baseline, AUTHOR), second=min(second, AUTHOR),
                active=active + recipient['active'], complete=success and recipient['complete'])


def phases(author, peer, review):
    """Uncapped diagnostics for completed pairs only. The registered score includes failures."""
    if not score(author, peer, review)['complete']:
        return None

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
    parser.add_argument('--recipient-only', action='store_true', help='score the separate handoff repeat')
    args = parser.parse_args()
    trials = {}
    for label, review in json.loads(args.reviews.read_text()).items():
        if args.recipient_only:
            peer = measured(args.root / label)
            trials[label] = dict(recipient=peer, score=recipient_score(peer, review))
            continue
        author = measured(args.root / label)
        peer = measured(args.root / review['peer']) if review['peer'] else None
        trials[label] = dict(author=author, recipient=peer, score=score(author, peer, review),
                             phases=phases(author, peer, review))
    summary = summarize([t['score'] for t in trials.values()], recipient_only=args.recipient_only)
    print(json.dumps(dict(trials=trials, summary=summary), allow_nan=False, indent=2))
