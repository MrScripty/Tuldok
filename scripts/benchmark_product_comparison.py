"""B26 offline comparison. Controls use independent trusted walks of the retained projects."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def walk(root):
    products = json.loads((root/'products.json').read_bytes())
    records = {}
    for row in products['products']:
        folder = root/row['run_id']
        paths = {}

        def visit(parent):
            for child in sorted(parent.iterdir(), key=lambda x: os.fsencode(x.name)):
                key = child.relative_to(folder).as_posix()
                if child.is_symlink():
                    raise ValueError(child)
                if child.is_dir():
                    paths[key] = None
                    visit(child)
                elif child.is_file():
                    paths[key] = child
                else:
                    raise ValueError(child)

        visit(folder)
        records[row['reference'], row['subject']] = row, paths
    return records


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').digest()


def oracle(left, right, engine):
    a, b = walk(left), walk(right)
    files = [path for side in (a, b) for _, items in side.values() for path in items.values() if path]
    if engine == 'gnu':
        raw = subprocess.check_output(['sha256sum', '--zero', '--', *files])
        hashes = [bytes.fromhex(record[:64].decode()) for record in raw.split(b'\0') if record]
    elif engine == 'parallel':
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(8) as pool:
            hashes = list(pool.map(sha, files))
    else:
        hashes = [sha(f) for f in files]
    leaves = dict(zip(files, hashes, strict=True))
    for side in (a, b):
        for row, entries in side.values():
            digest = hashlib.sha256(b'tuldok-output-v1\0')
            for key, path in entries.items():
                token = os.fsencode(key)+b'\0'
                if path is None:
                    digest.update(b'd'+token)
                    entries[key] = 'directory'
                else:
                    digest.update(b'f'+token+leaves[path])
                    entries[key] = leaves[path].hex()
            if digest.hexdigest() != row['content_sha256']:
                raise ValueError(row['run_id'])
    if a.keys() != b.keys():
        raise ValueError('The timing fixtures require complete matched exports.')
    result = []
    for ref, subject in sorted(a):
        x, y = a[ref, subject][1], b[ref, subject][1]
        diffs = [[k, x.get(k), y.get(k)] for k in sorted(x.keys() | y.keys()) if x.get(k) != y.get(k)]
        result.append([ref, subject, len(x.keys() | y.keys()), diffs])
    return result


def measure(path, engine, left, right):
    if engine == 'tuldok':
        args = ['-m', 'tuldok_project', 'compare-products', left, right, '--json', '--limit', '10000']
    else:
        args = [__file__, '--worker', engine, left, right]
    with path.open('xb') as f:
        started = time.perf_counter()
        child = subprocess.Popen([sys.executable, *args], stdout=f)
        _, status, usage = os.wait4(child.pid, 0)
        elapsed = time.perf_counter()-started
        child.returncode = os.waitstatus_to_exitcode(status)
        if child.returncode:
            raise RuntimeError(f'{engine} exited {child.returncode}')
    data = json.loads(path.read_bytes())
    if engine == 'tuldok':
        if data['truncated']:
            raise ValueError('Timing requires all differences.')
        data = [[r['reference'], r['subject'], r['paths'],
                 [[c['path'], c['before'], c['after']] for c in r['changes']]] for r in data['products']]
    return data, elapsed, usage.ru_maxrss


def main():
    if sys.argv[1:2] == ['--worker']:
        print(json.dumps(oracle(Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[2])))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--controls-only', action='store_true')
    args = parser.parse_args()
    args.destination.mkdir()
    names = ['serial', 'parallel', 'gnu']
    if not args.controls_only:
        names.append('tuldok')
    runs = []
    expected = None
    for i in range(9):
        start = i % len(names)
        for name in names[start:]+names[:start]:
            data, seconds, rss = measure(args.destination/f'{i}-{name}.json', name, args.before, args.after)
            if expected is None:
                expected = data
            if expected != data:
                raise ValueError(f'Comparison disagrees in round {i} for {name}.')
            if i:
                runs.append([i, name, seconds, rss])
    result = dict(products=len(expected), paths=sum(r[2] for r in expected), changed=sum(len(r[3]) for r in expected),
                  sha256=hashlib.sha256(json.dumps(expected).encode()).hexdigest(), runs=runs)
    (args.destination/'report.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
