"""A committed inventory alone cannot establish which saved files are present."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_tuldok_project_cli import FIXTURE, run
from test_tuldok_refresh_map import commit
from tuldok_project import integrity, research_collection as maps, saved_products, v1


class MapInputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.repo, self.path = root/'repo', root/'library.json'
        self.project = self.repo/'project'
        self.files = self.repo/'code/inputs'
        self.files.mkdir(parents=True)
        shutil.copytree(FIXTURE/'project/steps', self.project/'steps')
        shutil.copyfile(FIXTURE/'project/tuldok.json', self.project/'tuldok.json')
        step = self.project/'steps/solver.json'
        body = json.loads(step.read_bytes())
        body['run']['sources'] = ['inputs']
        step.write_text(json.dumps(body))
        self.copies = []
        for i in (1, 2):
            source = root/str(i)
            output = source/(str(i)*32)
            output.mkdir(parents=True)
            (output/'fit').write_bytes(bytes([i]))
            (output/'other').write_bytes(b'shared')
            (output/'also').write_bytes(b'shared')
            row = dict(reference=f'recipes/model-{i}', subject='', run_id=output.name,
                       content_sha256=integrity.tree_digest(output), commit='c'*40, scratch=False, adopted=False)
            raw = json.dumps(dict(format=saved_products.FORMAT, project_id=str(i)*32, products=[row])).encode()
            (source/'products.json').write_bytes(raw)
            (self.files/f'{i}-products.json').write_bytes(raw)
            self.copies.append((source, hashlib.sha256(raw).hexdigest()))
        (self.files/'private-name').write_bytes(b'\1')
        (self.files/'duplicate').write_bytes(b'\1')
        (self.files/'common').write_bytes(b'shared')
        (self.files/'unrelated').write_bytes(b'local')
        (self.repo/'code/undeclared').write_bytes(b'\2')
        self.save()

    def save(self):
        commit(self.repo)
        self.revision = subprocess.check_output(['git', '-C', self.repo, 'rev-parse', 'HEAD'], text=True).strip()
        maps.refresh(self.path, [self.repo], branches=True)

    def match(self, **kwargs):
        return v1.map_results(self.path, self.copies, match_inputs=(self.project, self.revision), **kwargs)

    def test_named_runs_and_shared_bytes_without_private_paths(self):
        before = self.path.read_bytes()
        (self.files/'private-name').write_bytes(b'\2')
        preview = self.match(check=True)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertTrue(v1.capabilities()['map_results']['match_inputs'])
        args = ['map-results', self.path, '--match-inputs', self.project, self.revision, '--json']
        for pair in self.copies:
            args.extend(['--products', *pair])
        result = run(*args, database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), dict(preview, check=False))
        report = preview['input_matches']
        self.assertEqual((report['files'], report['matched'], report['ambiguous']), (4, 3, 1))
        matches = {r['sha256']: r for r in report['matches']}
        weights = matches[hashlib.sha256(b'\1').hexdigest()]
        self.assertEqual(weights['copies'], 2)
        self.assertEqual([r['run'] for r in weights['runs']], ['1'*32])
        common = matches[hashlib.sha256(b'shared').hexdigest()]
        self.assertEqual([r['run'] for r in common['runs']], ['1'*32, '2'*32])
        raw = self.path.read_bytes()
        self.assertNotIn(b'private-name', raw)
        self.assertNotIn(bytes(self.repo), raw)
        self.assertEqual(json.loads(raw)['studies'][0]['inputMatches'], report)
        self.copies.reverse()
        self.assertEqual(self.match()['updated'], [])
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertEqual(run(*args, '--check', database=False).returncode, 0)
        changed = json.loads(raw)
        changed['studies'][0]['inputMatches']['matched'] += 1
        with self.assertRaises(ValueError):
            maps._load(json.dumps(changed).encode())

    def test_same_inventory_new_bytes_and_relocation(self):
        self.match()
        (self.files/'private-name').write_bytes(b'\3')
        self.save()
        self.repo.rename(self.repo.with_name('moved'))
        self.project = self.repo.with_name('moved')/'project'
        self.assertEqual(self.match()['input_matches']['matched'], 2)
        studies = json.loads(self.path.read_bytes())['studies']
        self.assertEqual([s['inputMatches']['matched'] for s in studies], [3, 2])

    def test_also_match_benchmark_sources_in_a_project_with_steps(self):
        shutil.copytree(FIXTURE/'project/benchmarks', self.project/'benchmarks')
        bench = self.project/'benchmarks/rollout.json'
        body = json.loads(bench.read_bytes())
        body['run']['sources'] = ['undeclared', 'inputs/common']
        bench.write_text(json.dumps(body))
        self.save()
        data = json.loads(self.path.read_bytes())
        old, current = data['studies']
        key = current['id']
        current.update(analysisDigest=old['analysisDigest'], title='Keep this title')
        self.path.write_text(json.dumps(data))
        maps.refresh(self.path, [self.repo], branches=True)
        report = self.match()['input_matches']
        restored = json.loads(self.path.read_bytes())['studies'][1]
        self.assertEqual((restored['id'], restored['title']), (key, 'Keep this title'))
        self.assertEqual((report['files'], report['matched'], report['ambiguous']), (5, 4, 1))

    def test_no_partial_publication(self):
        before = self.path.read_bytes()
        good = self.project, self.revision
        for pair in ((), (self.project, 'HEAD'), (self.project, 'f'*40), (self.files, self.revision)):
            with self.subTest(pair=pair), self.assertRaises(v1.Error):
                v1.map_results(self.path, self.copies, match_inputs=pair)
        for copies in (self.copies[:1], [(self.copies[0][0], '0'*64), self.copies[1]]):
            with self.assertRaises(v1.Error):
                v1.map_results(self.path, copies, match_inputs=good)
        (self.copies[1][0]/('2'*32)/'fit').write_bytes(b'x')
        with self.assertRaises(v1.Error):
            self.match()
        self.assertEqual(self.path.read_bytes(), before)

    def test_symlink_is_not_a_regular_input(self):
        (self.files/'link').symlink_to('private-name')
        self.save()
        with self.assertRaises(v1.Error):
            self.match()
