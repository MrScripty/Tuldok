"""Pin local Python sources and pack next-byte pairs. Never import or execute a corpus file."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import sysconfig

import numpy as np

BOS, EOS = 256, 257
PANELS = {'validation': ('asyncio', 'email', 'unittest', 'xml'),
          'test': ('http', 'urllib', 'multiprocessing', 'importlib', 'ctypes', 'concurrent')}
CASES = 32
LENGTH = 128
MAX_FILE = 1 << 20
MAX_BYTES = 32 << 20


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def inventory():
    """Only regular, non-link .py files at known module paths in the interpreter's stdlib."""
    root = Path(sysconfig.get_path('stdlib')).resolve()
    for name in sorted(sys.stdlib_module_names):
        path = root / (name + '.py')
        if path.is_file() and not path.is_symlink():
            yield 'train', path.name, path
    for split, modules in PANELS.items():
        for module in modules:
            directory = root / module
            if directory.is_symlink():
                continue
            for path in sorted(directory.glob('*.py')):
                if path.is_file() and not path.is_symlink():
                    yield split, path.relative_to(root).as_posix(), path


def collect():
    records, sources, total = [], {}, 0
    for split, name, path in inventory():
        with path.open('rb') as stream:
            data = stream.read(MAX_FILE + 1)
        if not 1024 <= len(data) <= MAX_FILE:
            continue
        total += len(data)
        if total > MAX_BYTES:
            raise ValueError('Interpreter sources exceed the 32 MiB study limit.')
        records.append(dict(name=name, split=split, size=len(data), sha256=digest(data)))
        sources[name] = data
    return records, sources


def candidates(name, raw, length=LENGTH):
    # Try multiple windows per module in a fixed order independent of model behavior.
    width = length + 1
    for index in range(8):
        pos = int(digest(f'{name}/{index}'.encode())[:16], 16) % (len(raw) - width + 1)
        yield pos, raw[pos:pos + width]


def anchors(window):
    # Every 64 consecutive bytes in the window contain a complete aligned 32-byte chunk.
    return {window[i:i + 32] for i in range(0, len(window) - 31, 32)}


def overlaps(windows, documents):
    wanted = {anchor for window in windows for anchor in anchors(window)}
    return {doc[i:i + 32] for doc in documents for i in range(len(doc) - 31) if doc[i:i + 32] in wanted}


def panel(records, sources, split, previous, *, length=LENGTH):
    names = sorted((r['name'] for r in records if r['split'] == split), key=lambda n: digest(n.encode()))
    options = {name: list(candidates(name, sources[name], length)) for name in names}
    common = overlaps((w for windows in options.values() for _, w in windows), previous)
    chosen, ids = [], []
    for name, windows in options.items():
        for offset, window in windows:
            parts = anchors(window)
            if common.isdisjoint(parts):
                chosen.append(np.frombuffer(window, dtype='u1'))
                ids.append(f'{name}@{offset}')
                common.update(window[i:i + 32] for i in range(len(window) - 31))
                break
        if len(chosen) == CASES:
            return dict(ids=np.asarray(ids), data=np.stack(chosen))
    raise ValueError(f'Only {len(chosen)} clean windows in {split}. Check the interpreter installation.')


def pack(records, sources, out, *, length=LENGTH):
    unique = set()
    with (out / 'train.bin').open('xb') as stream:
        for record in records:
            if record['split'] != 'train' or record['sha256'] in unique:
                continue
            unique.add(record['sha256'])
            raw = np.frombuffer(sources[record['name']], dtype='u1')
            pairs = np.empty((len(raw) + 1, 2), dtype='<u2')
            pairs[0, 0], pairs[-1, 1] = BOS, EOS
            pairs[1:, 0] = pairs[:-1, 1] = raw
            pairs.tofile(stream)
    if not unique:
        raise ValueError('Missing training documents.')
    previous = [sources[r['name']] for r in records if r['split'] == 'train']
    for split in PANELS:
        selected = panel(records, sources, split, previous, length=length)
        np.savez(out / (split + '.npz'), **selected)
        previous.extend(sources[r['name']] for r in records if r['split'] == split)
    return dict(files=dict(Counter(r['split'] for r in records)), train_documents=len(unique),
                train_pairs=(out / 'train.bin').stat().st_size // 4, windows=CASES, length=length)


def build(manifest, out, *, length=LENGTH):
    records, sources = collect()
    if records != json.loads(manifest.read_bytes()):
        raise ValueError('Python sources changed. Use the recorded installation or start a new study.')
    out.mkdir(exist_ok=True)
    print(json.dumps(pack(records, sources, out, length=length)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--length', type=int, choices=(LENGTH, 512), default=LENGTH)
    args = parser.parse_args()
    build(args.manifest, args.output, length=args.length)
