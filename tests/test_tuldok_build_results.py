"""Exact local product selections from the same command that built them."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from test_tuldok_project_builds import BuildCase
from tuldok_project import builds, plan

PANEL = 'benchmarks/score'


class Results(BuildCase):
    def cli(self, *args, status=0):
        result = subprocess.run([sys.executable, '-m', 'tuldok_project', 'build', self.folder, *args, '--json'],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, status, result.stderr + result.stdout[:200])
        return result

    def report(self, *args):
        data = json.loads(self.cli(*args, '--yes').stdout)
        self.assertEqual(data['format'], 'tuldok_build_result_v1')
        self.assertTrue(data['ok'])
        self.assertEqual(data['project'], self.project_id)
        products = {p['run_id']: p for p in self.products() if p['reference'] in
                    ('datasets/numbers', 'recipes/fit-a', PANEL)}
        self.assertEqual(set(products), {row['run_id'] for row in data['products']})
        for row in data['products']:
            item = products[row['run_id']]
            for key in ('directory', 'outputs', 'subject', 'reference', 'commit', 'adopted', 'scratch'):
                self.assertEqual(row[key], item[key])
            self.assertTrue(Path(row['directory']).is_dir())
            self.assertEqual(len(row['content_sha256']), 64)
        return data

    def test_approval_does_not_change_in_json_mode(self):
        refusal = self.cli('datasets/numbers', status=2)
        self.assertIn('--yes', refusal.stderr)
        self.assertFalse(refusal.stdout)
        scoped = self.cli(PANEL, '--targets-only', '--yes', status=1)
        self.assertFalse(scoped.stdout)
        self.assertTrue(scoped.stderr)
        self.assertFalse(self.runs())

    def test_first_build_no_work_and_partial_subject(self):
        first = self.report(PANEL, '--evaluation-jobs', '2', '--connect', 'environments/test-python=' + sys.executable)
        self.assertFalse(first['exploratory'])
        self.assertEqual(len(first['steps']), 4)
        self.assertFalse(any(row['reused'] for row in first['products']))
        again = self.report(PANEL)
        self.assertEqual(again['steps'], [])
        self.assertEqual(again['products'], [dict(row, reused=True) for row in first['products']])
        self.edit(PANEL, lambda doc: doc['subjects'][1].update(argument='constant:1'))
        changed = self.report(PANEL, '--targets-only')
        self.assertEqual(len(changed['steps']), 1)
        fresh, = [row for row in changed['products'] if not row['reused']]
        self.assertEqual(fresh['subject'], 'zero')
        self.assertEqual(fresh['run_id'], changed['steps'][0]['run_id'])
        self.assertEqual(len(changed['products']), 4)

    def test_reused_scratch_work_is_visible_even_on_an_ordinary_request(self):
        self.cli('datasets/numbers', '--scratch', '--yes')
        result = self.report('datasets/numbers')
        self.assertFalse(result['scratch'])
        self.assertTrue(result['exploratory'])
        product, = result['products']
        self.assertTrue(product['scratch'] and product['reused'])

    def test_failure_has_run_id_without_environment_or_stale_paths(self):
        result = self.cli('datasets/numbers', '--yes', '--env', 'BUILDABLE_FAIL=make_data',
                          '--env', 'LOCAL_VALUE=private-example', status=1)
        self.assertNotIn('private-example', result.stdout)
        report = json.loads(result.stdout)
        self.assertFalse(report['ok'])
        self.assertEqual(report['products'], [])
        step, = report['steps']
        self.assertEqual(step['state'], 'failed')
        self.assertEqual(step['run_id'], self.runs()[0]['id'])

    def test_scratch_is_explicit_and_no_other_targets_leak(self):
        self.assertTrue(self.build('recipes/fit-a')['ok'])
        self.write_code('make_data.py', (self.code/'make_data.py').read_text() + '\n')
        report = json.loads(self.cli('datasets/numbers', '--yes', '--scratch').stdout)
        product, = report['products']
        self.assertEqual(product['reference'], 'datasets/numbers')
        self.assertTrue(product['scratch'])
        self.assertTrue(report['scratch'])
        self.assertTrue(report['exploratory'])

    def test_saved_review_still_selects_the_approved_target(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'approved.json'
            subprocess.run([sys.executable, '-m', 'tuldok_project', 'plan', self.folder, PANEL,
                            '--save-review', path], check=True, stdout=subprocess.PIPE, timeout=60)
            self.assertEqual(self.report('--review', path)['targets'], [PANEL])

    def test_next_publication_does_not_redirect_first_result(self):
        with self.opened() as project:
            reviewed = plan.review(project, ['datasets/numbers'])
        later = []

        def replace(kind, event):
            if kind == 'end':
                self.write_code('make_data.py', (self.code/'make_data.py').read_text() + '\n')
                self.commit('Change the producer.')
                later.append(self.build('datasets/numbers')['steps'][0]['run_id'])

        done = builds.execute(self.folder, reviewed, confirm=lambda _: True, on_event=replace, with_products=True)
        original, = done['products']
        self.assertEqual(original['run_id'], done['steps'][0]['run_id'])
        self.assertEqual(later, [self.products()[0]['run_id']])
        self.assertNotEqual(original['run_id'], later[0])
        self.assertEqual(Path(original['directory']).parent.name, original['run_id'])
