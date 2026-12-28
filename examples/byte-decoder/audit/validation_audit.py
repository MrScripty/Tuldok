"""Expose the packed training documents and actual validation windows to tu contamination."""
import json
from pathlib import Path
import sys

import numpy as np

import corpus


def text(raw, name):
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError as error:
        raise ValueError(f'{name} is not complete UTF-8. Use a byte-level check for this installation.') from error


def training(records, packed, out):
    seen = set()
    with packed.open('rb') as stream:
        for record in records:
            if record['split'] != 'train' or record['sha256'] in seen:
                continue
            name, size = record['name'], record['size']
            if not 0 < size <= corpus.MAX_FILE:
                raise ValueError(f'Invalid size for {name}.')
            # Check both columns before narrowing to bytes. The last input is paired with EOS.
            block = stream.read(4 * (size + 1))
            if len(block) != 4 * (size + 1):
                raise ValueError(f'Incomplete packed training document {name}.')
            inputs, targets = np.frombuffer(block, dtype='<u2').reshape(-1, 2).T
            if (inputs[0] != corpus.BOS or targets[-1] != corpus.EOS or inputs[1:].max() > 255
                    or not np.array_equal(inputs[1:], targets[:-1])):
                raise ValueError(f'Invalid packed training pairs for {name}.')
            raw = inputs[1:].astype('u1').tobytes()
            if corpus.digest(raw) != record['sha256']:
                raise ValueError(f'Packed training document differs from {name}.')
            text(raw, name)
            path = f'document-{len(seen)}.txt'
            with (out / path).open('xb') as document:
                document.write(raw)
            seen.add(record['sha256'])
            yield dict(id=name, split='train', kind='text', path=path, sha256=record['sha256'],
                       bytes=size, meta=dict(source=name))
        if not seen or stream.read(1):
            raise ValueError('Training inventory and packed length disagree.')


def validation(records, panel):
    with np.load(panel, allow_pickle=False) as saved:
        ids, rows = saved['ids'], saved['data']
    if (ids.shape != (corpus.CASES,) or ids.dtype.kind != 'U' or rows.dtype != np.uint8
            or rows.shape not in ((corpus.CASES, corpus.LENGTH + 1), (corpus.CASES, 513))):
        raise ValueError('Unexpected validation panel shape or type.')
    pinned = {r['name']: r for r in records if r['split'] == 'validation'}
    paths = {name: path for split, name, path in corpus.inventory() if split == 'validation'}
    for case, row in zip(ids.tolist(), rows, strict=True):
        name, _, offset = case.rpartition('@')
        record = pinned.pop(name, None)
        if not record or name not in paths or not offset.isdecimal() or str(int(offset)) != offset:
            raise ValueError(f'Unknown, repeated or malformed validation case {case}.')
        with paths[name].open('rb') as stream:
            source = stream.read(corpus.MAX_FILE + 1)
        raw = row.tobytes()
        start = int(offset)
        if (len(source) > corpus.MAX_FILE or len(source) != record['size']
                or corpus.digest(source) != record['sha256'] or source[start:start + len(raw)] != raw):
            raise ValueError(f'Validation case differs from its pinned source at {case}.')
        identifier = case.replace('/', '.').replace('@', '.')
        yield dict(id=identifier, split='validation', kind='text', text=text(raw, case), sha256=corpus.digest(raw),
                   bytes=len(raw), meta=dict(source=name, case=case))


def build(records, packed, panel, out):
    out.mkdir(exist_ok=True)
    if len({r['name'] for r in records}) != len(records):
        raise ValueError('Ambiguous source inventory.')
    cases = list(validation(records, panel))
    documents = list(training(records, packed, out))
    with (out / 'records.jsonl').open('x', encoding='utf-8') as stream:
        for record in documents:
            print(json.dumps(record), file=stream)
        for case in cases:
            print(json.dumps(case), file=stream)


if __name__ == '__main__':
    manifest, train, validation_panel, output = map(Path, sys.argv[1:])
    build(json.loads(manifest.read_bytes()), train, validation_panel, output)
