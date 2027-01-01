"""Declared source histories stay separate from observed execution inputs."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_tuldok_project_cli import REPOSITORY, run
from test_tuldok_refresh_map import commit
from tuldok_project import integrity, research_collection as maps, saved_products, v1


class MapSources(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        repo = root/'repo'
        self.project = repo/'project'
        shutil.copytree(REPOSITORY/'examples/tiny-project/project', self.project)
        self.path = root/'map.json'
        self.file = root/'links.json'
        self.copies = []
        self.project_id = json.loads((self.project/'tuldok.json').read_text())['id']
        self.ids = ['1'*32, '2'*32, '3'*32]
        self.entries = []
        code = repo/'code'
        code.mkdir()
        benchmark = self.project/'benchmarks/held-out.json'
        spec = json.loads(benchmark.read_bytes())
        del spec['run']['inputs']
        spec['run']['command'] = ['python', 'bench.py', '{subject}', '{output}']
        spec['run']['sources'] = ['bench.py']
        benchmark.write_text(json.dumps(spec))
        (code/'elsewhere').write_text('2')
        for i, name in enumerate(self.ids):
            (code/'bench.py').write_text(str(i))
            commit(repo)
            revision = subprocess.check_output(['git', '-C', repo, 'rev-parse', 'HEAD'], text=True).strip()
            self.entries.append(dict(id=str(i), title='Panel '+str(i), project=self.project_id,
                                     revision=revision, models=[], links={}))
            folder = root/str(i)
            product = folder/name
            product.mkdir(parents=True)
            (product/'results.json').write_text('{}')
            row = dict(reference='benchmarks/held-out', subject='predict-zero', commit=revision, run_id=name,
                       content_sha256=integrity.tree_digest(product), scratch=False, adopted=False)
            raw = json.dumps(dict(format=saved_products.WITH_INPUTS, project_id=self.project_id,
                                  products=[row], inputs={name: {}})).encode()
            (folder/'products.json').write_bytes(raw)
            self.copies.append((folder, hashlib.sha256(raw).hexdigest()))
        self.before = json.dumps(dict(format=maps.FORMAT, studies=self.entries)).encode()
        self.path.write_bytes(self.before)
        self.doc = dict(format='tuldok_source_links_v1', project=self.project_id, file='bench.py',
                        sha256=hashlib.sha256(b'2').hexdigest(), runs={self.ids[2]: self.ids[:2]})
        self.file.write_text(json.dumps(self.doc))

    def record(self, **changes):
        self.file.write_text(json.dumps(dict(self.doc, **changes)))
        return v1.map_results(self.path, self.copies, include_runs=True, source_links=(self.project, self.file))

    def test_preview_and_two_sources_across_exports_at_exact_revision(self):
        (self.project.parent/'code/bench.py').write_bytes(b'edited')
        args = ['map-results', self.path, '--include-runs', '--source-links', self.project, self.file, '--json']
        for pair in self.copies:
            args.extend(['--products', *pair])
        preview = run(*args, '--check', database=False)
        self.assertEqual(preview.returncode, 3, preview.stderr)
        self.assertEqual(self.path.read_bytes(), self.before)
        result = self.record()
        self.assertEqual(result['source_links'], 2)
        self.assertEqual(json.loads(preview.stdout), dict(result, check=True))
        raw = self.path.read_bytes()
        self.assertNotIn(b'bench.py', raw)
        self.assertNotIn(str(self.project).encode(), raw)
        child = maps._load(raw)['studies'][2]
        self.assertEqual(child['sourceLinks'], [dict(run=self.ids[2], sha256=self.doc['sha256'], sources=self.ids[:2])])
        self.assertEqual(child['runGraphs'][self.copies[2][1]]['inputs'], {self.ids[2]: {}})
        self.assertEqual(self.record(runs={self.ids[2]: self.ids[1::-1]})['updated'], [])
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertTrue(v1.capabilities()['map_results']['source_links'])

    def test_refuse_bad_declarations_and_unverified_trees_without_publication(self):
        a, b, c = self.ids
        for change in (dict(project='d'*32), dict(sha256='f'*64), dict(file='../code/bench.py'),
                       dict(file='elsewhere'), dict(extra=1), dict(runs={}), dict(runs={c: [a, a]}),
                       dict(runs={c: [c]}), dict(runs={c: [b, '4'*32]}), dict(runs={c: [None]}),
                       dict(runs={c: [a], b: [a]})):
            with self.subTest(change=change), self.assertRaises(v1.Error):
                self.record(**change)
        with self.assertRaises(v1.Error):
            v1.map_results(self.path, self.copies, source_links=(self.project, self.file))
        (self.copies[0][0]/a/'results.json').write_bytes(b'changed')
        with self.assertRaisesRegex(v1.Error, 'verify products'):
            self.record()
        self.assertEqual(self.path.read_bytes(), self.before)

    def test_refuse_conflicts_cycles_missing_producers_and_forged_records(self):
        a, b, c = self.ids
        self.record()
        after = self.path.read_bytes()
        with self.assertRaisesRegex(v1.Error, 'conflict'):
            self.record(runs={c: [a]})
        with self.assertRaisesRegex(v1.Error, 'cycle'):
            self.record(sha256=hashlib.sha256(b'0').hexdigest(), runs={a: [c]})
        with self.assertRaises(v1.Error):
            v1.map_results(self.path, self.copies[1:], include_runs=True, source_links=(self.project, self.file))
        self.assertEqual(self.path.read_bytes(), after)
        for key, value in [('run', a), ('sources', []), ('sources', [b, b]), ('sources', ['d'*32]),
                           ('sha256', 'invalid'), ('path', '/private')]:
            data = json.loads(after)
            data['studies'][2]['sourceLinks'][0][key] = value
            with self.assertRaises(ValueError):
                maps._load(json.dumps(data).encode())
