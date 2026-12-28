"""Compare private continuation copies from two trusted checkouts on the same Linux filesystem."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
from statistics import median
import subprocess
import sys
import tempfile
import time


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def measure(checkout, source, step, destination):
    sys.path.insert(0, str(checkout))
    from tuldok_log import checkpoints
    item = checkpoints.inspect_checkpoint(source, step)
    path = source / item.path
    # Pre-read the original so all times describe warm source data.
    if digest(path) != item.sha256:
        raise ValueError('Source digest mismatch.')
    start_cpu = time.process_time()
    start = time.perf_counter()
    checkpoints.stage_checkpoint(source, destination, item)
    wall = time.perf_counter() - start
    cpu = time.process_time() - start_cpu
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    copy = destination / item.path
    if (path.samefile(copy) or digest(copy) != item.sha256 or digest(path) != item.sha256
            or checkpoints.inspect_checkpoint(destination, step) != item):
        raise ValueError('Changed source, shared file, damaged copy or altered identity.')
    return dict(identity=item.identity, size=item.size, sha256=item.sha256, wall=wall, cpu=cpu, rss_kib=rss,
                reader=digest(Path(checkpoints.__file__)), affinity=sorted(os.sched_getaffinity(0)))


def compare(before, after, source, step, scratch):
    trials = []
    common = {}
    readers = {}
    for i in range(6):
        engines = [('before', before), ('after', after)]
        for engine, checkout in engines[::(-1 if i % 2 else 1)]:
            if shutil.disk_usage(scratch).free < 3 << 30:
                raise ValueError('Need 3 GiB available for staging.')
            with tempfile.TemporaryDirectory(dir=scratch) as directory:
                result = subprocess.run([sys.executable, '-IBS', __file__, '--worker', checkout, source,
                                         str(step), directory], stdout=subprocess.PIPE, check=True, timeout=120)
            row = json.loads(result.stdout)
            for field in ('identity', 'size', 'sha256', 'affinity'):
                if common.setdefault(field, row[field]) != row.pop(field):
                    raise ValueError(f'Changed {field}.')
            if readers.setdefault(engine, row['reader']) != row.pop('reader'):
                raise ValueError('Reader changed during measurement.')
            trials.append(dict(engine=engine, pair=i+1, **row))
    summary = {}
    for field in ('wall', 'cpu'):
        values = {key: median(t[field] for t in trials if t['engine'] == key) for key in readers}
        summary[field] = dict(values, ratio=values['after'] / values['before'])
    summary['peak_rss_kib'] = max(t['rss_kib'] for t in trials)
    return dict(**common, readers=readers, trials=trials, summary=summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('before', 'decoder', 'image', 'scratch'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    after = Path(__file__).resolve().parents[1]
    report = dict(protocol='B16', python=sys.version.split()[0], script=digest(Path(__file__)))
    for name, step in [('decoder', 24), ('image', 800)]:
        report[name] = compare(args.before.resolve(), after, getattr(args, name), step, args.scratch)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--worker']:
        print(json.dumps(measure(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5]))))
    else:
        main()
