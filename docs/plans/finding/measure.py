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


def score(author, peer, review):
    a = author['marks']
    p = peer['marks'] if peer else {}
    baseline = a.get('baseline', AUTHOR) if review['baseline'] else AUTHOR
    second = a.get('second', AUTHOR) if review['second'] else AUTHOR
    success = (review['author'] and 0 <= baseline <= second <= a.get('finish', -1) <= AUTHOR
               and 'baseline' in a and 'second' in a and review['baseline'] and review['second']
               and baseline <= a.get('diagnosis', -1) <= a.get('recovery', -1) <= a['finish']
               and 'diagnosis' in a)
    reproduced = (review['recipient'] and 0 <= p.get('explain', -1) <= p.get('replay', -1) <= p.get('finish', -1) <= RECIPIENT)
    active = activity(baseline, a['finish'], review['author_waits']) if success else AUTHOR
    resume = activity(0, p['finish'], review['recipient_waits']) if reproduced else RECIPIENT
    return dict(baseline=min(baseline, AUTHOR), second=min(second, AUTHOR),
                active=active + resume, complete=success and reproduced)


def summarize(rows):
    if len(rows) < 3:
        raise ValueError('At least three attempts required')
    summary = {'completed': sum(row['complete'] for row in rows), 'attempts': len(rows)}
    for key in ('baseline', 'second', 'active'):
        values = [row[key] for row in rows]
        summary[key] = [min(values), statistics.median(values), max(values)]
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reviews', type=Path)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    trials = {}
    for label, review in json.loads(args.reviews.read_text()).items():
        author = measured(args.root / label)
        peer = measured(args.root / review['peer']) if review['peer'] else None
        trials[label] = dict(author=author, recipient=peer, score=score(author, peer, review))
    print(json.dumps(dict(trials=trials, summary=summarize([t['score'] for t in trials.values()])),
                     allow_nan=False, indent=2))
