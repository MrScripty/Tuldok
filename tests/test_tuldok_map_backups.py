"""Backup records in the Map describe project revisions, never individual models."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from tuldok_project import integrity, project_backup, research_collection as maps


class MapBackups(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / 'study.json'
        self.project = 'a' * 32
        self.revision = 'b' * 40
        self.study = dict(id='one', title='Grid', links={}, models=[], project=self.project,
                          revision=self.revision, report='private.html')
        self.data = dict(format=maps.FORMAT, studies=[
            self.study, dict(self.study, id='two', project='c' * 32),
            dict(self.study, id='three', revision='d' * 40, links={'one': ['Design']}),
            dict(self.study, id='four', models=[dict(id='recipe', title='Fit', links={})])])
        self.path.write_text(json.dumps(self.data))
        self.before = self.path.read_bytes()

    def archive(self, name, revision=None, checkpoints=0):
        path = self.root / name
        payload = path / 'payload'
        (payload / 'products' / self.project / 'runs' / 'first').mkdir(parents=True)
        (payload / 'history.dump').write_bytes(b'dump')
        (payload / 'project.bundle').write_bytes(b'bundle')
        receipt = project_backup._seal(dict(format=project_backup.FORMAT, project=self.project,
            revision=revision or self.revision, folder='folder', warnings=['private details'],
            runs=1, products=0, checkpoints=checkpoints, payload_sha256=integrity.tree_digest(payload)))
        (path / 'backup.json').write_text(json.dumps(receipt))
        return path, receipt['sha256']

    def invoke(self, *pairs, check=False, code=0, checkpoints=False):
        args = [item for pair in pairs for item in ('--backup', *pair)]
        if checkpoints:
            args.append('--checkpoints')
        result = run('map-backups', self.path, *args, '--json', *(['--check'] if check else []), database=False)
        self.assertEqual(result.returncode, code, result.stderr)
        if code == 1:
            self.assertFalse(result.stdout)
            return result.stderr
        return json.loads(result.stdout)

    def test_exact_identity_multiple_entries_aliases_and_repeat(self):
        a = self.archive('private-name')
        b = self.archive('interrupted', checkpoints=2)
        other = self.archive('other', revision='e' * 40)
        preview = self.invoke(b, a, other, a, check=True, code=3)
        self.assertEqual(self.path.read_bytes(), self.before)
        self.assertEqual(preview['matched'], 2)
        self.assertEqual(preview['unmatched'], [other[1]])
        self.assertEqual(preview['updated'], ['one', 'four'])
        self.invoke(a)
        self.invoke(b, a, other, a)
        saved = self.path.read_bytes()
        self.assertNotIn(b'private-name', saved)
        self.assertNotIn(b'private details', saved)
        data = json.loads(saved)
        for i in [0, 3]:
            records = data['studies'][i].pop('projectBackups')
            self.assertEqual([r['sha256'] for r in records], sorted([a[1], b[1]]))
            self.assertEqual(sorted(r['checkpoints'] for r in records), [0, 2])
        self.assertEqual(data, self.data)
        self.assertFalse(self.invoke(b, a, check=True)['updated'])
        self.assertFalse(self.invoke(b)['updated'])
        self.assertEqual(self.path.read_bytes(), saved)
        plain = run('map-backups', self.path, '--backup', *a, database=False)
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertIn('Matched 1 distinct backup.', plain.stdout)

    def test_checkpoint_preview_repeat_and_conflicts(self):
        pair = self.archive('no-states')
        self.invoke(pair)
        before = self.path.read_bytes()
        preview = self.invoke(pair, checkpoints=True, check=True, code=3)
        self.assertEqual(preview['updated'], ['one', 'four'])
        self.assertEqual(self.path.read_bytes(), before)
        self.invoke(pair, pair, checkpoints=True)
        saved = self.path.read_bytes()
        data = json.loads(saved)
        for index in (0, 3):
            self.assertEqual(data['studies'][index].pop('publishedCheckpoints'), {pair[1]: 0})
        self.assertEqual(data, json.loads(before))
        self.assertFalse(self.invoke(pair, checkpoints=True)['updated'])
        self.assertFalse(self.invoke(pair)['updated'])
        self.assertEqual(self.path.read_bytes(), saved)
        data['studies'][0]['publishedCheckpoints'] = {pair[1]: 3}
        self.path.write_text(json.dumps(data))
        edited = self.path.read_bytes()
        self.assertIn('conflict', self.invoke(pair, checkpoints=True, code=1))
        self.assertEqual(self.path.read_bytes(), edited)

    def test_totals_must_cover_interrupted_saves_and_match_receipts(self):
        pair = self.archive('two', checkpoints=2)
        self.invoke(pair)
        data = json.loads(self.path.read_bytes())
        for invalid in (False, None, [], {'x'*64: 4}, *({pair[1]: n} for n in (False, 1, '2', 2**53, 3.5))):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, 'checkpoint'):
                data['studies'][0]['publishedCheckpoints'] = invalid
                maps._load(json.dumps(data).encode())

    def test_every_copy_checked_even_when_duplicated_or_unmatched(self):
        first = self.archive('good')
        duplicate = self.archive('duplicate')
        other = self.archive('other', revision='e' * 40)
        self.assertIn('SHA-256', self.invoke(first, (other[0], first[1]), code=1))
        for pair in (duplicate, other):
            (pair[0] / 'payload/history.dump').write_bytes(b'changed')
            self.assertIn('payload', self.invoke(first, pair, code=1))
            self.assertEqual(self.path.read_bytes(), self.before)

    def test_bad_claims_and_moved_revision_are_refused(self):
        pair = self.archive('real')
        self.invoke(pair)
        data = json.loads(self.path.read_bytes())
        records = data['studies'][0]['projectBackups']
        for changes in [dict(revision='7'*40), dict(products=2), dict(runs=True), dict(sha256='bad'),
                        dict(path='leak'), dict(runs=1.5), dict(checkpoints=-1)]:
            with self.subTest(changes=changes):
                prior = records[0]
                records[0] = dict(prior, **changes)
                with self.assertRaisesRegex(ValueError, 'backup'):
                    maps._load(json.dumps(data).encode())
                records[0] = prior
        records[0]['checkpoints'] = 33
        self.path.write_text(json.dumps(data))
        edited = self.path.read_bytes()
        self.assertIn('conflict', self.invoke(pair, code=1).lower())
        self.assertEqual(self.path.read_bytes(), edited)

    def test_changed_map_and_size_limit_preserve_external_edit(self):
        pair = self.archive('private')
        with patch.object(maps, 'MAP_LIMIT', len(self.before) + 1):
            with self.assertRaisesRegex(ValueError, '8 MiB'):
                maps.map_backups(self.path, [pair])
        original = maps._publish
        with patch.object(maps, "_publish") as publish:
            def before_publish(*args):
                self.path.write_bytes(self.before + b' ')
                return original(*args)
            publish.side_effect = before_publish
            with self.assertRaisesRegex(ValueError, 'changed'):
                maps.map_backups(self.path, [pair])
        self.assertEqual(self.path.read_bytes(), self.before + b' ')
