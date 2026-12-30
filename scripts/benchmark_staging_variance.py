"""Repeat the B16 six-pair test with an identical-code control on the same trusted save."""
import argparse
import json
import os
from pathlib import Path
import random
import sys

from scripts import benchmark_staging as staging


def schedule():
    rng = random.Random(6048)
    orders = {}
    for cores in (1, 2):
        orders[cores] = [True, False] * 15
        rng.shuffle(orders[cores])
    for index in range(30):
        first = rng.choice((1, 2))
        for cores in (first, 3 - first):
            control = orders[cores][index]
            for same in (control, not control):
                yield index + 1, cores, same


def run(before, after, source, step, scratch, output):
    available = sorted(os.sched_getaffinity(0))
    if len(available) != 2:
        raise ValueError('Select two logical CPUs. The higher CPU number runs the single CPU comparison.')
    original, changed = (staging.digest(p / 'tuldok_log/checkpoints.py') for p in (before, after))
    if original == changed:
        raise ValueError('Choose distinct original and candidate readers.')
    with output.open('x') as stream:
        header = dict(cores=available, python=sys.version.split()[0], worker=staging.digest(Path(staging.__file__)),
                      before=original, after=changed, step=step)
        print(json.dumps(header), file=stream, flush=True)
        try:
            for number, cores, same in schedule():
                os.sched_setaffinity(0, available[-cores:])
                data = staging.compare(before, before if same else after, source, step, scratch)
                expected = dict(before=original, after=original if same else changed)
                if data['affinity'] != available[-cores:] or data['readers'] != expected:
                    raise ValueError('The worker used a different affinity or reader.')
                payload = {k: data[k] for k in ('sha256', 'identity', 'size')}
                if 'input' not in header:
                    header['input'] = payload
                    print(json.dumps(payload), file=stream, flush=True)
                if header['input'] != payload:
                    raise ValueError('The selected checkpoint changed.')
                block = dict(round=number, cores=cores, same=same, trials=data['trials'])
                print(json.dumps(block, separators=(',', ':')), file=stream, flush=True)
        finally:
            os.sched_setaffinity(0, available)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('before', 'after', 'source', 'scratch', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--step', type=int, required=True)
    run(**vars(parser.parse_args()))
