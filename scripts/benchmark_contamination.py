"""Create a mixed text corpus and check pinned products in fresh Linux processes.

Run with PYTHONPATH set to the Tuldok revision under test. Use prepare once
per new directory and check against that same directory for each revision.
"""
import argparse
import json
from pathlib import Path
import resource
import time

from tuldok_project import contamination, integrity


def words(start, count):
    return ''.join(f'w{i:014d} ' for i in range(start, start + count))


def prepare(root, mib):
    root.mkdir()
    training, benchmark = root / 'training', root / 'benchmark'
    training.mkdir()
    benchmark.mkdir()
    expected = {}
    windows = offset = 0
    with (training / 'records.jsonl').open('x') as train, (benchmark / 'records.jsonl').open('x') as exam:
        for storage, count, length in [('inline', mib * 128, 512), ('file', mib, 65536)]:
            for index in range(count):
                identifier = f'{storage}-{index}'
                record = dict(id=identifier, kind='text', meta=dict(source=identifier))
                text = words(offset, length)
                if storage == 'inline':
                    record['text'] = text
                else:
                    record['path'] = identifier + '.txt'
                    (training / record['path']).write_bytes(text.encode())
                print(json.dumps(record), file=train)
                offset += length
                windows += length - 2
                stride = (128 if storage == 'inline' else 1) * (2 if mib == 512 else 1)
                if (index + 1) % stride == 0:
                    case = 'q-' + identifier
                    print(json.dumps(dict(id=case, kind='text', text=words(offset - 3, 3).upper(),
                                          meta=dict(source=case))), file=exam)
                    expected[case] = dict(phrase=identifier)
        source = f'file-{mib - 1}'
        for name, text, label in [('related', 'new prose here', source),
                                  ('boundary', words(510, 3), 'boundary'),
                                  ('negative', words(offset, 3), 'unrelated')]:
            print(json.dumps(dict(id=name, kind='text', text=text, meta=dict(source=label))), file=exam)
        expected['related'] = {'meta.source': source}
    hashes = {name: integrity.tree_digest(root / name) for name in ('training', 'benchmark')}
    (root / 'control.json').write_text(json.dumps(dict(hashes=hashes, mib=mib, windows=windows, expected=expected)))


def check(root, corpus_mib):
    control = json.loads((root / 'control.json').read_bytes())
    products = [dict(id=name, reference='datasets/' + name, directory=str(root / name),
                     content_sha256=control['hashes'][name]) for name in ('training', 'benchmark')]
    options = {} if corpus_mib is None else dict(corpus_mib=corpus_mib)
    start = time.monotonic()
    report = contamination.compare(*products, group_by=['meta.source'], phrase_words=3, limit=1000, **options)
    seconds = time.monotonic() - start
    matches = {row['benchmark']: row['training_by_reason'] for row in report['examples']}
    if matches != control['expected'] or report['truncated'] or report['matched'] != len(matches):
        raise ValueError('The observed witnesses differ from the planted matches.')
    mib = control['mib']
    questions = (mib if mib == 512 else mib * 2) + 3
    for name, count, windows, body in [('training', mib * 129, control['windows'], mib << 20),
                                       ('benchmark', questions, questions, 0)]:
        side = report[name]
        if any(side[key] != count for key in ('records', 'selected', 'with_text', 'with_phrase')):
            raise ValueError(f'Incomplete {name} record coverage.')
        if corpus_mib is not None:
            size = (root / name / 'records.jsonl').stat().st_size
            if (side['manifest_bytes'], side['file_text_bytes'], side['phrase_windows']) != (size, body, windows):
                raise ValueError(f'Incorrect {name} byte or phrase coverage.')
    del report['examples']
    print(json.dumps(dict(report=report, seconds=seconds, peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    create = commands.add_parser('prepare')
    create.add_argument('directory', type=Path)
    create.add_argument('--mib', type=int, choices=(16, 128, 512), required=True, help='MiB each of inline and file text')
    audit = commands.add_parser('check')
    audit.add_argument('directory', type=Path)
    audit.add_argument('--corpus-mib', type=int)
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare(args.directory, args.mib)
    else:
        check(args.directory, args.corpus_mib)
