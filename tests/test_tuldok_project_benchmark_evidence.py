"""Retained and regenerated fields must never be mixed in a comparison."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import project_compare_browser_fixture as fixture
from tuldok_project import benchmark_evidence, check
from tuldok_project.store import ProjectError


class Evidence(unittest.TestCase):
    def setUp(self):
        project, product = tempfile.TemporaryDirectory(), tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.addCleanup(product.cleanup)
        self.root = Path(project.name)
        source = fixture.retained_evidence(self.root)
        self.subject = next(iter(fixture.RECIPES))
        self.definition = dict(evidence=source, subjects=[{'name': name} for name in fixture.RECIPES])
        self.path = Path(product.name) / 'result.json'
        result = json.loads((self.root / source['path']).read_bytes())
        result['subjects'] = [result['subjects'][0]]
        result['results'] = [row for row in result['results'] if row['subject'] == self.subject]
        result['results'][1]['values']['err'] = 0.5
        self.path.write_text(json.dumps(result))
        self.archive = self.path.parent / 'worst.npz'
        self.archive.write_bytes((self.root / source['path']).with_name('worst.npz').read_bytes())
        self.local = dict(directory=product.name, path='result.json', run_id='run', benchmark='cmp-bench',
                          subject=self.subject)

    def read(self, **kw):
        return benchmark_evidence.read(self.root, self.definition, result_sha256=self.definition['evidence']['sha256'],
                                       subject=self.subject, **kw)

    def test_local_subject_has_its_own_provenance_and_requires_unchanged_bytes_for_a_plane(self):
        published = self.read()
        live = self.read(product=self.local)
        self.assertEqual((published['cases'][0]['score'], live['cases'][0]['score']), (0.2, 0.5))
        self.assertEqual(live['run_id'], 'run')
        self.assertNotEqual(published['result_sha256'], live['result_sha256'])
        args = dict(product=self.local, component='u', case='scene-b', local_sha256=live['result_sha256'])
        self.assertEqual(self.read(**args)['slice']['shape'], [3, 4, 5])
        self.path.write_text(self.path.read_text().replace('0.5', '0.7'))
        with self.assertRaises(ProjectError):
            self.read(**args)
        self.assertEqual(self.read()['cases'][0]['score'], 0.2)

    def test_wrong_suite_missing_archive_and_substituted_archive(self):
        with self.assertRaises(ProjectError):
            self.read(product=dict(self.local, benchmark='other'))
        with self.assertRaises(ProjectError):
            self.read(product=dict(self.local, subject='other'))
        self.archive.unlink()
        self.assertIn('problem', self.read(product=self.local)['fields'])
        self.archive.write_bytes(b'not an archive')
        self.assertIn('SHA256', self.read(product=self.local)['fields']['problem'])
        self.assertTrue(self.read()['fields']['components'])

    def test_published_archive_can_move_to_the_project_home_without_losing_its_identity(self):
        relative = Path(self.definition['evidence']['path']).with_name('worst.npz')
        target = self.path.parent / 'retained'
        (target / relative).parent.mkdir(parents=True)
        (self.root / relative).rename(target / relative)
        self.assertIn('problem', self.read()['fields'])
        self.assertTrue(self.read(retained_root=target)['fields']['components'])
        (target / relative).write_bytes(b'changed')
        self.assertIn('SHA256', self.read(retained_root=target)['fields']['problem'])

    def test_local_evidence_uses_declared_inputs_and_outputs_only(self):
        for selector in ['input', 'output']:
            self.definition['evidence']['local'] = {selector: 'absent'}
            errors = []
            check._check_benchmark(self.definition, 'cmp-bench.json', lambda *p: errors.append(p[2]))
            self.assertIn('/evidence/local/' + selector, errors)
