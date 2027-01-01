"""Rebuilding a file is distinct from finding identical bytes in an export."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_tuldok_project_cli import FIXTURE
from test_tuldok_refresh_map import commit
from tuldok_project import integrity, research_collection as maps, saved_products, v1


def transform(select, target):
    directory = select('fits', 'benchmarks/test', 'probe')
    assert directory == select('fits', 'benchmarks/test', 'probe')
    target.write_bytes((directory/'a').read_bytes().upper())


class Replay(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.library, self.repo, self.export = root/'map.json', root/'consumer', root/'export'
        self.project = self.repo/'project'
        self.inputs = self.repo/'code/inputs'
        self.inputs.mkdir(parents=True)
        shutil.copytree(FIXTURE/'project/steps', self.project/'steps')
        shutil.copyfile(FIXTURE/'project/tuldok.json', self.project/'tuldok.json')
        step = self.project/'steps/solver.json'
        data = json.loads(step.read_bytes())
        data['run']['sources'] = ['inputs']
        step.write_text(json.dumps(data))
        self.run_id = 'a'*32
        output = self.export/self.run_id
        output.mkdir(parents=True)
        (output/'a').write_bytes(b'ab')
        (output/'other').write_bytes(b'other')
        item = dict(reference='benchmarks/test', subject='probe', run_id=self.run_id, commit='b'*40,
                    scratch=False, adopted=False, content_sha256=integrity.tree_digest(output))
        raw = json.dumps(dict(format=saved_products.FORMAT, project_id='c'*32, products=[item])).encode()
        (self.export/'products.json').write_bytes(raw)
        (self.inputs/'fits-products.json').write_bytes(raw)
        self.products = {'fits': (self.export, hashlib.sha256(raw).hexdigest())}
        (self.inputs/'private').write_bytes(b'AB')
        (self.inputs/'second').write_bytes(b'BA')
        (self.inputs/'link').symlink_to('private')
        (self.repo/'code/unlisted').write_bytes(b'AB')
        commit(self.repo)
        self.revision = subprocess.check_output(['git','-C',self.repo,'rev-parse','HEAD'], text=True).strip()
        maps.refresh(self.library, [self.repo], branches=True)
        self.before = self.library.read_bytes()

    def replay(self, **changes):
        args = dict(collection=self.library, project=self.project, revision=self.revision, step='steps/solver',
                    products=self.products, outputs={'inputs/private': transform})
        return v1.replay_preparation(**dict(args, **changes))

    def test_record_only_verified_replay_and_preserve_on_refresh(self):
        (self.inputs/'private').write_bytes(b'changed')
        result = self.replay(check=True)
        self.assertEqual(self.library.read_bytes(), self.before)
        self.assertTrue(result['updated'])
        self.assertTrue(v1.capabilities()['replay_preparation']['trusted_python'])
        self.assertEqual(self.replay(), dict(result, check=False))
        raw = self.library.read_bytes()
        self.assertNotIn(b'private', raw)
        self.assertNotIn(bytes(self.repo), raw)
        study, = json.loads(raw)['studies']
        self.assertEqual(study['preparations'], result['preparations'])
        receipt, = study['preparations']
        self.assertEqual(receipt['sha256'], hashlib.sha256(b'AB').hexdigest())
        self.assertEqual(receipt['scriptSha256'], hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        run, = receipt['runs']
        self.assertEqual((run['run'], run['subject'], run['inventory']), (self.run_id,'probe',self.products['fits'][1]))
        self.assertFalse(self.replay()['updated'])
        maps.refresh(self.library, [self.repo], branches=True)
        self.assertEqual(self.library.read_bytes(), raw)
        for bad in [dict(run, inventory='f'*64), dict(run, revision='d'*40), dict(run,path='private')]:
            receipt['runs'] = [bad]
            with self.assertRaises(ValueError):
                maps._load(json.dumps(dict(format=maps.FORMAT, studies=[study])).encode())

    def test_require_exact_commit_declared_sources_and_verified_exports(self):
        for change in [dict(revision='HEAD'), dict(step='steps/missing'), dict(products={}),
                       dict(products={'fits': (self.export, '0'*64)}), dict(outputs={}),
                       *(dict(outputs={name: transform}) for name in ('unlisted','inputs/link','inputs/../unlisted','inputs/gone'))]:
            with self.subTest(change=change), self.assertRaises(v1.Error):
                self.replay(**change)
        (self.export/self.run_id/'other').write_bytes(b'broken')
        with self.assertRaises(v1.Error):
            self.replay()
        self.assertEqual(self.library.read_bytes(), self.before)

    def test_no_publication_on_bad_output_or_changed_run(self):
        def wrong(select, target):
            transform(select,target)
            target.write_bytes(b'AC')

        def link(select, target):
            select('fits','benchmarks/test','probe')
            target.symlink_to(self.inputs/'private')

        def mutate(select, target):
            transform(select,target)
            (select('fits','benchmarks/test','probe')/'a').write_bytes(b'edit')

        def ignore(select, target):
            target.write_bytes(b'AB')

        for callback in (wrong,link,mutate,ignore):
            with self.subTest(callback=callback), self.assertRaises(v1.Error):
                self.replay(outputs={'inputs/private':callback})
            self.assertEqual(self.library.read_bytes(),self.before)
            self.assertEqual((self.export/self.run_id/'a').read_bytes(),b'ab')

    def test_all_files_or_none_and_preserve_prior_evidence(self):
        def reverse(select, target):
            transform(select,target)
            target.write_bytes(target.read_bytes()[::-1])
        with self.assertRaises(v1.Error):
            self.replay(outputs={'inputs/private':transform, 'inputs/second':transform})
        self.assertEqual(self.library.read_bytes(), self.before)
        first = self.replay()['preparations'][0]
        later = self.replay(outputs={'inputs/second':reverse})
        self.assertTrue(later['updated'])
        self.assertEqual(json.loads(self.library.read_bytes())['studies'][0]['preparations'],
                         [first, *later['preparations']])

    def test_stale_analysis_and_changed_original_export(self):
        stale = json.loads(self.before)
        stale['studies'][0]['analysisDigest'] = 'f'*64
        self.library.write_text(json.dumps(stale))
        with self.assertRaisesRegex(v1.Error,'Refresh'):
            self.replay()
        self.library.write_bytes(self.before)

        def change(select, target):
            transform(select,target)
            (self.export/self.run_id/'other').write_bytes(b'moved')

        with self.assertRaises(v1.Error):
            self.replay(outputs={'inputs/private':change})
        self.assertEqual(self.library.read_bytes(),self.before)

    def test_concurrent_edit_wins(self):
        def edit(select, target):
            transform(select,target)
            self.library.write_bytes(self.before+b' ')
        with self.assertRaisesRegex(v1.Error,'changed'):
            self.replay(outputs={'inputs/private':edit})
        self.assertEqual(self.library.read_bytes(),self.before+b' ')
