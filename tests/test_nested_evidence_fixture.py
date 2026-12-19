"""Synthetic, Git-pinned reader fixture; no model, scientific run or database."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tuldok_project import case_context, results, saved_comparison, snapshot


FIXTURE = Path(__file__).resolve().parents[1] / 'docs/plans/case-context-trial/packet/project'


class NestedEvidenceFixtureTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = Path(scratch.name)
        self.project = self.repo / 'packet/project'
        shutil.copytree(FIXTURE, self.project)
        self.git('init', '-q')
        self.git('add', '.')
        self.git('commit', '-qm', 'Freeze synthetic packet')
        self.revision = self.git('rev-parse', 'HEAD')

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), '-c', 'user.name=Tuldok Tests',
                                        '-c', 'user.email=tests@example.invalid', *args], text=True).strip()

    def compare(self, benchmark='return-visit', metric='correct'):
        return saved_comparison.compare(self.project, revision=self.revision,
                                        baseline_benchmark=benchmark, baseline_subject='baseline',
                                        candidate_benchmark=benchmark, candidate_subject='candidate', metric=metric)

    def test_all_authored_definitions_validate_and_have_no_executable(self):
        for path in self.project.rglob('*.json'):
            raw = path.read_bytes()
            kind = 'project' if path.name == 'tuldok.json' else json.loads(raw)['kind']
            value = saved_comparison._document(raw, kind, path.name)
            self.assertNotIn('run', value)
        for path in self.project.glob('results/*.csv'):
            benchmark = json.loads((self.project / 'benchmarks' / (path.stem + '.json')).read_text())
            self.assertFalse([p for p in results.check_results(path.read_bytes(), benchmark) if p[0] == 'error'])

    def test_means_not_binary_medians_and_matching_counts_not_pairing(self):
        report = self.compare()
        self.assertEqual(report['baseline']['summary']['statistics']['mean'], .78)
        self.assertEqual(report['candidate']['summary']['statistics']['mean'], .82)
        self.assertEqual(report['baseline']['summary']['statistics']['median'], 1.)
        self.assertEqual(report['candidate']['summary']['statistics']['median'], 1.)
        self.assertEqual(report['baseline']['summary']['producer_binding'], 'unbound')
        self.assertEqual(report['pairing']['state'], 'unavailable')
        self.assertEqual(report['factors']['measured_case_count']['state'], 'same')
        self.assertEqual(self.compare(metric='inference_ms')['candidate']['summary']['statistics']['mean'], 3.)
        self.assertEqual(self.compare('development')['candidate']['summary']['statistics']['mean'], .84)

    def test_case_context_pins_shared_card_without_promoting_authored_sampling(self):
        ctx = case_context.inspect(self.project, revision=self.revision, benchmark='return-visit', subject='candidate')
        self.assertEqual(ctx['benchmark_context']['cases']['declaration'],
                         {'dataset': 'datasets/portraits', 'split': 'holdout', 'count': 600})
        card = ctx['benchmark_context']['card']
        self.assertEqual(card['source'], {'path': 'notes/methods.md', 'blob':
                          self.git('rev-parse', self.revision + ':packet/project/notes/methods.md')})
        self.assertEqual(card, ctx['recipe_context']['card'])
        self.assertFalse(card['content_returned'])
        self.assertEqual(set(ctx['sampling'].values()), {'unknown'})
        self.assertFalse(ctx['scientific_verification'])
        methods = (self.project / 'notes/methods.md').read_text()
        for term in ('100 people', '600 image cases', 'SAME 100 people', '40 DIFFERENT people', '240 image cases', 'NO score'):
            self.assertIn(term, methods)

    def test_unscored_reserved_cohort_is_missing_not_zero(self):
        self.assertEqual(results.read_results((self.project / 'results/new-people.csv').read_text()), [])
        with self.assertRaises(snapshot.SnapshotError) as caught:
            self.compare('new-people')
        self.assertEqual(caught.exception.code, 'not-found')
        ctx = case_context.inspect(self.project, revision=self.revision, benchmark='new-people', subject='candidate')
        self.assertEqual(ctx['benchmark_context']['cases']['declaration']['count'], 240)
        self.assertEqual(ctx['sampling']['holdout_status'], 'unknown')

    def test_actual_cli_and_dirty_working_files_preserve_committed_evidence(self):
        cmd = [sys.executable, '-m', 'tuldok_project', 'compare-saved-evidence', str(self.project),
               '--revision', self.revision, '--baseline-benchmark', 'return-visit', '--baseline-subject', 'baseline',
               '--candidate-benchmark', 'return-visit', '--candidate-subject', 'candidate', '--metric', 'correct', '--json']
        first = subprocess.run(cmd, capture_output=True, text=True, check=True)
        (self.project / 'results/return-visit.csv').write_text('not the pinned result')
        (self.project / 'notes/methods.md').write_text('Not the pinned authored card')
        second = subprocess.run(cmd, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(first.stdout), json.loads(second.stdout))
        ctx = subprocess.run([sys.executable, '-m', 'tuldok_project.case_context', str(self.project),
                              '--revision', self.revision, '--benchmark', 'return-visit', '--subject', 'candidate'],
                             capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(ctx.stdout)['revision'], self.revision)
        self.assertEqual(first.stderr + second.stderr + ctx.stderr, '')


if __name__ == '__main__':
    unittest.main()
