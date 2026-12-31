"""Restore a complete input graph using only historical Git files and a trusted runs list."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from tuldok_project import integrity, saved_products, v1


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class LinkRuns(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.project, self.source, self.history, self.out = (base/key for key in ('project', 'saved', 'runs', 'new'))
        shutil.copytree(Path(__file__).parent/'fixtures/tuldok_project/buildable/project', self.project)
        self.git('init', '-q')
        self.git('add', '.')
        self.git('commit', '-qm', 'fit')
        fit_commit = self.git('rev-parse', 'HEAD')
        # Change the recipe after training. Only the fit's historical declaration applies.
        recipe = self.project/'recipes/fit-a.json'
        recipe.write_text(recipe.read_text().replace('"data": {', '"changed": {'))
        self.git('commit', '-qam', 'evaluation')
        score_commit = self.git('rev-parse', 'HEAD')
        (self.project/'benchmarks/score.json').unlink()
        self.source.mkdir()
        self.manifest = self.source/'products.json'
        self.data, self.fit, self.score = ('1'*32, '2'*32, '3'*32)
        data = dict(reference='datasets/numbers', run_id=self.data, output='data')
        fit = dict(reference='recipes/fit-a', run_id=self.fit, output=None)
        records = [(self.data, 'datasets/numbers', '', {}, fit_commit),
                   (self.fit, 'recipes/fit-a', '', {'data': data}, fit_commit),
                   (self.score, 'benchmarks/score', 'fit-a', {'data': data, '{recipe}': fit}, score_commit)]
        self.logs, self.rows = [], []
        for key, ref, subject, inputs, commit in records:
            root = self.source/key
            root.mkdir()
            (root/'payload').write_text(key)
            fields = dict(reference=ref, subject=subject, commit=commit, scratch=False)
            self.logs.append(dict(fields, id=key, inputs=inputs, state='succeeded', argv=['private-argument']))
            self.rows.append(dict(fields, run_id=key, adopted=False, content_sha256=integrity.tree_digest(root)))
        self.logs.append(dict(self.logs[1], id='4'*32, state='failed'))
        self.history.write_text(json.dumps(self.logs))
        project_id = json.loads((self.project/'tuldok.json').read_bytes())['id']
        self.manifest.write_text(json.dumps(dict(format=saved_products.FORMAT, project_id=project_id, products=self.rows)))

    def git(self, *args):
        return subprocess.check_output(['git', '-C', self.project, '-c', 'user.name=Example',
                                        '-c', 'user.email=test@example.invalid', *args], text=True).strip()

    def link(self):
        return v1.link_saved_runs(self.project, self.source, self.history, self.out)

    def cli(self, *options):
        return run('select-products', self.source, '--link-runs', self.project, self.history, '--save-to', self.out,
                   '--json', *options, database=False)

    def test_recovers_committed_graph_and_only_the_input_metadata(self):
        original = digest(self.manifest), digest(self.history)
        result = self.link()
        self.assertEqual(original, (digest(self.manifest), digest(self.history)))
        self.assertEqual(result['source_sha256'], original[0])
        self.assertEqual(result['history_sha256'], original[1])
        self.assertEqual(result['inventory_sha256'], digest(self.out/'products.json'))
        inventory = saved_products.verify(self.out)
        self.assertEqual(result['inventory'], inventory)
        self.assertEqual(inventory['products'], self.rows)
        self.assertEqual(inventory['inputs'], {row['id']: row['inputs'] for row in self.logs[:3]})
        self.assertNotIn('private-argument', json.dumps(result))
        audit = v1.verify_saved_benchmark_inputs(self.out, 'score', expect=result['inventory_sha256'])
        self.assertEqual([p['run_id'] for p in audit['products']], [self.score, self.data, self.fit])
        with self.assertRaises(v1.Error):
            self.link()
        self.assertEqual(saved_products.verify(self.out), inventory)
        self.out = self.out.with_name('cli')
        answer = self.cli()
        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual(json.loads(answer.stdout), result)
        with self.assertRaises(v1.Error):
            v1.link_saved_runs(self.project, self.out, self.history, self.out.with_name('again'))

    def test_refuses_missing_ambiguous_or_mismatched_history_before_writing(self):
        for change in (dict(id='5'*32), dict(commit='6'*40), dict(reference='recipes/other'), dict(subject='x'),
                       dict(scratch=True), dict(state='failed'), dict(inputs={}), dict(inputs=None),
                       dict(inputs={'data': dict(reference='datasets/numbers', run_id='a'*32, output='data')})):
            logs = [self.logs[0], dict(self.logs[1], **change), *self.logs[2:]]
            self.history.write_text(json.dumps(logs))
            with self.subTest(change=change), self.assertRaises(v1.Error):
                self.link()
            self.assertFalse(self.out.exists())
        for raw in (json.dumps(self.logs*2), '[{"id":1,"id":2}]', '{}', '[null]', '[],"x":[]', '[{"id":[]}]'):
            self.history.write_text(raw)
            with self.assertRaises(v1.Error):
                self.link()
        result = self.cli()
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertFalse(self.out.exists())

    def test_rejects_shortened_history_and_conflicting_cli_requests(self):
        for options in (('--with-inputs',), ('--link-runs', self.project, self.history)):
            result = self.cli(*options)
            self.assertEqual((result.returncode, result.stdout), (1, ''))
            self.assertFalse(self.out.exists())
        del self.logs[0]['inputs']
        self.history.write_text(json.dumps(self.logs))
        with self.assertRaisesRegex(v1.Error, 'full tu runs'):
            self.link()
        self.assertFalse(self.out.exists())

    def test_named_outputs_must_exist_at_the_source_revision(self):
        dataset = self.project/'datasets/numbers.json'
        dataset.write_text(dataset.read_text().replace('"data": {', '"new": {'))
        self.git('commit', '-qam', 'rename dataset output')
        self.rows[0]['commit'] = self.logs[0]['commit'] = self.git('rev-parse', 'HEAD')
        self.history.write_text(json.dumps(self.logs))
        doc = json.loads(self.manifest.read_bytes())
        self.manifest.write_text(json.dumps(dict(doc, products=self.rows)))
        with self.assertRaisesRegex(v1.Error, 'undeclared output'):
            self.link()
        self.assertFalse(self.out.exists())

    def test_rejects_missing_subject_edge_and_project_identity(self):
        del self.logs[2]['inputs']['{recipe}']
        original = self.history.read_bytes()
        self.history.write_text(json.dumps(self.logs))
        with self.assertRaisesRegex(v1.Error, self.score):
            self.link()
        self.history.write_bytes(original)
        doc = json.loads(self.manifest.read_bytes())
        doc['project_id'] = 'd'*32
        self.manifest.write_text(json.dumps(doc))
        with self.assertRaisesRegex(v1.Error, 'project'):
            self.link()
        self.assertFalse(self.out.exists())

    def test_rejects_symlink_oversize_and_unsafe_destinations(self):
        other = self.history.with_name('other')
        self.history.rename(other)
        self.history.symlink_to(other)
        with self.assertRaises(v1.Error):
            self.link()
        self.history.unlink()
        with self.history.open('wb') as stream:
            stream.truncate(saved_products.LIMIT+1)
        with self.assertRaises(v1.Error):
            self.link()
        other.replace(self.history)
        for self.out in (self.source/'child', self.project/'child'):
            with self.assertRaises(v1.Error):
                self.link()
            self.assertFalse(self.out.exists())

    def test_never_publishes_after_damage_or_metadata_replacement(self):
        verify = saved_products._verify_run
        for path in (self.history, self.manifest):
            self.out = self.out.with_name('copy-'+path.name)

            def change(*args, **kwargs):
                verify(*args, **kwargs)
                path.write_bytes(path.read_bytes()+b' ')

            with patch.object(saved_products, '_verify_run', side_effect=change), self.assertRaises(v1.Error):
                self.link()
            self.assertFalse((self.out/'products.json').exists())
        self.out = self.out.with_name('damage')
        (self.source/self.data/'payload').write_text('changed')
        with self.assertRaisesRegex(v1.Error, self.data):
            self.link()
        self.assertFalse((self.out/'products.json').exists())
