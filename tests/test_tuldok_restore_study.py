"""An annotated bundle can contain the earlier measured recipe set as a parent."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_tuldok_project_cli import FIXTURE, run
from test_tuldok_refresh_map import commit
from tuldok_project import research_collection, v1


class Restore(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root/'source'
        shutil.copytree(FIXTURE, self.source/'nested')
        self.manifest = self.source/'nested/project/tuldok.json'
        self.library = self.root/'my map.json'
        self.bundle = self.root/'study.bundle'
        self.target = self.root/'restored'
        commit(self.source)
        research_collection.refresh(self.library, [self.source])
        self.entry = json.loads(self.library.read_bytes())['studies'][0]
        self.write_bundle()

    def write_bundle(self):
        self.bundle.unlink(missing_ok=True)
        subprocess.run(['git', '-C', self.source, 'bundle', 'create', self.bundle, 'HEAD'], check=True)

    def restore(self):
        return v1.restore_study(self.library, self.entry['id'], self.bundle, self.target)

    def update(self):
        self.library.write_text(json.dumps(dict(format=research_collection.FORMAT, studies=[self.entry])))

    def test_historical_source_in_later_bundle(self):
        old = self.manifest.read_bytes()
        self.manifest.write_bytes(old+b'\n')
        commit(self.source, 'later')
        self.write_bundle()
        answer = run('restore-study', self.library, self.entry['id'], self.bundle, self.target, '--json', database=False)
        self.assertEqual(answer.returncode, 0, answer.stderr)
        report = json.loads(answer.stdout)
        self.assertEqual(Path(report['manifest']), self.target/'nested/project/tuldok.json')
        self.assertEqual(Path(report['manifest']).read_bytes(), old)
        self.assertEqual(report['revision'], self.entry['revision'])
        self.assertEqual(report['project'], self.entry['project'])
        moved = self.target.rename(self.root/'moved')
        for args, expected in [(('status', '--porcelain'), ''), (('remote',), ''),
                               (('rev-parse', 'HEAD'), report['revision']), (('branch', '--show-current'), 'study')]:
            actual = subprocess.check_output(['git', '-C', moved, *args], text=True)
            self.assertEqual(actual.strip(), expected)
        self.assertEqual(self.restore(), report)

    def test_mismatched_or_unpinned_map_leaves_no_checkout(self):
        original = self.entry.copy()
        for field, value in [('revision', None), ('revision', 'HEAD'), ('revision', 'a'*40),
                             ('project', 'e'*32), ('models', original['models'][1:]),
                             ('models', [dict(m, sha256='b'*64) for m in original['models']])]:
            with self.subTest(field=field):
                self.entry = dict(original, **{field: value})
                self.update()
                with self.assertRaises(v1.Error):
                    self.restore()
                self.assertFalse(self.target.exists())

    def test_preserve_existing_destination_and_reject_bad_bundle(self):
        self.target.mkdir()
        with self.assertRaises(v1.Error):
            self.restore()
        self.assertEqual(list(self.target.iterdir()), [])
        self.target.rmdir()
        self.bundle.write_bytes(b'no bundle')
        with self.assertRaises(v1.Error):
            self.restore()
        self.assertFalse(self.target.exists())

    def test_ambiguous_project(self):
        shutil.copytree(self.source/'nested', self.source/'other')
        commit(self.source, 'two manifests')
        self.write_bundle()
        self.entry['revision'] = subprocess.check_output(
            ['git', '-C', self.source, 'rev-parse', 'HEAD'], text=True).strip()
        self.update()
        with self.assertRaisesRegex(v1.Error, 'exactly one'):
            self.restore()
        self.assertFalse(self.target.exists())

    def test_unsafe_source_or_link_is_not_followed(self):
        (self.source/'link').symlink_to(self.bundle)
        commit(self.source, 'link')
        self.write_bundle()
        self.entry['revision'] = subprocess.check_output(
            ['git', '-C', self.source, 'rev-parse', 'HEAD'], text=True).strip()
        self.update()
        with self.assertRaisesRegex(v1.Error, 'links'):
            self.restore()
        self.assertFalse(self.target.exists())

    def test_analysis_digest_cannot_be_swapped(self):
        root = self.source/'nested'
        shutil.rmtree(root/'project/recipes')
        for section in ['benchmarks', 'charts', 'results', 'annotations', 'models', 'notes']:
            shutil.rmtree(root/'project'/section, ignore_errors=True)
        manifest = json.loads(self.manifest.read_bytes())
        manifest.pop('groups', None)
        manifest.pop('map', None)
        self.manifest.write_text(json.dumps(manifest))
        commit(self.source, 'only steps')
        self.write_bundle()
        self.library.unlink()
        research_collection.refresh(self.library, [self.source])
        self.entry = json.loads(self.library.read_bytes())['studies'][0]
        self.assertTrue(self.entry['analysisDigest'])
        self.restore()
        self.target = self.root/'bad'
        self.entry['analysisDigest'] = 'a'*64
        self.update()
        with self.assertRaisesRegex(v1.Error, 'analysis'):
            self.restore()
        self.assertFalse(self.target.exists())
