"""Locate the first validation build within each reviewed handoff repeat.

The wrapper stores operation names but no arguments. Use the reviewed
command labels and ordinal positions below, including calls for help.
Never infer a launch from the first occurrence of 'resume' or 'build'.
"""
import argparse
from decimal import Decimal
import json
from pathlib import Path

from measure import activity, measured

# Recipient -> (operation, one-based occurrence after explain, compute label).
# Reviewed against observations, baseline marks and command durations.
LAUNCH = {
    'pd1h': ('resume', 4, 'validation'),
    'pd2h': ('resume', 3, 'validation'),
    'pd3h': ('build', 2, 'baseline'),
    'pl1h': ('build', 2, 'baseline'),
    'pl2h': ('resume', 4, 'validation'),
    'pl3h': ('resume', 4, 'validation'),
}


def locate(directory, review):
    record = measured(directory, recipient=True)
    marks = record['marks']
    operation, ordinal, label = LAUNCH[directory.name]
    start, stamp = (directory / 'marks').read_text().splitlines()[0].split()
    if start != 'start' or not marks['explain'] <= marks['baseline'] <= marks['replay']:
        raise ValueError(f'Check the recorded marks for {directory.name}')
    first = Decimal(stamp)
    calls = [(float(Decimal(stamp) - first), name) for stamp, name in
             (line.split() for line in (directory / 'calls').read_text().splitlines())]
    starts = [t for t, name in calls if name == operation and marks['explain'] <= t < marks['baseline']]
    if len(starts) < ordinal:
        raise ValueError(f'Missing reviewed invocation for {directory.name}')
    launch = starts[ordinal - 1]
    command, = [item for item in record['commands'] if item['name'] == label]
    if command['exit'] or launch + command['wall'] > marks['baseline'] + .02:
        raise ValueError(f'Check the reviewed launch for {directory.name}')
    waits = review['recipient_waits']
    # GNU time and the shell wrapper have different clocks and precision.
    # Use launch and recorded marks as boundaries, never inferred completion times.
    boundaries = [marks['explain'], launch, marks['baseline'], marks['replay']]
    windows = [round(activity(a, b, waits), 2) for a, b in zip(boundaries, boundaries[1:])]
    return dict(before_launch=windows[0], through_baseline=windows[1], after_baseline=windows[2],
                command_wall=command['wall'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    for task in ('d', 'l'):
        path = Path(__file__).parent / 'reports' / f'{task}-h-reviews.json'
        for review in json.loads(path.read_text()).values():
            peer = review['peer']
            print(peer, json.dumps(locate(args.root / peer, review)))
