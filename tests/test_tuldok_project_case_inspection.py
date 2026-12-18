"""Ranked values, run lineage and optional prediction traces must refer to the same case."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_tuldok_project_builds as fixture
from tuldok_project import case_inspection as cases


class Trace(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.file = self.root / 'predictions.json'
        self.row = dict(case='a', step=2, target=1, prediction=4, error=3)

    def read(self, rows):
        self.file.write_text(json.dumps(rows))
        return cases._trace(self.root, 'a', 'error', 3)

    def test_out_of_order_and_different_cases(self):
        rows, problem = self.read([self.row, dict(self.row, case='b'), dict(self.row, step=1, error=1)])
        self.assertIsNone(problem)
        self.assertEqual([r['step'] for r in rows], [1, 2])
        self.assertIn('disagrees', self.read([dict(self.row, error=2)])[1])
        self.assertIn('no saved prediction', self.read([])[1])

    def test_trace_is_optional_bounded_and_never_follows_links(self):
        outside = self.root / 'different.json'
        outside.write_text(json.dumps([self.row]))
        self.file.symlink_to(outside)
        self.assertEqual(cases._trace(self.root, 'a', 'error', 3)[0], [])
        self.file.unlink()
        for extra in ({}, {'step': None}, {'step': 0, 'prediction': float('nan')},
                      {'step': False}, {'step': 1, 'target': 'x' * 513}):
            with self.assertRaises(ValueError):
                self.read([self.row, dict(self.row, **extra)])
        with self.assertRaises(ValueError):
            self.read([dict(self.row, step=i) for i in range(cases.MAX_STEPS + 1)])


class ProducingRuns(fixture.BuildCase):
    def inspect(self):
        with self.opened() as project:
            return cases.inspect(project, 'score', 'fit-a', 'error')

    def test_unassessed_scratch_runs_do_not_offer_committed_provenance(self):
        self.assertTrue(self.build('benchmarks/score', scratch=True)['ok'])
        self.assertFalse(self.inspect()['rows'])

    def test_trace_uses_linked_runs_and_rejects_stale_input(self):
        self.assertFalse(self.inspect()['rows'])
        self.build_all()
        report = self.inspect()
        self.assertTrue(report['rows'], report)
        values = [r['value'] for r in report['rows'] if r['value'] is not None]
        self.assertEqual(values, sorted(values, reverse=True))
        self.assertIn('predictions.json', report['reason'])
        self.assertIn('datasets/numbers', [r['reference'] for r in report['lineage']])
        self.assertEqual(report['lineage'][0]['reference'], 'benchmarks/score')
        weights = Path(self.products('recipes/fit-a')[0]['directory']) / 'weights.json'
        weights.write_bytes(b'?' + weights.read_bytes()[1:])
        self.assertEqual(self.inspect()['lineage'], [])
