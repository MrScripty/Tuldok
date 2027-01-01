"""The steps Tuldok provides (docs/plans/definition-first-projects/spec-d4.md, section 6, slice D4c).

import and freeze are first tested as functions on directories the test
writes. Then a project is built for real through builds.execute: a Git
repository holding the project folder and its code side by side (code_root
../code, so the line files are read from the commit and not from the
snapshot), an import from a relative source, two tasks with annotations, a
third task on the same dataset, and a freeze. Those tests run only when
TULDOK_DATABASE_URL names a disposable cluster. No GPU, no environment: a step
runs with Tuldok's own interpreter, and the code root holds a decoy
tuldok_project/steps.py that fails if it is ever imported.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tuldok_project import (annotations, build_requests, builds, check, inside, local, plan, snapshot, steps,  # noqa: E402
                            store)

DATABASE = os.environ.get('TULDOK_DATABASE_URL')
GIT = ['git', '-c', 'user.name=Tuldok Test', '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false']
RIGHTS = 'Made by the test; anything may be done with them.'
AT = '2026-11-13T10:00:00Z'
PLY_FACES = b'ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\n' \
            b'element face 1\nproperty list uchar int vertex_indices\nend_header\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2\n'
PLY_POINTS = b'ply\nformat ascii 1.0\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\n' \
             b'end_header\n0 0 0\n'


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _tree(root):
    """A source tree holding a file of each kind, nested files, names that make the same id, and links."""
    files = {
        'notes/a.txt': b'first line\n\n  \nsecond line\r\n',
        'notes/b.jsonl': b'{"text": "from json"}\n{"other": 1}\n[1, 2]\n',
        'images/cat.png': b'\x89PNG\r\n\x1a\nnot really',
        'sounds/hello.wav': b'RIFF....WAVE',
        'shapes/cloud.xyz': b'0 0 0\n1 1 1\n',
        'shapes/mesh.obj': b'v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n',
        'shapes/faces.ply': PLY_FACES,
        'shapes/points.ply': PLY_POINTS,
        'arrays/x.npy': b'\x93NUMPY fake',
        'other/blob.bin': b'\x00\x01\x02',
        'same id/a b.txt': b'one\n',
        'same id/a_b.txt': b'two\n',
        'odd/bang!name.txt': b'bang\n',
    }
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return files


def _records(output):
    with open(Path(output) / 'records.jsonl', encoding='utf-8') as handle:
        return [json.loads(line) for line in handle]


def _row(record, state, value, sha256=None, by='owner'):
    return {'record': record, 'sha256': sha256, 'state': state, 'value': value, 'by': by, 'at': AT}


class Shared(unittest.TestCase):
    """What steps.py repeats from inside.py, standard library alone, stays the same."""

    def test_kinds_patterns_and_ids(self):
        self.assertEqual(steps.EXTENSIONS, inside.EXTENSIONS)
        self.assertEqual(steps.KINDS, inside.KINDS)
        for pattern in ('**/*', '*.png', 'a/**/b?.txt', '**', 'x/*/y'):
            self.assertEqual(steps.pattern_regex(pattern).pattern, inside.pattern_regex(pattern).pattern)
        self.assertEqual(steps.id_from('a b/c!d/é.png'), 'a_b__c_d___.png')
        self.assertEqual(len(steps.id_from('x' * 300)), 200)
        used = set()
        self.assertEqual([steps.unique(name, used, 200) for name in ('a.png', 'a.png', 'a.png', 'a-2.png')],
                         ['a.png', 'a-2.png', 'a-3.png', 'a-2-2.png'])
        long = 'y' * 196 + '.png'
        self.assertEqual(len(steps.unique(long, {long}, 200)), 200)


class Import(unittest.TestCase):

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.temporary = Path(directory.name)
        self.code = self.temporary / 'code'
        self.source = self.code / 'data'
        self.files = _tree(self.source)
        outside = self.temporary / 'outside'
        outside.mkdir()
        (outside / 'secret.txt').write_text('never imported', encoding='utf-8')
        os.symlink(outside / 'secret.txt', self.source / 'notes' / 'leaving.txt')
        os.symlink(outside, self.source / 'leaving-folder')
        os.symlink(self.source / 'images' / 'cat.png', self.source / 'other' / 'cat-again.png')
        self.said = []

    def output(self, name='out'):
        path = self.temporary / name
        path.mkdir()
        return path

    def run_import(self, settings, *, name='out', code=True):
        output = self.output(name)
        counts = steps.import_files({'rights': RIGHTS, **settings}, str(output),
                                    code_root=str(self.code) if code else None, out=self.said.append)
        return output, counts, _records(output)

    def test_every_kind_from_a_relative_source(self):
        output, counts, records = self.run_import({'source': 'data'})
        by_origin = {record['origin']['path']: record for record in records}
        kinds = {path: record['kind'] for path, record in by_origin.items()}
        self.assertEqual(kinds['images/cat.png'], 'image')
        self.assertEqual(kinds['sounds/hello.wav'], 'audio')
        self.assertEqual(kinds['shapes/cloud.xyz'], 'pointcloud')
        self.assertEqual(kinds['shapes/points.ply'], 'pointcloud')
        self.assertEqual(kinds['shapes/mesh.obj'], 'mesh')
        self.assertEqual(kinds['shapes/faces.ply'], 'mesh')
        self.assertEqual(kinds['arrays/x.npy'], 'array')
        self.assertEqual(kinds['other/blob.bin'], 'file')
        self.assertEqual(kinds['notes/a.txt'], 'text')
        # A link inside the source is imported where it stands; links leaving it are skipped and counted.
        self.assertIn('other/cat-again.png', by_origin)
        self.assertNotIn('notes/leaving.txt', by_origin)
        self.assertEqual(counts['links_out'], 2)
        self.assertTrue(any('2 symbolic links leaving the source were skipped.' in line for line in self.said))
        self.assertEqual(len(records), len(self.files) + 1)
        for path, data in self.files.items():
            record = by_origin[path]
            self.assertEqual((record['sha256'], record['bytes'], record['rights']), (_sha(data), len(data), RIGHTS))
            placed = output / record['path']
            self.assertEqual(placed.read_bytes(), data)
            self.assertEqual(os.stat(placed).st_ino, os.stat(self.source / path).st_ino)   # hard-linked
            self.assertEqual(list(record), ['id', 'kind', 'path', 'sha256', 'bytes', 'rights', 'origin'])
        # Ids from paths, made unique; a name holding '!' is placed where an address cannot read it as an archive.
        self.assertEqual(by_origin['images/cat.png']['id'], 'images__cat.png')
        self.assertEqual(by_origin['same id/a b.txt']['id'], 'same_id__a_b.txt')
        self.assertEqual(by_origin['same id/a_b.txt']['id'], 'same_id__a_b-2.txt')
        self.assertEqual(by_origin['odd/bang!name.txt']['path'], 'files/odd/bang_name.txt')
        self.assertEqual(by_origin['images/cat.png']['path'], 'files/images/cat.png')
        self.assertEqual(len({record['id'] for record in records}), len(records))
        # Nothing outside the output was written, nothing in the source changed.
        self.assertEqual(sorted(os.listdir(output)), ['files', 'records.jsonl'])
        self.assertEqual((self.source / 'notes' / 'a.txt').read_bytes(), self.files['notes/a.txt'])

    def test_external_digest_covers_exactly_the_selected_paths_and_bytes(self):
        # Literal names and source bytes are the oracle, including a second name for one file.
        (self.source / 'alias.txt').symlink_to(self.source / 'notes/a.txt')
        settings = {'source': str(self.source), 'pattern': '**/*.txt', 'lines': True}
        _, counts, records = self.run_import(settings, code=False)
        expected = ['alias.txt', 'notes/a.txt', 'odd/bang!name.txt', 'same id/a b.txt', 'same id/a_b.txt']
        self.assertEqual(sorted({r['origin']['path'] for r in records}), expected)
        self.assertEqual(counts['links_out'], 2)
        digest = hashlib.sha256(b'tuldok-external-import-v1\0')
        for name in expected:
            data = self.files['notes/a.txt' if name == 'alias.txt' else name]
            digest.update(name.encode() + b'\0' + hashlib.sha256(data).digest())
        self.assertEqual(steps.external_import_digest(settings), digest.hexdigest())
        (self.source / 'notes/b.jsonl').write_text('excluded')
        (self.temporary / 'outside/secret.txt').write_text('also excluded')
        self.assertEqual(steps.external_import_digest(settings), digest.hexdigest())
        (self.source / 'alias.txt').rename(self.source / 'renamed.txt')
        self.assertNotEqual(steps.external_import_digest(settings), digest.hexdigest())

    def test_unreadable_subtree_is_reported_and_cannot_verify_partial_contents(self):
        settings = {'source': str(self.source), 'pattern': '**/*.txt', 'lines': True}
        scan = os.scandir

        def restricted(directory):
            if directory == str(self.source / 'notes'):
                raise PermissionError('denied')
            return scan(directory)

        with mock.patch('os.scandir', restricted):
            _, counts, records = self.run_import(settings, code=False)
            self.assertEqual(counts['unreadable'], 1)
            self.assertTrue(any('could not be read' in line for line in self.said))
            self.assertNotIn('notes/a.txt', {r['origin']['path'] for r in records})
            with self.assertRaisesRegex(steps.StepError, 'Cannot verify every file'):
                steps.external_import_digest(settings)

    def test_by_pattern_with_a_kind_from_an_absolute_source(self):
        _, counts, records = self.run_import({'source': str(self.source), 'pattern': 'shapes/*.ply', 'kind': 'mesh'},
                                             code=False)
        self.assertEqual([(record['origin']['path'], record['kind']) for record in records],
                         [('shapes/faces.ply', 'mesh'), ('shapes/points.ply', 'mesh')])
        self.assertEqual(counts['links_out'], 1)   # the folder link is not a file the pattern can take

    def test_lines(self):
        _, counts, records = self.run_import({'source': 'data', 'pattern': 'notes/*', 'lines': True})
        texts = [(record['id'], record['text'], record['origin']) for record in records]
        self.assertEqual(texts, [
            ('notes__a.txt__1', 'first line', {'path': 'notes/a.txt', 'line': 1}),
            ('notes__a.txt__4', 'second line', {'path': 'notes/a.txt', 'line': 4}),
            ('notes__b.jsonl__1', 'from json', {'path': 'notes/b.jsonl', 'line': 1}),
            ('notes__b.jsonl__2', '{"other": 1}', {'path': 'notes/b.jsonl', 'line': 2}),
            ('notes__b.jsonl__3', '[1, 2]', {'path': 'notes/b.jsonl', 'line': 3})])
        for record in records:
            self.assertEqual(record['kind'], 'text')
            self.assertNotIn('path', record)
            self.assertEqual(record['sha256'], _sha(record['text'].encode('utf-8')))
            self.assertEqual(record['bytes'], len(record['text'].encode('utf-8')))
        self.assertEqual(counts['lines'], 5)

    def test_the_product_is_read_by_the_readers_with_its_hashes(self):
        output, _, records = self.run_import({'source': 'data', 'pattern': '**/*.txt', 'lines': True})
        product = inside.Product('run-import', str(output))
        listed = inside.records(product, limit=200)
        self.assertEqual(listed['source'], 'records.jsonl')
        self.assertEqual(listed['problems'], [])
        self.assertEqual(listed['total'], len(records))
        shown = {record['id']: record for record in listed['records']}
        for record in records:
            self.assertEqual(shown[record['id']]['sha256'], record['sha256'])
            self.assertEqual(shown[record['id']]['bytes'], record['bytes'])
            self.assertIsNone(shown[record['id']]['meta'])
        one = inside.record(product, records[0]['id'])
        self.assertEqual(one['content']['text'], records[0]['text'])
        self.assertEqual(one['record']['sha256'], records[0]['sha256'])

    def test_a_source_that_leaves_the_code_root(self):
        os.symlink(self.temporary / 'outside', self.code / 'away')
        with self.assertRaisesRegex(steps.StepError, 'outside the code root'):
            steps.import_files({'source': 'away', 'rights': RIGHTS}, str(self.output()), code_root=str(self.code),
                               out=self.said.append)


class Freeze(unittest.TestCase):
    """freeze on an imported product of ten text records, with two tasks."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.temporary = Path(directory.name)
        source = self.temporary / 'source'
        source.mkdir()
        for number in range(10):
            (source / f'r{number}.txt').write_text(f'record {number}\n', encoding='utf-8')
        self.product = self.temporary / 'product'
        self.product.mkdir()
        steps.import_files({'source': str(source), 'rights': RIGHTS}, str(self.product), out=lambda text: None)
        self.records = {record['id']: record for record in _records(self.product)}
        self.count = 0

    def lines(self, name, rows):
        path = self.temporary / f'{name}.jsonl'
        data = annotations.write(rows)
        path.write_bytes(data)
        return str(path), _sha(data)

    def task(self, name, rows, task='class', vocabulary=('good', 'bad')):
        path, digest = self.lines(name, rows)
        return {'reference': f'annotations/{name}', 'task': task, 'vocabulary': list(vocabulary), 'lines': path,
                'sha256': digest}

    def freeze(self, settings, tasks):
        self.count += 1
        output = self.temporary / f'frozen-{self.count}'
        output.mkdir()
        said = []
        counts = steps.freeze_records(settings, str(output), records=str(self.product), tasks=tasks,
                                      out=said.append)
        return output, counts, _records(output), said

    def accepted_all(self):
        return [_row(identifier, 'accepted', 'good', record['sha256'])
                for identifier, record in self.records.items()]

    def text_records(self, texts, **fields):
        records = [dict(id=f'doc-{i}', kind='text', text=text, **fields) for i, text in enumerate(texts)]
        (self.product / 'records.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in records))
        return [self.task('quality', [_row(r['id'], 'accepted', 'good') for r in records])]

    def test_two_copies_cannot_fill_two_independent_splits(self):
        tasks = self.text_records(['same document', 'same document'])
        with self.assertRaisesRegex(steps.StepError, '1 distinct content group'):
            self.freeze({'seed': 9, 'shares': {'train': 1, 'test': 1}}, tasks)
        self.assertFalse((self.temporary / 'frozen-1/records.jsonl').exists())
        _, _, frozen, _ = self.freeze({'seed': 9, 'shares': {'train': 1, 'test': 0}}, tasks)
        self.assertEqual([r['split'] for r in frozen], ['train', 'train'])

    def grouped(self, rows, *, selected=None, fields=('meta.speaker', 'origin.path'), seed=3, shares=None):
        path = self.product / 'records.jsonl'
        path.write_text(''.join(json.dumps(dict(kind='text', text=r['id']) | r) + '\n' for r in rows))
        tasks = [self.task('quality', [_row(r['id'], 'accepted', 'good') for r in rows])]
        settings = dict(seed=seed, shares=shares or {'test': 1, 'train': 1})
        if fields is not None:
            settings['group_by'] = list(fields)
        if selected is not None:
            settings['records'] = selected
        return self.freeze(settings, tasks)

    def test_default_freeze_respects_test_membership_even_outside_selection(self):
        rows = [dict(id='held', text='protected', split='test'), dict(id='copy', text='protected'),
                dict(id='new', split='unassigned')]
        for selected in (['held', 'new'], ['copy', 'new']):
            for shares in ({'train': 1}, {'train': 1, 'test': 0}):
                with self.subTest(selected=selected, shares=shares), self.assertRaisesRegex(
                        steps.StepError, 'unavailable split|zero requested weight'):
                    self.grouped(rows, selected=selected, shares=shares, fields=None, seed=42)
            for seed in [0, 42, 2026]:
                output, _, records, messages = self.grouped(rows, selected=selected, fields=None, seed=seed)
                self.assertEqual({r['id']: r['split'] for r in records}, {selected[0]: 'test', 'new': 'train'})
                report = json.loads((output / 'split-report.json').read_text())
                self.assertEqual((report['fixed_groups'], report['linked_unselected_records']), (1, 1))
                self.assertEqual(report['group_by'], [])
                self.assertTrue(any('unknown' in msg for msg in messages))
        # A separately held-out group does not prevent freezing only independent training examples.
        independent = self.grouped(rows, selected=['new'], fields=None, shares={'train': 1})[2]
        self.assertEqual([(r['id'], r['split']) for r in independent], [('new', 'train')])
        rows[1]['split'] = 'train'
        with self.assertRaisesRegex(steps.StepError, 'conflicting'):
            self.grouped(rows, selected=['copy', 'new'], fields=None)

    def test_default_freeze_protects_secondary_text_and_unannotated_bridges(self):
        for name in ('left', 'right', 'third'):
            (self.product / name).write_bytes(name.encode())
        rows = [dict(id=name, path=name, kind='audio', text='same transcript') for name in ('left', 'right')]
        with self.assertRaisesRegex(steps.StepError, 'independent source groups'):
            self.grouped(rows, fields=None, seed=42)
        rows += [dict(id='bridge', path='right', kind='audio', text='additional transcript'),
                 dict(id='third', path='third', kind='audio', text='additional transcript'),
                 dict(id='standalone', text='only here')]
        tasks = [self.task('quality', [_row(name, 'accepted', 'good') for name in ['left', 'third', 'standalone']])]
        for ordered in (rows, rows[::-1]):
            (self.product / 'records.jsonl').write_text(''.join(json.dumps({'kind': 'text', **r}) + '\n'
                                                               for r in ordered))
            output, _, frozen, _ = self.freeze(dict(seed=42, shares={'train': 1, 'test': 1}), tasks)
            splits = {r['id']: r['split'] for r in frozen}
            self.assertEqual(splits['left'], splits['third'])
            self.assertNotEqual(splits['left'], splits['standalone'])
            for row in frozen:
                if 'path' in row:
                    self.assertEqual((output / row['path']).read_bytes(), row['id'].encode())
            report = json.loads((output / 'split-report.json').read_text())
            self.assertEqual((report['selected_groups'], report['linked_unselected_records']), (2, 2))

    def test_fifty_thousand_records_share_files_and_transcripts(self):
        # Model many related records per source. Only excluded rows link different files.
        listing = self.product / 'records.jsonl'
        labels, neighbors, selected, fixed = {}, {}, [], {}
        with listing.open('w') as stream:
            for i in range(500):
                name = f'source-{i}'
                payload = name.ljust(32 * 1024, '.').encode()
                (self.product / name).write_bytes(payload)
                for j in range(100):
                    key = f'{i}-{j}'
                    text = f'paired {i // 2}' if j == 0 else f'transcript {key}'
                    row = dict(id=key, path=name, kind='audio', text=text)
                    if j == 1 and i % 2 == 0:
                        fixed[key] = row['split'] = ('train', 'validation', 'test')[i % 3]
                    if j >= 95:
                        selected.append(key)
                    print(json.dumps(row), file=stream)
                    # Reference adjacency lists use literal payloads, independent of Tuldok's hashes.
                    neighbors[key] = set()
                    for value in (payload, text.encode()):
                        other = labels.setdefault(value, key)
                        neighbors[other].add(key)
                        neighbors[key].add(other)
        expected = {}
        for anchor, split in fixed.items():
            todo = [anchor]
            while todo:
                key = todo.pop()
                if key not in expected:
                    expected[key] = split
                    todo.extend(neighbors[key])
        self.assertEqual(len(expected), 50000)
        tasks = [self.task('quality', [_row(key, 'accepted', 'good') for key in selected])]
        output, counts, rows, _ = self.freeze(dict(seed=42, shares=dict(train=8, validation=1, test=1)), tasks)
        self.assertEqual(counts['included'], 2500)
        self.assertEqual({r['id']: r['split'] for r in rows}, {key: expected[key] for key in selected})
        report = json.loads((output / 'split-report.json').read_text())
        self.assertEqual((report['selected_groups'], report['linked_unselected_records']), (250, 47500))
        self.assertEqual(report['fixed_groups'], 250)

    def test_shared_media_rechecks_each_digest_and_replaced_file_identity(self):
        path = self.product / 'clip'
        path.write_bytes(b'abcd')
        record = dict(id='first', kind='audio', path='clip', sha256=_sha(b'abcd'))
        root = str(self.product)
        with mock.patch.object(steps.integrity, '_digest', wraps=steps.integrity._digest) as read:
            for _ in range(20):
                self.assertEqual(steps._record_hash(root, dict(record), verify=True), record['sha256'])
            self.assertEqual(read.call_count, 1)
            with self.assertRaisesRegex(steps.StepError, 'second.*sha256'):
                steps._record_hash(root, dict(record, id='second', sha256='0' * 64), verify=True)
            original = path.stat()
            replacement = self.product / 'replacement'
            replacement.write_bytes(b'dcba')
            os.utime(replacement, ns=(original.st_atime_ns, original.st_mtime_ns))
            replacement.replace(path)
            with self.assertRaisesRegex(steps.StepError, 'first.*sha256'):
                steps._record_hash(root, dict(record), verify=True)
            self.assertEqual(read.call_count, 2)
        with mock.patch.object(steps, 'HASH_LIMIT', 3):
            self.assertIsNone(steps._record_hash(root, dict(record), verify=True))

    def test_plain_freeze_rejects_ambiguous_existing_assignments(self):
        tasks = self.text_records(['one', 'two'])
        listing = self.product / 'records.jsonl'
        original = listing.read_text()
        for extra in ('{"id":"doc-0","kind":"text","text":"one","split":"test"}',
                      '{"id":"held","kind":"text","text":"one","split":"test","split":null}',
                      '{"id":"held","kind":"text","text":"one","split":false}'):
            listing.write_text(original + extra + '\n')
            with self.assertRaisesRegex(steps.StepError, 'invalid|duplicate'):
                self.freeze(dict(seed=42, shares={'train': 1}), tasks)

    def test_unassigned_is_reserved_only_when_not_a_named_destination(self):
        rows = [dict(id='a', split='unassigned'), dict(id='b', split='train')]
        frozen = self.grouped(rows, fields=None, shares={'train': 1, 'unassigned': 1})[2]
        self.assertEqual({r['id']: r['split'] for r in frozen}, {'a': 'unassigned', 'b': 'train'})
        with self.assertRaisesRegex(steps.StepError, 'zero requested weight'):
            self.grouped(rows, fields=None, shares={'train': 1, 'unassigned': 0})

    def test_connected_sources_link_through_excluded_records_and_content(self):
        rows = [dict(id='one', meta={'speaker': ['A', 'B']}, origin={'path': 'first'}),
                dict(id='bridge', meta={'speaker': 'B'}, origin={'path': 'second'}),
                dict(id='more', meta={'speaker': 'C'}, origin={'path': 'second'}, text='repeat'),
                dict(id='two', meta={'speaker': 'D'}, origin={'path': 'third'}, text='repeat'),
                dict(id='other', meta={'speaker': 'first'}, origin={'path': 'B'})]
        selected = ['one', 'two', 'other']
        for seed in range(5):
            output, counts, frozen, _ = self.grouped(rows, selected=selected, seed=seed)
            splits = {r['id']: r['split'] for r in frozen}
            self.assertEqual(set(splits), set(selected))
            self.assertEqual(counts['not_named'], 2)
            self.assertEqual(splits['one'], splits['two'])
            self.assertNotEqual(splits['two'], splits['other'])
            report = json.loads((output / 'split-report.json').read_text())
            self.assertEqual(report['policy'], 'connected-sources-v1')
            self.assertEqual(report['input_records'], 5)
            self.assertEqual(report['selected_groups'], 2)
            self.assertEqual(report['groups_by_split'], {'train': 1, 'test': 1})
            members = [json.loads(line) for line in (output / 'split-groups.jsonl').read_text().splitlines()]
            self.assertEqual({r['id']: r['split'] for r in members}, splits)
            groups = {r['id']: r['group'] for r in members}
            self.assertEqual(groups['one'], groups['two'])
            self.assertNotEqual(groups['one'], groups['other'])
            again = self.grouped(rows[::-1], selected=selected[::-1], seed=seed)[0]
            for name in ('records.jsonl', 'split-report.json', 'split-groups.jsonl'):
                self.assertEqual((output / name).read_bytes(), (again / name).read_bytes())
        with self.assertRaisesRegex(steps.StepError, 'independent source groups'):
            self.grouped(rows, selected=['one', 'two'])

    def test_fixed_assignments_propagate_through_unselected_records(self):
        rows = [dict(id='a', meta={'trajectory': 'aaa'}), dict(id='b', meta={'trajectory': 'bbb'}),
                dict(id='held', meta={'trajectory': 'aaa'}, split='test')]
        options = dict(fields=['meta.trajectory'], selected=['a', 'b'])
        for seed in range(5):
            records = self.grouped(rows, **options, seed=seed)[2]
            self.assertEqual({r['id']: r['split'] for r in records}, {'a': 'test', 'b': 'train'})
        with self.assertRaisesRegex(steps.StepError, 'zero|unavailable'):
            self.grouped(rows, **options, shares={'train': 1, 'test': 0})
        rows[0]['split'] = 'train'
        with self.assertRaisesRegex(steps.StepError, 'conflicting'):
            self.grouped(rows, **options)
        rows[0]['split'] = rows[1]['split'] = 'test'
        with self.assertRaisesRegex(steps.StepError, 'too few'):
            self.grouped(rows, **options)

    def test_missing_or_ambiguous_lineage_never_becomes_an_independent_source(self):
        selected = [dict(id='a', meta={'video': 'A'}), dict(id='b', meta={'video': 'B'})]
        for bad in ({}, {'meta': {}}, {'meta': {'video': []}}, {'meta': {'video': ['A', None]}},
                    {'meta': {'video': ' '}}, {'meta': {'video': ' A'}}, {'meta': {'video': True}},
                    {'meta': {'video': 'C'}, 'sha256': '0' * 64}):
            with self.subTest(bad=bad), self.assertRaisesRegex(steps.StepError, 'hidden'):
                self.grouped([*selected, dict(id='hidden', **bad)], selected=['a', 'b'], fields=['meta.video'])
        path = self.product / 'records.jsonl'
        settings = dict(seed=3, shares={'train': 1, 'test': 1}, group_by=['meta.video'])
        tasks = self.text_records(['hello', 'goodbye'], meta={'video': 'same'})
        initial = path.read_text()
        for extra in ('bad json', initial.splitlines()[0], '{"id":"c","kind":"text","text":"a","text":"b"}'):
            path.write_text(initial + extra + '\n')
            with self.assertRaisesRegex(steps.StepError, 'invalid|duplicate'):
                self.freeze(settings, tasks)

    def test_independence_is_unknown_when_only_content_was_checked(self):
        tasks = self.text_records(['hello', 'goodbye'], meta={'video': 'same'})
        output, _, _, said = self.freeze(dict(seed=3, shares={'train': 1, 'test': 1}), tasks)
        self.assertTrue(any('group_by' in line and 'unknown' in line for line in said))
        self.assertFalse((output / 'split-report.json').exists())

    def test_distinct_files_cannot_collapse_into_one_address_across_splits(self):
        contents = {'x.txt': b'alpha', 'files/x.txt': b'beta', 'files/x-2.txt': b'gamma'}
        rows = []
        for number, (name, data) in enumerate(contents.items()):
            (self.product / name).write_bytes(data)
            rows.append(dict(id=str(number), path=name, kind='text', meta={'video': str(number)}))
        (self.product / 'records.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))
        tasks = [self.task('quality', [_row(r['id'], 'accepted', 'good') for r in rows])]
        for fields in ({}, {'group_by': ['meta.video']}):
            output, _, frozen, _ = self.freeze(dict(seed=42, shares={'test': 1, 'train': 1}, **fields), tasks)
            self.assertEqual(len({r['path'] for r in frozen}), 3)
            self.assertEqual({r['split'] for r in frozen}, {'train', 'test'})
            for record in frozen:
                payload = (output / record['path']).read_bytes()
                self.assertEqual(payload, contents[rows[int(record['id'])]['path']])
                self.assertEqual(_sha(payload), record['sha256'])
        selection = self.temporary / 'selection'
        selection.mkdir()
        steps.select_records(dict(records=[r['id'] for r in rows]), selection, records=self.product, out=lambda _: None)
        self.assertEqual({(selection / r['path']).read_bytes() for r in _records(selection)}, set(contents.values()))
        self.assertEqual({name: (self.product / name).read_bytes() for name in contents}, contents)

    def test_post_copy_content_is_checked_against_the_grouped_bytes(self):
        def damaged_copy(source, target):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            Path(target).write_bytes(b'unexpected')
            return 'copy'

        tasks = [self.task('quality', self.accepted_all())]
        with mock.patch.object(steps, '_place', damaged_copy), self.assertRaisesRegex(steps.StepError, 'changed'):
            self.freeze(dict(seed=1, shares={'test': 1, 'train': 1}), tasks)

    def test_strict_grouping_uses_the_metadata_shown_by_inspection(self):
        rows = [dict(id='a', speaker='shared'), dict(id='b', speaker='shared'), dict(id='c', speaker='other')]
        records = self.grouped(rows, fields=['meta.speaker'])[2]
        splits = {record['id']: record['split'] for record in records}
        self.assertEqual(splits['a'], splits['b'])
        self.assertNotEqual(splits['a'], splits['c'])

    def test_grouping_covers_shared_inline_text_beside_distinct_media(self):
        rows = []
        for key in ('a', 'b', 'c'):
            (self.product / key).write_bytes(key.encode())
            rows.append(dict(id=key, path=key, kind='audio', text='shared transcript' if key != 'c' else 'other',
                             meta={'speaker': key}))
        records = self.grouped(rows, fields=['meta.speaker'])[2]
        self.assertEqual(len({r['split'] for r in records if r['text'] == 'shared transcript'}), 1)
        with self.assertRaisesRegex(steps.StepError, 'independent source groups'):
            self.grouped(rows, fields=['meta.speaker'], selected=['a', 'b'])

    def test_grouped_inputs_require_all_records_to_be_readable(self):
        rows = [dict(id='a', speaker='one'), dict(id='b', speaker='two'), dict(id='bridge', speaker=['one', 'two'])]
        with self.assertRaisesRegex(steps.StepError, 'bridge'):
            self.grouped([*rows[:2], dict(rows[2], path='absent.wav')], fields=['meta.speaker'], selected=['a', 'b'])
        with self.assertRaisesRegex(steps.StepError, 'oversized'):
            self.grouped([*rows[:2], dict(rows[2], text='x' * steps.LINE_BYTES)],
                         fields=['meta.speaker'], selected=['a', 'b'])
        with self.assertRaisesRegex(steps.StepError, 'independent source groups'):
            self.grouped([dict(id='a', speaker='René'), dict(id='b', speaker='Rene\u0301')],
                         fields=['meta.speaker'])

    def test_duplicate_groups_stay_whole_and_populate_positive_shares(self):
        tasks = self.text_records(['a', 'b', 'a', 'b', 'b', 'a'], hash='external field')
        for seed in range(4):
            settings = {'seed': seed, 'shares': {'train': 2, 'test': 1, 'unused': 0}}
            _, counts, frozen, said = self.freeze(settings, tasks)
            self.assertEqual(counts['included'], 6)
            self.assertEqual([r['split'] for r in frozen], ['test'] * 3 + ['train'] * 3)
            for text in ('a', 'b'):
                copies = [r for r in frozen if r['text'] == text]
                self.assertEqual(len({r['split'] for r in copies}), 1)
                self.assertEqual({r['sha256'] for r in copies}, {_sha(text.encode())})
            self.assertEqual(self.freeze(settings, tasks)[2], frozen)
            self.assertTrue(any('test 3, train 3, unused 0' in line for line in said))

    def test_content_check_detects_false_input_digest(self):
        tasks = self.text_records(['doc', 'doc'], sha256='0' * 64)
        with self.assertRaisesRegex(steps.StepError, 'doc-0.*sha256'):
            self.freeze({'seed': 1, 'shares': {'train': 1, 'test': 1}}, tasks)

    def test_reserves_groups_for_other_splits_even_with_extreme_shares(self):
        tasks = self.text_records(['a'] * 10 + ['b', 'c'])
        shares = {'a': 1000000, 'b': 0, 'c': 1, 'd': 1}
        for seed in range(6):
            frozen = self.freeze({'seed': seed, 'shares': shares}, tasks)[2]
            self.assertEqual(len(frozen), 12)
            self.assertEqual({r['split'] for r in frozen}, {'a', 'c', 'd'})
            self.assertEqual(len({(r['split'], r['text']) for r in frozen}), 3)

    def test_tiny_selection_warns_of_empty_evaluation_split(self):
        tasks = self.text_records(['one'])
        _, _, frozen, said = self.freeze({'seed': 0, 'shares': {'test': 1, 'train': 3}}, tasks)
        self.assertEqual([r['split'] for r in frozen], ['train'])
        self.assertTrue(any('no records in test' in line for line in said))

    def test_unverified_archive_members_cannot_establish_split_independence(self):
        (self.product / 'source.zip').write_bytes(b'opaque')
        tasks = self.text_records(['a', 'b'], path='source.zip!item', sha256='0' * 64)
        with self.assertRaisesRegex(steps.StepError, 'Cannot verify content'):
            self.freeze({'seed': 1, 'shares': {'train': 1, 'test': 1}}, tasks)
        self.assertEqual(len(self.freeze({'seed': 1, 'shares': {'all': 1}}, tasks)[2]), 2)
        tasks = self.text_records(['a', 'b'], path='source.zip!item', sha256='0' * 64, split='train')
        self.assertEqual(len(self.freeze({'seed': 1, 'shares': {'train': 1}}, tasks)[2]), 2)
        with self.assertRaises(steps.StepError):
            self.freeze({'seed': 1, 'shares': {'test': 1}}, tasks)

    def test_duplicate_files_with_distinct_paths_do_not_leak(self):
        a, b = list(self.records.values())[:2]
        records = [dict(id=key, kind='file', path=record['path']) for key, record in zip('abc', (a, b, a))]
        tasks = [self.task('quality', [_row(r['id'], 'accepted', 'good') for r in records])]
        records[2]['path'] = 'copy.txt'
        (self.product / 'copy.txt').write_bytes((self.product / a['path']).read_bytes())
        (self.product / 'records.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in records))
        for seed in range(6):
            frozen = self.freeze({'seed': seed, 'shares': {'test': 1, 'train': 1}}, tasks)[2]
            splits = {r['id']: r['split'] for r in frozen}
            self.assertEqual(splits['a'], splits['c'])
            self.assertNotEqual(splits['a'], splits['b'])

    def test_splits_by_the_shares_the_same_for_a_seed(self):
        tasks = [self.task('quality', self.accepted_all())]
        settings = {'seed': 7, 'shares': {'train': 8, 'validation': 1, 'test': 1}}
        output, counts, frozen, _ = self.freeze(settings, tasks)
        self.assertEqual([record['split'] for record in frozen], ['test'] + ['train'] * 8 + ['validation'])
        self.assertEqual(counts['included'], 10)
        again = self.freeze(settings, tasks)[2]
        self.assertEqual(frozen, again)
        other = self.freeze({**settings, 'seed': 8}, tasks)[2]
        self.assertNotEqual([record['id'] for record in frozen], [record['id'] for record in other])
        self.assertEqual(sorted(record['id'] for record in frozen), sorted(record['id'] for record in other))
        # The order is the SHA-256 of the seed and the record's hash.
        expected = sorted(self.records.values(), key=lambda record: steps.order_key(7, record['sha256'], record['id']))
        self.assertEqual([record['id'] for record in frozen], [record['id'] for record in expected])
        for record in frozen:
            source = self.records[record['id']]
            self.assertEqual(record['sha256'], source['sha256'])
            self.assertEqual(record['annotations'], {'quality': {'state': 'accepted', 'value': 'good'}})
            self.assertEqual(os.stat(output / record['path']).st_ino, os.stat(self.product / source['path']).st_ino)
            self.assertEqual(list(record)[-2:], ['split', 'annotations'])

    def test_includes_by_state_and_leaves_out_stale_ones(self):
        ids = sorted(self.records)
        rows = [_row(ids[0], 'accepted', 'good', self.records[ids[0]]['sha256']),
                _row(ids[1], 'accepted', 'bad', None),                          # tied by id alone
                _row(ids[2], 'needs-work', 'bad', self.records[ids[2]]['sha256']),
                _row(ids[3], 'rejected', None, self.records[ids[3]]['sha256']),
                _row(ids[4], 'accepted', 'good', '0' * 64),                    # its content differs
                _row('gone', 'accepted', 'good', '1' * 64),                     # its record is gone
                _row(ids[5], 'draft', None, self.records[ids[5]]['sha256'])]
        captions = [_row(ids[0], 'draft', 'a caption', self.records[ids[0]]['sha256']),
                    _row(ids[1], 'accepted', 'stale caption', '2' * 64),
                    _row(ids[9], 'accepted', 'not taken', None)]
        tasks = [self.task('quality', rows), self.task('captions', captions, task='text', vocabulary=())]
        _, counts, frozen, said = self.freeze({'seed': 1, 'shares': {'all': 1}}, tasks)
        self.assertEqual(sorted(record['id'] for record in frozen), [ids[0], ids[1]])
        carried = {record['id']: record['annotations'] for record in frozen}
        self.assertEqual(carried[ids[0]], {'quality': {'state': 'accepted', 'value': 'good'},
                                           'captions': {'state': 'draft', 'value': 'a caption'}})
        self.assertEqual(carried[ids[1]], {'quality': {'state': 'accepted', 'value': 'bad'}})
        self.assertEqual((counts['stale'], counts['excluded'], counts['unannotated'], counts['stale_other']),
                         (2, 3, 4, 1))
        self.assertIn('2 annotations of quality are stale (the record is gone or its content differs) and were '
                      'left out.', said)
        self.assertTrue(any(line.startswith('{"format":"tuldok_progress_v1","stage":"freeze"') for line in said))
        wider = self.freeze({'seed': 1, 'shares': {'all': 1}, 'include': ['accepted', 'needs-work', 'draft']},
                            tasks)[2]
        self.assertEqual(sorted(record['id'] for record in wider), [ids[0], ids[1], ids[2], ids[5]])

    def test_a_changed_line_file_is_refused(self):
        task = self.task('quality', self.accepted_all())
        task['sha256'] = '3' * 64
        with self.assertRaisesRegex(steps.StepError, 'not the file the build read'):
            self.freeze({'seed': 1, 'shares': {'all': 1}}, [task])


class Checked(unittest.TestCase):
    """check: the step's settings, inputs and tasks (section 6), on a folder written by the test."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.folder = self.root / 'project'
        _write_project(self.root, uuid.uuid4().hex)

    def problems(self):
        report = check.check_folder(self.folder)
        return {(problem.severity, problem.path, problem.pointer, problem.message) for problem in report.problems}

    def write(self, reference, document):
        path = self.folder / f'{reference}.json'
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(document, indent=2) + '\n', encoding='utf-8')

    def test_the_fixture_checks(self):
        self.assertEqual({problem for problem in self.problems() if problem[0] == 'error'}, set())

    def test_freeze_group_fields_are_checked_before_launch(self):
        frozen = _freeze_definition(['annotations/quality'])
        for fields in (None, [], 'path', ['id'], ['meta.'], ['meta.a', 'meta.a'], ['meta.a', 10],
                       ['origin.path', {}], ['meta.speaker name'], ['meta.a.b']):
            frozen['run']['settings']['group_by'] = fields
            self.write('datasets/frozen', frozen)
            with self.subTest(fields=fields):
                self.assertIn('/run/settings/group_by', {p for level, _, p, _ in self.problems() if level == 'error'})
        frozen['run']['settings']['group_by'] = ['meta.speaker', 'origin.path']
        self.write('datasets/frozen', frozen)
        self.assertFalse([item for item in self.problems() if item[0] == 'error'])

    def test_temporal_controls_are_checked_before_launch(self):
        frozen = _freeze_definition(['annotations/quality'])
        window = dict(start='meta.begin', end='meta.stop', unit='frame', gap=2)
        shares = {'shares': {'train': 1, 'test': 1}}
        clock = dict(window, test_from=12, validation_from=8)
        source = dict(window, source='origin.path')
        for bad, weights in [(None, {}), ([], {}), (window, {}), (source, {}), (clock, shares),
                             (dict(source, test_from=42), shares), (dict(source, source='id'), shares),
                             (dict(clock, validation_from=10), {}), (dict(clock, gap=-1), {}),
                             (dict(clock, end='meta.begin'), {}), (dict(clock, unit=''), {}),
                             (dict(clock, start=['meta.time']), {}), (dict(clock, gap=True), {}),
                             (dict(clock, validation_from=2.5), {}), (dict(clock, extra=None), {}),
                             (dict(clock, test_from=2**53), {}), (dict(clock, test_from=2**53-1), {}),
                             (dict(clock, validation_from=-(2**53)+2), {})]:
            frozen['run']['settings'] = dict(seed=0, temporal=bad, **weights)
            self.write('datasets/frozen', frozen)
            with self.subTest(bad=bad):
                self.assertIn('/run/settings/temporal', {p for level, _, p, _ in self.problems() if level == 'error'})
        for valid, weights in [(clock, {}), (source, shares)]:
            frozen['run']['settings'] = dict(seed=0, temporal=valid, **weights)
            self.write('datasets/frozen', frozen)
            self.assertFalse([item for item in self.problems() if item[0] == 'error'])

    def test_an_absolute_source_is_a_warning(self):
        self.write('datasets/raw', _import_definition({'source': str(self.root / 'code' / 'data')}))
        self.assertIn(('warning', 'datasets/raw.json', '/run/settings/source',
                       f'The source {self.root / "code" / "data"} is absolute, so this dataset can be built on this '
                       'machine only; give a path relative to the code root.'), self.problems())

    def test_settings_and_fields_a_step_does_not_take(self):
        document = _import_definition({'source': 'missing', 'kind': 'video', 'lines': 'yes', 'extra': 1,
                                       'pattern': '../x'})
        del document['run']['settings']['rights']
        document['run'].update(command=['python', 'x.py'], environment='environments/none',
                               outputs={'data': {'path': 'x', 'role': 'data'}})
        self.write('datasets/raw', document)
        found = {(pointer, severity) for severity, path, pointer, _ in self.problems() if path == 'datasets/raw.json'}
        for pointer in ('/run/settings/rights', '/run/settings/kind', '/run/settings/lines', '/run/settings/extra',
                        '/run/settings/pattern', '/run/settings/source', '/run/command', '/run/environment',
                        '/run/outputs'):
            self.assertIn((pointer, 'error'), found)

    def test_a_freeze_by_a_task_of_another_dataset(self):
        self.write('datasets/elsewhere', _import_definition({'source': 'data'}))
        self.write('annotations/other-place', {'format': 'tuldok_definition_v1', 'kind': 'annotation',
                                               'title': 'Elsewhere', 'dataset': 'datasets/elsewhere',
                                               'task': 'review'})
        frozen = _freeze_definition(['annotations/quality', 'annotations/other-place'])
        frozen['run']['settings'] = {'seed': 1.5, 'shares': {'train': 0}, 'include': ['accepted', 'accepted']}
        self.write('datasets/frozen', frozen)
        problems = self.problems()
        self.assertIn(('error', 'datasets/frozen.json', '/run/annotations/1',
                       'annotations/other-place annotates datasets/elsewhere, not datasets/raw, the input of this '
                       'freeze; name a task of its input.'), problems)
        found = {pointer for severity, path, pointer, _ in problems if path == 'datasets/frozen.json'}
        self.assertTrue({'/run/settings/seed', '/run/settings/shares', '/run/settings/include'} <= found)

    def test_a_plan_shows_the_step_and_notes_a_task_elsewhere(self):
        definitions = {path.parent.name + '/' + path.stem: json.loads(path.read_text(encoding='utf-8'))
                       for path in self.folder.glob('*/*.json')}
        definitions['annotations/quality']['dataset'] = 'datasets/frozen'
        made = plan.make_plan(definitions, ['datasets/frozen'])
        shown = {step['reference']: (step['command'], step['environment'], step['step'], step['annotations'])
                 for step in made['steps']}
        self.assertEqual(shown, {'datasets/raw': (['tuldok', 'import'], None, 'import', []),
                                 'datasets/frozen': (['tuldok', 'freeze'], None, 'freeze',
                                                     ['annotations/quality', 'annotations/captions'])})
        self.assertIn('datasets/frozen freezes by annotations/quality, which annotates datasets/frozen, not its '
                      'input datasets/raw; it fails when built.', made['notes'])


# ------------------------------------------------------------- a project

def _import_definition(settings):
    return {'format': 'tuldok_definition_v1', 'kind': 'dataset', 'title': 'Imported',
            'run': {'step': 'import', 'settings': {'rights': RIGHTS, **settings}}}


def _freeze_definition(tasks):
    return {'format': 'tuldok_definition_v1', 'kind': 'dataset', 'title': 'Frozen',
            'run': {'step': 'freeze', 'inputs': {'records': 'datasets/raw'}, 'annotations': tasks,
                    'settings': {'seed': 11, 'shares': {'train': 3, 'test': 1}}}}


def _write_project(root, project_id):
    """root/project (the folder, code_root ../code) and root/code (a source tree, and a decoy of Tuldok's steps)."""
    folder, code = root / 'project', root / 'code'
    for directory in ('datasets', 'annotations'):
        (folder / directory).mkdir(parents=True)
    (folder / 'tuldok.json').write_text(json.dumps({'format': 'tuldok_project_v1', 'id': project_id,
                                                    'name': 'Steps test project', 'code_root': '../code'},
                                                   indent=2) + '\n', encoding='utf-8')
    definitions = {
        'datasets/raw': _import_definition({'source': 'data', 'pattern': '**/*.txt'}),
        'datasets/frozen': _freeze_definition(['annotations/quality', 'annotations/captions']),
        'annotations/quality': {'format': 'tuldok_definition_v1', 'kind': 'annotation', 'title': 'Quality',
                                'dataset': 'datasets/raw', 'task': 'class', 'vocabulary': ['good', 'bad']},
        'annotations/captions': {'format': 'tuldok_definition_v1', 'kind': 'annotation', 'title': 'Captions',
                                 'dataset': 'datasets/raw', 'task': 'text'},
        'annotations/unrelated': {'format': 'tuldok_definition_v1', 'kind': 'annotation', 'title': 'Unrelated',
                                  'dataset': 'datasets/raw', 'task': 'review'},
    }
    for reference, document in definitions.items():
        (folder / f'{reference}.json').write_text(json.dumps(document, indent=2) + '\n', encoding='utf-8')
    for number in range(8):
        path = code / 'data' / f'item-{number}.txt'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f'item {number}\n', encoding='utf-8')
    decoy = code / 'tuldok_project'
    decoy.mkdir()
    (decoy / '__init__.py').write_text('', encoding='utf-8')
    (decoy / 'steps.py').write_text('import sys\nprint("the snapshot\'s code was imported", file=sys.stderr)\n'
                                    'sys.exit(3)\n', encoding='utf-8')


def _writable(root):
    for current, directories, _files in os.walk(root):
        for name in directories:
            path = os.path.join(current, name)
            if not os.path.islink(path):
                os.chmod(path, 0o755)


@unittest.skipUnless(DATABASE, 'TULDOK_DATABASE_URL is not set; database tests need a disposable cluster.')
class Built(unittest.TestCase):
    """import and freeze built for real by builds.execute, and the frozen dataset's out-of-date state."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / 'repository'
        self.root.mkdir()
        self.home = Path(directory.name) / 'home'
        self.addCleanup(_writable, self.home)
        patcher = mock.patch.dict(os.environ, {local.HOME_VARIABLE: str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.project_id = uuid.uuid4().hex
        _write_project(self.root, self.project_id)
        self.folder = self.root / 'project'
        self.git('init', '-q')
        self.commit('The project.')
        self.addCleanup(store.drop_project, self.project_id)

    def git(self, *arguments):
        subprocess.run([*GIT, '-C', str(self.root), *arguments], check=True, capture_output=True, timeout=60)

    def commit(self, message):
        self.git('add', '-A')
        self.git('commit', '-q', '-m', message)

    def opened(self):
        return store.open_project(self.folder)

    def build(self, *targets, scratch=False):
        with self.opened() as project:
            made = plan.build_plan(project, list(targets), working_files=scratch)
        done = builds.execute(self.folder, made, confirm=lambda given: True, scratch=scratch)
        self.assertTrue(done['ok'], done)
        return done

    def status(self):
        with self.opened() as project:
            return builds.status(project)

    def product(self, reference):
        with self.opened() as project:
            found = builds.products(project, reference)
        return found[0]

    def write_lines(self, name, rows):
        (self.folder / 'annotations' / f'{name}.jsonl').write_bytes(annotations.write(rows))

    def test_contamination_uses_the_named_historical_product_and_fails_closed(self):
        from test_tuldok_project_cli import run
        from tuldok_project import v1

        (self.root / 'code/data/item-0.txt').write_text('inside a hidden benchmark question today\n')
        self.commit('Training corpus')
        self.build('datasets/raw')
        training = self.product('datasets/raw')
        original = training['run_id']
        (self.root / 'code/data/item-0.txt').write_text('unrelated replacement text\n')
        questions = self.root / 'code/questions'
        questions.mkdir()
        (questions / 'exam.txt').write_text('the HIDDEN benchmark question here\nfresh question\n')
        settings = dict(source='questions', pattern='*.txt', lines=True)
        (self.folder / 'datasets/exam.json').write_text(json.dumps(_import_definition(settings)))
        self.commit('Replace the training text and add a separate benchmark')
        self.build('datasets/raw', 'datasets/exam')
        replacement = self.product('datasets/raw')['run_id']
        exam = self.product('datasets/exam')['run_id']
        self.assertNotEqual(original, replacement)
        result = v1.contamination(self.folder, original, exam, phrase_words=3)
        self.assertEqual(result['training']['run'], original)
        self.assertEqual(result['matched'], 1)
        self.assertEqual(result['examples'], [dict(benchmark='exam.txt__1', training_by_reason={'phrase': 'item-0.txt'})])
        self.assertEqual(v1.capabilities()['contamination']['format'], result['format'])
        args = ['contamination', self.folder, original[:10], exam[:10], '--phrase-words', '3']
        checked = run(*args, '--json', '--fail-on-overlap')
        self.assertEqual(checked.returncode, 3, checked.stderr)
        self.assertEqual(json.loads(checked.stdout), result)
        shown = run(*args)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('1 of 2 benchmark records', shown.stdout)
        self.assertIn('Independence remains unknown', shown.stdout)
        self.assertTrue(v1.capabilities()['contamination']['phrase_details'])
        detailed = v1.contamination(self.folder, original, exam, phrase_words=3, phrase_details=True)
        self.assertEqual(detailed['phrase_coverage'], dict(words=7, covered_words=3, matched_windows=1))
        checked = run(*args, '--json', '--phrase-details', '--fail-on-overlap')
        self.assertEqual(checked.returncode, 3, checked.stderr)
        self.assertEqual(json.loads(checked.stdout), detailed)
        shown = run(*args, '--phrase-details')
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('3 of 7 normalized benchmark words', shown.stdout)
        self.assertIn('benchmark inline at 1 and training', shown.stdout)
        self.assertNotIn('hidden', shown.stdout.lower())
        args[2] = replacement
        clear = run(*args, '--json', '--fail-on-overlap')
        self.assertEqual(clear.returncode, 0, clear.stderr)
        self.assertEqual(json.loads(clear.stdout)['status'], 'no_match')
        args[2] = original
        path = Path(training['directory']) / 'records.jsonl'
        path.chmod(0o644)
        path.write_bytes(path.read_bytes().replace(b'item-0', b'item-X'))
        damaged = run(*args, '--json', '--fail-on-overlap')
        self.assertEqual(damaged.returncode, 1, damaged.stderr)
        self.assertIn('Cannot verify training', damaged.stderr)
        self.assertFalse(damaged.stdout)

    def test_larger_corpus_needs_an_explicit_budget_and_reports_the_last_training_witness(self):
        from test_tuldok_project_cli import run
        from tuldok_project import environments, v1

        (self.folder / 'environments').mkdir()
        (self.folder / 'environments/local.json').write_text(json.dumps(dict(
            format='tuldok_definition_v1', kind='environment', title='CPU', device='cpu',
            python=f'{sys.version_info.major}.{sys.version_info.minor}', packages={})))
        (self.root / 'code/corpus.py').write_text("""import json, pathlib, sys
with (pathlib.Path(sys.argv[1]) / 'records.jsonl').open('w') as out:
    for i in range(1024):
        print(json.dumps(dict(id=str(i), kind='text', split='train', text='x'*32768 + f' key p{i} tail')), file=out)
    print(json.dumps(dict(id='q', kind='text', split='test', text='key p1023 tail')), file=out)
""")
        data = dict(format='tuldok_definition_v1', kind='dataset', title='Corpus',
                    run=dict(command=['python', 'corpus.py', '{output}'], environment='environments/local',
                             outputs={'data': dict(path='records.jsonl', role='data')}, sources=['corpus.py']))
        (self.folder / 'datasets/corpus.json').write_text(json.dumps(data))
        self.commit('Build larger manifest.')
        with self.opened() as project:
            self.assertTrue(environments.connect(project, 'environments/local', sys.executable)['ok'])
        self.build('datasets/corpus')
        product = self.product('datasets/corpus')
        key = product['run_id']
        args = ['contamination', self.folder, key, key, '--train-split', 'train', '--benchmark-split', 'test',
                '--phrase-words', '3', '--fail-on-overlap']
        for options in ([], ['--corpus-mib', '0'], ['--corpus-mib', '4097']):
            refused = run(*args, *options, '--json')
            self.assertEqual((refused.returncode, refused.stdout), (1, ''))
            self.assertIn('corpus', refused.stderr)
        expected = v1.contamination(self.folder, key, key, train_split='train', benchmark_split='test',
                                    phrase_words=3, corpus_mib=64)
        self.assertEqual(expected['examples'], [dict(benchmark='q', training_by_reason=dict(phrase='1023'))])
        self.assertEqual(expected['training']['phrase_windows'], 2048)
        self.assertEqual(expected['benchmark']['phrase_windows'], 1)
        actual = run(*args, '--corpus-mib', '64', '--json')
        self.assertEqual(actual.returncode, 3, actual.stderr)
        self.assertEqual(json.loads(actual.stdout), expected)
        shown = run(*args, '--corpus-mib', '64')
        self.assertEqual(shown.returncode, 3, shown.stderr)
        self.assertIn('2048 phrase windows', shown.stdout)
        self.assertIn('64 MiB', shown.stdout)
        self.assertIn('q  phrase → 1023', shown.stdout)
        self.assertEqual(self.product('datasets/corpus')['run_id'], key)

    def check_legacy_split(self, scratch):
        self.write_lines('quality', [_row(f'item-{i}.txt', 'accepted', 'good') for i in range(8)])
        self.commit('Accept all records')
        self.build('datasets/frozen', scratch=scratch)
        old = self.product('datasets/frozen')
        original = _records(old['directory'])
        with self.opened() as project:
            project._execute("UPDATE {schema}.runs SET dependencies = dependencies - 'split_policy' WHERE id = %s",
                             (old['run_id'],))
        status = self.status()
        self.assertEqual(status['datasets/raw']['state'], 'built')
        self.assertEqual(status['datasets/frozen']['state'], 'out-of-date')
        self.assertIn('split policy', ' '.join(status['datasets/frozen']['causes']))
        rebuilt = self.build('datasets/frozen', scratch=scratch)
        self.assertEqual([s['reference'] for s in rebuilt['steps']], ['datasets/frozen'])
        self.assertEqual(_records(old['directory']), original)
        self.assertEqual(self.status()['datasets/frozen']['state'], 'built')
        self.assertEqual(self.build('datasets/frozen', scratch=scratch)['steps'], [])

    def test_legacy_committed_split_needs_review(self):
        self.check_legacy_split(False)

    def test_legacy_scratch_split_needs_review(self):
        self.check_legacy_split(True)

    def check_previous_policies(self, scratch):
        single = _freeze_definition(['annotations/quality'])
        single['run']['settings']['shares'] = {'train': 1}
        picked = dict(format='tuldok_definition_v1', kind='dataset', title='Picked',
                      run=dict(step='select', inputs=dict(records='datasets/raw'), settings={'records': ['item-0.txt']}))
        for name, document in [('single', single), ('picked', picked)]:
            (self.folder / f'datasets/{name}.json').write_text(json.dumps(document))
        self.write_lines('quality', [_row(f'item-{i}.txt', 'accepted', 'good') for i in range(8)])
        self.commit('Compare single and multiple destinations.')
        policies = {'datasets/single': 'record-paths-v1', 'datasets/frozen': 'whole-content-v2'}
        targets = [*policies, 'datasets/picked']
        self.build(*targets, scratch=scratch)
        old = {name: self.product(name) for name in targets}
        with self.opened() as project:
            for name, policy in policies.items():
                run = old[name]['run_id']
                recorded = project._execute("SELECT scratch, dependencies->>'split_policy' "
                                            "FROM {schema}.runs WHERE id = %s", (run,)).fetchone()
                self.assertEqual(tuple(recorded), (scratch, 'whole-content-v3+oriented-rgb-v1'))
                project._execute("UPDATE {schema}.runs SET dependencies = dependencies || "
                                 "jsonb_build_object('split_policy', %s::text) WHERE id = %s", (policy, run))
        status = self.status()
        for name in policies:
            self.assertEqual(status[name]['state'], 'out-of-date')
        self.assertEqual(status['datasets/picked']['state'], 'built')
        self.assertEqual(status['datasets/raw']['state'], 'built')
        done = self.build(*targets, scratch=scratch)
        self.assertEqual({r['reference'] for r in done['steps']}, set(policies))
        for name in policies:
            self.assertEqual(_records(self.product(name)['directory']), _records(old[name]['directory']))
        self.assertEqual(self.build(*targets, scratch=scratch)['steps'], [])

    def test_previous_default_policies_in_scratch_products(self):
        self.check_previous_policies(True)

    def test_previous_default_policies_in_committed_products(self):
        self.check_previous_policies(False)

    def test_second_freeze_preserves_first_holdout_and_refuses_train_only_reassignment(self):
        self.write_lines('quality', [_row(f'item-{i}.txt', 'accepted', 'good') for i in range(8)])
        self.commit('Accept all records.')
        self.build('datasets/frozen')
        first = self.product('datasets/frozen')
        original = _records(first['directory'])
        target = 'datasets/reviewed'
        review = json.loads((self.folder / 'annotations/quality.json').read_text())
        review['dataset'] = 'datasets/frozen'
        (self.folder / 'annotations/reviewed.json').write_text(json.dumps(review))
        self.write_lines('reviewed', [_row(r['id'], 'accepted', 'good', r['sha256']) for r in original])
        definition = _freeze_definition(['annotations/reviewed'])
        definition['run']['inputs']['records'] = 'datasets/frozen'
        settings = definition['run']['settings']
        settings.update(seed=999, shares={'train': 1, 'test': 1})
        path = self.folder / (target + '.json')
        path.write_text(json.dumps(definition))
        self.commit('Use different weights on a previously partitioned input.')
        self.assertEqual([s['reference'] for s in self.build(target)['steps']], [target])
        product = self.product(target)
        before = {r['id']: r['split'] for r in original}
        self.assertEqual({r['id']: r['split'] for r in _records(product['directory'])}, before)
        audit = json.loads((Path(product['directory']) / 'split-report.json').read_text())
        self.assertEqual((audit['fixed_groups'], audit['policy']), (8, 'whole-content-v3'))
        settings['shares'] = {'train': 1}
        path.write_text(json.dumps(definition))
        self.commit('Request training on everything.')
        with self.opened() as project:
            made = plan.build_plan(project, [target])
            self.assertTrue(any('existing splits' in note for note in made['notes']))
        refused = builds.execute(self.folder, made, confirm=lambda given: True)
        self.assertFalse(refused['ok'])
        self.assertIn("unavailable split 'test'", (Path(refused['steps'][-1]['directory']) / 'stderr.log').read_text())
        self.assertEqual(_records(first['directory']), original)
        self.assertEqual({r['id']: r['split'] for r in _records(product['directory'])}, before)
        settings['records'] = sorted(key for key, split in before.items() if split == 'train')
        path.write_text(json.dumps(definition))
        self.commit('Keep only the training partition.')
        self.assertEqual([s['reference'] for s in self.build(target)['steps']], [target])
        self.assertEqual(sorted(r['id'] for r in _records(self.product(target)['directory'])), settings['records'])
        self.assertEqual(self.product('datasets/frozen')['run_id'], first['run_id'])
        self.assertEqual(self.build(target)['steps'], [])

    def test_legacy_record_placement_requires_review_for_select_and_single_split(self):
        definition = _freeze_definition(['annotations/quality'])
        definition['run']['settings']['shares'] = {'all': 1}
        picked = dict(format='tuldok_definition_v1', kind='dataset', title='Picked',
                      run=dict(step='select', inputs=dict(records='datasets/raw'), settings={'records': ['item-0.txt']}))
        for name, document in [('frozen', definition), ('picked', picked)]:
            (self.folder / f'datasets/{name}.json').write_text(json.dumps(document))
        self.write_lines('quality', [_row('item-0.txt', 'accepted', 'good')])
        self.commit('Use both record writers.')
        targets = ['datasets/frozen', 'datasets/picked']
        self.build(*targets)
        self.assertEqual(self.build(*targets)['steps'], [])
        with self.opened() as project:
            project._execute("UPDATE {schema}.runs SET dependencies = dependencies - 'split_policy' "
                             "WHERE reference = ANY(%s)", (targets,))
        state = self.status()
        for target in targets:
            self.assertEqual(state[target]['state'], 'out-of-date')
            self.assertIn('record placement', ' '.join(state[target]['causes']))
        self.assertEqual(state['datasets/raw']['state'], 'built')
        self.assertEqual({s['reference'] for s in self.build(*targets)['steps']}, set(targets))

    def test_grouped_imported_lines_keep_their_documents_and_policy(self):
        raw = _import_definition(dict(source='data', lines=True))
        (self.folder / 'datasets/raw.json').write_text(json.dumps(raw))
        for i in range(8):
            (self.root / f'code/data/item-{i}.txt').write_text(f'first {i}\nsecond {i}\n')
        self.commit('Read sentences from the eight documents.')
        self.build('datasets/raw')
        product = self.product('datasets/raw')
        records = _records(product['directory'])
        self.assertEqual(len(records), 16)
        self.write_lines('quality', [_row(r['id'], 'accepted', 'good') for r in records])
        self.commit('Review every sentence.')
        with self.opened() as project:
            original = plan.review(project, ['datasets/frozen'])
        self.assertTrue(any('unknown' in note and 'group_by' in note for note in original['notes']))
        self.build('datasets/frozen')
        previous = self.product('datasets/frozen')

        frozen = _freeze_definition(['annotations/quality', 'annotations/captions'])
        frozen['run']['settings']['group_by'] = ['origin.path']
        (self.folder / 'datasets/frozen.json').write_text(json.dumps(frozen))
        self.commit('Protect each document.')
        with self.opened() as project:
            grouped = plan.review(project, ['datasets/frozen'])
        self.assertTrue(any('origin.path' in note for note in grouped['notes']))
        self.assertNotEqual(grouped['review'], original['review'])
        done = self.build('datasets/frozen')
        self.assertEqual([s['reference'] for s in done['steps']], ['datasets/frozen'])
        current = self.product('datasets/frozen')
        self.assertFalse((Path(previous['directory']) / 'split-report.json').exists())
        self.assertEqual(self.product('datasets/raw')['run_id'], product['run_id'])
        report = json.loads((Path(current['directory']) / 'split-report.json').read_text())
        self.assertEqual(report['groups_by_split'], {'train': 6, 'test': 2})
        self.assertEqual(report['records_by_split'], {'train': 12, 'test': 4})
        inspected = inside.records(inside.Product(current['run_id'], current['directory']), limit=200)
        self.assertEqual(inspected['splits'], report['records_by_split'])
        self.assertEqual(len({(r['origin']['path'], r['split']) for r in inspected['records']}), 8)
        self.assertEqual(self.build('datasets/frozen')['steps'], [])
        with self.opened() as project:
            policy, = project._execute("SELECT dependencies->>'split_policy' FROM {schema}.runs WHERE id = %s",
                                       (current['run_id'],)).fetchone()
            self.assertEqual(policy, report['policy'] + '+oriented-rgb-v1')
            project._execute("UPDATE {schema}.runs SET dependencies = dependencies - 'split_policy' WHERE id = %s",
                             (current['run_id'],))
        self.assertIn('split policy', ' '.join(self.status()['datasets/frozen']['causes']))
        self.assertEqual(self.status()['datasets/raw']['state'], 'built')

    def test_temporal_boundaries_in_a_committed_build_and_selective_reuse(self):
        from tuldok_project import environments
        (self.folder / 'environments').mkdir()
        (self.folder / 'environments/local.json').write_text(json.dumps(dict(
            format='tuldok_definition_v1', kind='environment', title='CPU', device='cpu',
            python=f'{sys.version_info.major}.{sys.version_info.minor}', packages={})))
        (self.root / 'code/window.py').write_text("""import sys, json, pathlib
with (pathlib.Path(sys.argv[1]) / 'records.jsonl').open('w') as out:
    for start in range(20):
        print(json.dumps(dict(id=str(start), kind='text', text='clip ' + str(start),
                              meta=dict(source='run', start=start, end=start+3))), file=out)
""")
        raw = dict(format='tuldok_definition_v1', kind='dataset', title='Windows',
                   run=dict(command=['python', 'window.py', '{output}'], environment='environments/local',
                            outputs={'data': dict(path='records.jsonl', role='data')}, sources=['window.py']))
        (self.folder / 'datasets/raw.json').write_text(json.dumps(raw))
        self.write_lines('quality', [_row(str(i), 'accepted', 'good') for i in range(20)])
        frozen = _freeze_definition(['annotations/quality'])
        spec = dict(start='meta.start', end='meta.end', unit='frame', gap=1, test_from=14, validation_from=7)
        frozen['run']['settings'] = dict(seed=11, temporal=spec)
        target = self.folder / 'datasets/frozen.json'
        target.write_text(json.dumps(frozen))
        self.commit('Hold out future windows.')
        with self.opened() as project:
            self.assertTrue(environments.connect(project, 'environments/local', sys.executable)['ok'])
            review = plan.review(project, ['datasets/frozen'])
            self.assertTrue(any('test from 14' in note for note in review['notes']))
        self.build('datasets/frozen')
        previous = self.product('datasets/frozen')
        raw_id = self.product('datasets/raw')['run_id']
        old = Path(previous['directory'])
        report = json.loads((old / 'split-report.json').read_text())
        self.assertEqual(report['records_by_split'], dict(train=4, validation=4, test=6))
        self.assertEqual(len((old / 'split-exclusions.jsonl').read_text().splitlines()), 6)
        self.assertEqual(self.build('datasets/frozen')['steps'], [])
        spec['gap'] = 2
        target.write_text(json.dumps(frozen))
        self.commit('Widen the gap.')
        done = self.build('datasets/frozen')
        self.assertEqual([row['reference'] for row in done['steps']], ['datasets/frozen'])
        self.assertEqual(self.product('datasets/raw')['run_id'], raw_id)
        current = self.product('datasets/frozen')
        self.assertEqual(len(_records(current['directory'])), 12)
        self.assertEqual(len(_records(old)), 14)
        with self.opened() as project:
            policy, = project._execute("SELECT dependencies->>'split_policy' FROM {schema}.runs WHERE id = %s",
                                       (current['run_id'],)).fetchone()
            self.assertEqual(policy, 'chronological-windows-v1+oriented-rgb-v1')
            project._execute("UPDATE {schema}.runs SET dependencies = dependencies - 'split_policy' WHERE id = %s",
                             (current['run_id'],))
        self.assertEqual(self.status()['datasets/frozen']['state'], 'out-of-date')

    def test_import_then_freeze_and_out_of_date_by_the_line_files(self):
        done = self.build('datasets/raw')
        run = done['steps'][0]
        with self.opened() as project:
            row = builds.run_details(project, run['run_id'])
        # Tuldok's interpreter and code; no environment; the snapshot's decoy never imported.
        self.assertEqual(row['argv'][:5], [sys.executable, '-m', 'tuldok_project.steps', 'import',
                                           os.path.join(row['directory'], 'settings.json')])
        self.assertIsNone(row['environment'])
        self.assertEqual((row['env']['PYTHONSAFEPATH'], row['env']['PYTHONPATH']), ('1', builds.TULDOK_ROOT))
        stderr = (Path(row['directory']) / 'stderr.log').read_text(encoding='utf-8')
        self.assertNotIn('snapshot', stderr)
        raw = self.product('datasets/raw')
        records = {record['id']: record for record in _records(raw['directory'])}
        self.assertEqual(sorted(records), [f'item-{number}.txt' for number in range(8)])
        event = (Path(row['directory']) / 'stdout.log').read_text(encoding='utf-8')
        self.assertIn('"stage":"import","completed":8,"total":8', event)

        ids = sorted(records)
        self.write_lines('quality', [_row(identifier, 'accepted', 'good', records[identifier]['sha256'])
                                     for identifier in ids[:6]] + [_row(ids[6], 'rejected', None)])
        self.write_lines('captions', [_row(ids[0], 'accepted', 'the first item', records[ids[0]]['sha256'])])
        self.write_lines('unrelated', [_row(ids[0], 'accepted', None)])
        self.commit('Annotations.')
        done = self.build('datasets/frozen')
        self.assertEqual([step['reference'] for step in done['steps']], ['datasets/frozen'])
        frozen_product = self.product('datasets/frozen')
        frozen = _records(frozen_product['directory'])
        self.assertEqual([record['split'] for record in frozen], ['test'] + ['train'] * 5)   # 6 cut 1:3
        self.assertEqual({record['id'] for record in frozen}, set(ids[:6]))
        first = next(record for record in frozen if record['id'] == ids[0])
        self.assertEqual(first['annotations'], {'quality': {'state': 'accepted', 'value': 'good'},
                                                'captions': {'state': 'accepted', 'value': 'the first item'}})
        with self.opened() as project:
            row = builds.run_details(project, frozen_product['run_id'])
            covered = build_requests.covers(project, plan.build_plan(project, ['datasets/frozen']),
                                            ['datasets/frozen'], every=False, scratch=False)
        quality = (self.folder / 'annotations' / 'quality.jsonl').read_bytes()
        self.assertEqual(row['annotations']['annotations/quality']['sha256'], _sha(quality))
        self.assertEqual(row['annotations']['annotations/quality']['file'], 'annotations/quality.jsonl')
        self.assertEqual(set(row['annotations']), {'annotations/quality', 'annotations/captions'})
        self.assertIn('annotations/quality', covered['definitions'])
        self.assertIn('annotations/captions', covered['definitions'])
        self.assertIsNone(row['environment'])
        self.assertEqual(self.status()['datasets/frozen']['state'], 'built')
        # The frozen product is read by spec-d1's readers, with its splits and annotations.
        listed = inside.records(inside.Product(frozen_product['run_id'], frozen_product['directory']), limit=200)
        self.assertEqual((listed['splits'], listed['problems']), ({'train': 5, 'test': 1}, []))
        self.assertEqual(next(record for record in listed['records'] if record['id'] == ids[0])['annotations'],
                         first['annotations'])

        # Another task's file changes: still built.
        self.write_lines('unrelated', [_row(ids[1], 'accepted', None)])
        self.commit('Another task.')
        self.assertEqual(self.status()['datasets/frozen']['state'], 'built')
        # One of its tasks' files changes but is not committed: the commit a build would use is unchanged.
        self.write_lines('quality', [_row(ids[0], 'rejected', None)])
        self.assertEqual(self.status()['datasets/frozen']['state'], 'built')
        self.commit('Fewer accepted.')
        entry = self.status()['datasets/frozen']
        self.assertEqual(entry['state'], 'out-of-date')
        self.assertEqual(entry['causes'], [f'the annotations of annotations/quality (annotations/quality.jsonl) changed '
                                           f'since run {frozen_product["run_id"][:12]}'])
        self.assertEqual(self.status()['datasets/raw']['state'], 'built')
        done = self.build('datasets/frozen')
        self.assertEqual(_records(self.product('datasets/frozen')['directory']), [])
        self.assertEqual(self.status()['datasets/frozen']['state'], 'built')
        # A file removed is a cause too.
        os.remove(self.folder / 'annotations' / 'captions.jsonl')
        self.commit('No captions.')
        self.assertIn('are gone since run', self.status()['datasets/frozen']['causes'][0])

    def test_lost_index_of_an_import_is_rebuilt_and_reused(self):
        self.build('datasets/raw')
        index = Path(self.product('datasets/raw')['directory']) / 'records.jsonl'
        index.rename(self.root.parent / 'held-index')
        self.assertEqual(self.status()['datasets/raw']['state'], 'out-of-date')
        self.assertEqual(len(self.build('datasets/raw')['steps']), 1)
        self.assertEqual(self.build('datasets/raw')['steps'], [])

    def test_external_line_import_tracks_only_selected_source_files(self):
        source = self.root.parent / 'external'
        source.mkdir()
        path = source / 'original.txt'
        path.write_text('before')
        settings = {'source': str(source), 'pattern': '**/*.txt', 'lines': True}
        (self.folder / 'datasets/raw.json').write_text(json.dumps(_import_definition(settings)))
        self.commit('Use external records.')
        self.build('datasets/raw')
        (source / 'ignored.csv').write_text('ignore')
        self.assertEqual(self.status()['datasets/raw']['state'], 'built')
        with self.opened() as project:
            made = plan.build_plan(project, ['datasets/frozen'])
        stamp = path.stat().st_mtime_ns
        path.write_text('AFTER!')
        os.utime(path, ns=(stamp, stamp))
        done = builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertFalse(done['ok'])
        self.assertIn('external source', done['steps'][0]['problem'])
        self.assertEqual(self.status()['datasets/raw']['state'], 'out-of-date')
        self.assertIn('external source', self.status()['datasets/raw']['causes'][0])
        self.assertEqual(len(self.build('datasets/raw')['steps']), 1)
        self.assertEqual(self.build('datasets/raw')['steps'], [])
        path.unlink()
        self.assertEqual(self.status()['datasets/raw']['state'], 'out-of-date')

    def start_selection(self, extra=None, *, compact=False):
        self.expected = {f'item-{i}.txt': f'item {i}\n'.encode() for i in range(8)}
        self.expected.update(extra or {})
        # Content-independent labels let the freeze include the new bytes on each rebuild.
        self.write_lines('quality', [_row(name, 'accepted', 'good') for name in self.expected])
        if compact:
            # This product also fits the narrow two-file selection.
            other = {'source': 'data', 'pattern': 'item-1.txt'}
        else:
            (self.root / 'code/other').mkdir()
            (self.root / 'code/other/only.txt').write_text('independent')
            other = {'source': 'other'}
        (self.folder / 'datasets/other.json').write_text(json.dumps(_import_definition(other)))
        self.commit('Initial inputs and independent dataset')
        self.build('datasets/frozen', 'datasets/other')
        self.unrelated = self.product('datasets/other')['run_id']
        self.check_contents()

    def contents(self, directory, expected):
        records = _records(directory)
        files = {r['id']: (Path(directory) / r['path']).read_bytes() for r in records}
        self.assertEqual(files, expected)
        self.assertEqual({r['id']: r['sha256'] for r in records},
                         {name: _sha(data) for name, data in expected.items()})
        self.assertEqual(sorted(str(p.relative_to(directory)) for p in (Path(directory) / 'files').rglob('*')
                                if p.is_file()), sorted(r['path'] for r in records))
        return records

    def check_contents(self):
        raw = self.contents(self.product('datasets/raw')['directory'], self.expected)
        frozen = self.contents(self.product('datasets/frozen')['directory'], self.expected)
        self.assertEqual({r['id']: r['annotations']['quality']['value'] for r in frozen},
                         dict.fromkeys(self.expected, 'good'))
        # Replay after the incremental sequence so the same project ID can start
        # from an empty schema for every revision without disturbing the next edit.
        self.addCleanup(self.check_clean_build, snapshot.head(self.root), self.expected.copy(), raw, frozen)

    def check_clean_build(self, revision, expected, raw, frozen):
        store.drop_project(self.project_id)
        with tempfile.TemporaryDirectory() as temp:
            clone = Path(temp) / 'clone'
            subprocess.run(['git', 'clone', '-q', '--no-local', self.root, clone], check=True, timeout=15)
            subprocess.run(['git', '-C', clone, 'checkout', '-q', revision], check=True, timeout=15)
            self.assertEqual(snapshot.head(clone), revision)
            folder = clone / 'project'
            self.assertTrue(check.check_folder(folder).ok)
            home = Path(temp) / 'home'
            with mock.patch.dict(os.environ, {local.HOME_VARIABLE: str(home)}):
                with store.open_project(folder) as project:
                    self.assertEqual(builds.runs(project), [])
                    made = plan.build_plan(project, ['datasets/frozen'])
                done = builds.execute(folder, made, confirm=lambda _: True)
                self.assertTrue(done['ok'], done)
                self.assertEqual([s['reference'] for s in done['steps']], ['datasets/raw', 'datasets/frozen'])
                with store.open_project(folder) as project:
                    for ref, records in [('datasets/raw', raw), ('datasets/frozen', frozen)]:
                        product, = builds.products(project, ref)
                        self.assertEqual(self.contents(product['directory'], expected), records)
                    self.assertEqual(plan.build_plan(project, ['datasets/frozen'])['counts']['build'], 0)
            _writable(home)

    def check_selection_change(self, message, *, rebuild=True, expanded=False):
        self.commit(message)
        if expanded:
            self.expected['item-0.txt'] = f'source {snapshot.head(self.root)}\n'.encode()
        targets = ['datasets/frozen', 'datasets/other']
        affected = ['datasets/raw', 'datasets/frozen'] if rebuild else []
        before = {ref: self.product(ref)['run_id'] for ref in ('datasets/raw', 'datasets/frozen')}
        states = self.status()
        for ref in [*before, 'datasets/other']:
            self.assertEqual(states[ref]['state'], 'out-of-date' if ref in affected else 'built', states)
        with self.opened() as project:
            made = plan.build_plan(project, targets)
        self.assertEqual([s['reference'] for s in made['steps'] if s['action'] == 'build'], affected)
        done = builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertTrue(done['ok'], done)
        self.assertEqual([s['reference'] for s in done['steps']], affected)
        self.assertEqual(self.product('datasets/other')['run_id'], self.unrelated)
        for ref in before:
            self.assertEqual(self.product(ref)['run_id'] != before[ref], rebuild)
        self.check_contents()
        with self.opened() as project:
            self.assertEqual(plan.build_plan(project, targets)['counts']['build'], 0)

    def test_rebuild_recovers_the_commit_after_a_shared_or_copied_product_edit(self):
        self.start_selection()
        for copied in (False, True):
            with self.subTest(copied=copied):
                file = Path(self.product('datasets/raw')['directory']) / 'files/item-0.txt'
                if copied:
                    file.unlink()
                    file.write_bytes(b'item 0\n')
                else:
                    self.assertGreaterEqual(file.stat().st_nlink, 3)
                file.chmod(0o644)
                file.write_bytes(b'EDIT 0\n')
                self.assertEqual(self.status()['datasets/raw']['state'], 'out-of-date')
                done = self.build('datasets/frozen')
                self.assertEqual([s['reference'] for s in done['steps']], ['datasets/raw', 'datasets/frozen'])
                self.check_contents()
                self.assertEqual(self.build('datasets/frozen')['steps'], [])

    def test_import_follows_a_redirected_code_root(self):
        code = self.root / 'code'
        code.rename(self.root / 'first')
        shutil.copytree(self.root / 'first', self.root / 'second')
        (self.root / 'second/data/item-0.txt').write_bytes(b'EDIT 0\n')
        code.symlink_to('first')
        self.start_selection(compact=True)
        code.unlink()
        code.symlink_to('second')
        self.expected['item-0.txt'] = b'EDIT 0\n'
        self.check_selection_change('Redirect only the code root')

    def test_narrow_and_widen_import_paths(self):
        self.start_selection(compact=True)
        original = self.expected
        manifest = self.folder / 'tuldok.json'
        doc = json.loads(manifest.read_text())
        paths = ['data/item-0.txt', 'data/item-1.txt']
        manifest.write_text(json.dumps(dict(doc, code_paths=paths)))
        self.expected = {name: original[name] for name in ('item-0.txt', 'item-1.txt')}
        self.check_selection_change('Narrow the build to two selected files')
        manifest.write_text(json.dumps(doc))
        self.expected = original
        self.check_selection_change('Restore the entire code root')

    def test_directory_archive_rule_removes_and_restores_records(self):
        part = self.root / 'code/data/part'
        part.mkdir()
        (part / 'b.txt').write_bytes(b'subtree\n')
        self.start_selection({'part__b.txt': b'subtree\n'})
        rules = self.root / '.gitattributes'
        rules.write_text('code/data/part/ export-ignore\n')
        del self.expected['part__b.txt']
        self.check_selection_change('Exclude the directory with a trailing slash')
        rules.unlink()
        self.expected['part__b.txt'] = b'subtree\n'
        self.check_selection_change('Include the directory again')

    def test_substitution_tracks_the_delivered_revision(self):
        template = b'source $Format:%H$\n'
        (self.root / 'code/data/item-0.txt').write_bytes(template)
        self.start_selection({'item-0.txt': template})
        (self.root / '.gitattributes').write_text('code/data/item-0.txt export-subst\n')
        self.check_selection_change('Expand the commit in the source', expanded=True)
        (self.root / 'README').write_text('New revision, same input blob.')
        self.check_selection_change('Advance the revision', expanded=True)

    def test_equivalent_selections_and_display_edits_keep_both_products(self):
        self.start_selection(compact=True)
        manifest = self.folder / 'tuldok.json'
        doc = json.loads(manifest.read_text())
        manifest.write_text(json.dumps(dict(doc, code_paths=['data'])))
        self.check_selection_change('Select only the same data directory', rebuild=False)
        dataset = self.folder / 'datasets/raw.json'
        dataset.write_text(json.dumps(dict(json.loads(dataset.read_text()), title='New title')))
        self.check_selection_change('Change the display title', rebuild=False)
        (self.root / 'code/data/extra.bin').write_bytes(b'not selected')
        self.check_selection_change('Add an excluded binary', rebuild=False)
        (self.root / 'code/data/item-0.txt').write_bytes(b'EDIT 0\n')
        self.expected['item-0.txt'] = b'EDIT 0\n'
        self.check_selection_change('Edit a selected file')

    def test_unverified_import_requires_approved_rebuild(self):
        self.start_selection()
        old = self.product('datasets/raw')
        with self.opened() as project:
            # Simulate a product written before relative import evidence was recorded.
            project._execute('UPDATE {schema}.products SET source_sha256 = NULL WHERE run_id = %s', (old['run_id'],))
            states = builds.status(project)
            self.assertEqual(states['datasets/raw']['state'], 'out-of-date')
            self.assertIn('unknown', states['datasets/raw']['causes'][0])
            self.assertIn('rebuild', states['datasets/raw']['causes'][0])
            made = plan.build_plan(project, ['datasets/frozen'])
        self.assertEqual(made['counts']['build'], 2)
        declined = builds.execute(self.folder, made, confirm=lambda _: False)
        self.assertFalse(declined['confirmed'])
        self.assertEqual(self.product('datasets/raw')['run_id'], old['run_id'])
        self.assertEqual([s['reference'] for s in self.build('datasets/frozen')['steps']],
                         ['datasets/raw', 'datasets/frozen'])
        self.assertNotEqual(self.product('datasets/raw')['run_id'], old['run_id'])
        self.assertEqual(self.product('datasets/other')['run_id'], self.unrelated)
        self.contents(old['directory'], self.expected)
        self.check_contents()
        self.assertEqual(self.build('datasets/frozen')['steps'], [])

    def test_freeze_rechecks_import_evidence_when_consuming_a_plan(self):
        self.build('datasets/raw')
        with self.opened() as project:
            made = plan.build_plan(project, ['datasets/frozen'])
            self.assertEqual(made['counts']['build'], 1)
            project._execute('UPDATE {schema}.products SET source_sha256 = NULL WHERE current')
        done = builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertFalse(done['ok'])
        self.assertIn('unknown', done['steps'][0]['problem'])
        self.assertIn('rebuild', done['steps'][0]['problem'])

    def test_source_directory_alias_tracks_same_length_edit(self):
        code = self.root / 'code'
        (code / 'data').rename(code / 'real')
        (code / 'data').symlink_to('real')
        self.start_selection()
        (code / 'real/item-0.txt').write_bytes(b'zzzz 0\n')
        self.expected['item-0.txt'] = b'zzzz 0\n'
        self.check_selection_change('Edit the selected file by its real name')

    def test_intermediate_link_removes_and_restores_selected_file(self):
        code = self.root / 'code'
        (code / 'outside.bin').write_bytes(b'outside the source\n')
        (code / 'data/in.bin').write_bytes(b'linked content\n')
        mid = code / 'data/mid.bin'
        mid.symlink_to('in.bin')
        (code / 'data/a.txt').symlink_to('mid.bin')
        self.start_selection({'a.txt': b'linked content\n'})
        mid.unlink()
        mid.symlink_to('../outside.bin')
        del self.expected['a.txt']
        self.check_selection_change('Redirect the intermediate link outside the source')
        mid.unlink()
        mid.symlink_to('in.bin')
        self.expected['a.txt'] = b'linked content\n'
        self.check_selection_change('Restore the intermediate link')

    def test_retargeting_an_excluded_link_preserves_both_products(self):
        skip = self.root / 'code/data/skip.bin'
        skip.symlink_to('item-0.txt')
        self.start_selection()
        skip.unlink()
        skip.symlink_to('item-1.txt')
        self.check_selection_change('Retarget only the excluded link', rebuild=False)
        (self.root / 'code/data/item-1.txt').write_bytes(b'edit 1\n')
        self.expected['item-1.txt'] = b'edit 1\n'
        self.check_selection_change('Edit the selected target')

    def test_archive_rules_above_the_code_root_change_the_selected_records(self):
        self.start_selection()
        rules = self.root / '.gitattributes'
        rules.write_text('code/data/item-2.txt export-ignore\n')
        del self.expected['item-2.txt']
        self.check_selection_change('Remove only item 2 from the build archive')
        rules.write_text('code/data/item-2.txt export-ignore\n*.bin export-ignore\n')
        self.check_selection_change('Exclude unrelated files too', rebuild=False)
        rules.unlink()
        self.expected['item-2.txt'] = b'item 2\n'
        self.check_selection_change('Restore item 2 to the archive')

    def test_tracked_edits_count_even_when_they_undo_a_commit_on_disk(self):
        path = self.root / 'code/data/item-0.txt'
        self.build('datasets/raw')
        path.write_text('edit 0\n')
        self.assertEqual(self.status()['datasets/raw']['state'], 'out-of-date')
        self.commit('Edit in the proposed snapshot')
        path.write_text('item 0\n')
        self.assertEqual(self.status()['datasets/raw']['state'], 'out-of-date')

    def test_unresolvable_import_chain_suspends_reuse(self):
        data = self.root / 'code/data'
        (data / 'a.txt').symlink_to('mid.bin')
        (data / 'mid.bin').symlink_to('item-0.txt')
        self.commit('Include a tracked chain')
        self.build('datasets/frozen')
        (data / 'mid.bin').unlink()
        (data / 'mid.bin').symlink_to('mid.bin')
        self.commit('Break the chain')
        state = self.status()
        self.assertEqual(state['datasets/raw']['state'], 'out-of-date')
        self.assertIn('freshness of source data is unknown', state['datasets/raw']['causes'][0])
        self.assertEqual(state['datasets/frozen']['state'], 'out-of-date')

    def test_git_changes_respect_patterns_and_selected_link_targets(self):
        data = self.root / 'code/data'
        nested = data / 'nested'
        nested.mkdir()
        target = nested / 'text.bin'
        target.write_text('selected through a link')
        (data / 'alias.txt').symlink_to('nested/text.bin')
        self.commit('Include a selected alias')
        self.build('datasets/frozen')
        (nested / 'excluded.bin').write_text('ignored')
        self.commit('Change only an excluded file')
        self.assertEqual(self.build('datasets/frozen')['steps'], [])
        target.write_text('changed through a link')
        self.commit('Change an imported target')
        self.assertEqual([s['reference'] for s in self.build('datasets/frozen')['steps']],
                         ['datasets/raw', 'datasets/frozen'])
        (data / 'item-0.txt').unlink()
        self.commit('Remove a selected file')
        self.assertEqual(self.status()['datasets/raw']['state'], 'out-of-date')

    def test_the_source_changing_puts_an_import_out_of_date(self):
        self.build('datasets/raw')
        (self.root / 'code' / 'data' / 'item-0.txt').write_text('changed\n', encoding='utf-8')
        self.commit('A source file changed.')
        causes = self.status()['datasets/raw']['causes']
        self.assertEqual(len(causes), 1)
        self.assertTrue(causes[0].startswith('its source data changed since commit '), causes)
        self.assertTrue(causes[0].endswith(': data/item-0.txt'), causes)

    def test_a_scratch_freeze_reads_the_working_tree(self):
        self.build('datasets/raw')
        records = {record['id']: record for record in _records(self.product('datasets/raw')['directory'])}
        self.write_lines('quality', [_row(identifier, 'accepted', 'good', record['sha256'])
                                     for identifier, record in records.items()])
        self.build('datasets/frozen', scratch=True)
        self.assertEqual(len(_records(self.product('datasets/frozen')['directory'])), 8)
        self.assertEqual(self.status()['datasets/frozen']['state'], 'built')
        self.write_lines('quality', [_row('item-0.txt', 'accepted', 'bad', records['item-0.txt']['sha256'])])
        self.assertIn('annotations/quality', self.status()['datasets/frozen']['causes'][0])

    def test_a_step_is_cancelled_like_any_run(self):
        # The cancel file is written before the custodian first looks, while the step is still starting.
        for number in range(200):
            (self.root / 'code' / 'data' / f'bulk-{number:05}.txt').write_text(str(number), encoding='utf-8')
        self.commit('Many files.')
        with self.opened() as project:
            made = plan.build_plan(project, ['datasets/raw'])

        def on_event(kind, item):
            if kind == 'start':
                Path(item['directory'], 'cancel').touch()

        done = builds.execute(self.folder, made, confirm=lambda given: True, on_event=on_event)
        self.assertFalse(done['ok'])
        self.assertEqual(done['steps'][0]['state'], 'cancelled')


if __name__ == '__main__':
    unittest.main()
