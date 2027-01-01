"""Wrong producer links must fail even with unchanged names and measurements."""
from pathlib import Path
import runpy
import unittest

CHECK = runpy.run_path(Path(__file__).resolve().parents[1]/'docs/plans/single-computer-ai-research/steering_lineage.py')


class SteeringLineage(unittest.TestCase):
    def setUp(self):
        self.fit = dict(reference='recipes/clock', subject='', commit='training', run_id='fit')
        self.score = dict(reference='benchmarks/margin', subject='clock', commit='validation',
                          run_id='score', content_sha256='same',
                          inputs={'{recipe}': dict(reference='recipes/clock', run_id='fit')})
        self.rows = {'score': self.score, 'fit': self.fit}

    def test_timing_binds_both_run_ids_and_export_direction(self):
        check = CHECK['check_measurements']
        report = dict(pin='first', reverse=False, records={'clock': dict(run='score', fit='fit')})
        check(report, self.rows, 'first', reverse=False)
        for change in (dict(pin='second'), dict(reverse=True), dict(records={}),
                       dict(records={'clock': dict(run='other', fit='fit')}),
                       dict(records={'clock': dict(run='score', fit='other')})):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                check({**report, **change}, self.rows, 'first', reverse=False)

    def test_new_evaluation_must_reuse_the_original_fit(self):
        check = CHECK['check_replay']
        second = dict(self.score, run_id='repeat')
        check(None, self.rows, {'repeat': second, 'fit': self.fit}, 1, reuse=True)
        moved = dict(second, inputs={'{recipe}': dict(reference='recipes/clock', run_id='new')})
        for copy in (self.rows, {'repeat': moved, 'new': dict(self.fit, run_id='new')},
                     {'repeat': dict(second, content_sha256='changed'), 'fit': self.fit}):
            with self.subTest(copy=copy), self.assertRaises(AssertionError):
                check(None, self.rows, copy, 1, reuse=True)
