"""The decoder uses matched seeds and one fixed validation panel throughout."""
import importlib.util
import json
import math
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[1] / 'examples/byte-decoder/sensitivity.py'
SPEC = importlib.util.spec_from_file_location('decoder_sensitivity', PATH)
reader = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reader)


class Sensitivity(unittest.TestCase):
    def setUp(self):
        self.rows = {17: {'a': (8, 2), 'b': (1, 2)}, 29: {'a': (5, 1), 'b': (1, 4)}}

    def test_matched_case_reverses_the_sign(self):
        report = reader.summarize(self.rows, {'a', 'b'}, {5: {'a'}})
        self.assertEqual(report['primary']['difference'], -1.5)
        view, = report['sensitivity']
        self.assertEqual(view['matched']['difference'], -5)
        self.assertEqual(view['remaining']['difference'], 2)
        self.assertEqual(view['remaining']['by_seed'], [
            dict(seed=17, full=1, local=2, difference=1),
            dict(seed=29, full=1, local=4, difference=3)])
        self.assertTrue(view['reversal'])

    def test_absent_subset_is_not_a_zero_effect(self):
        report = reader.summarize(self.rows, {'a', 'b'}, {5: set(), 3: {'a', 'b'}})
        clean, covered = report['sensitivity']
        self.assertIsNone(clean['matched'])
        self.assertEqual(clean['remaining'], report['primary'])
        self.assertFalse(clean['reversal'])
        self.assertIsNone(covered['remaining'])
        self.assertIsNone(covered['reversal'])

    def test_reject_wrong_panel_empty_pairs_missing_or_nonfinite_measurements(self):
        for broken in ({}, {17: self.rows[17]}, {**self.rows, 29: {'a': (1, 4)}},
                       {**self.rows, 29: dict(self.rows[29], a=(1, None))},
                       {**self.rows, 29: dict(self.rows[29], a=(math.inf, 3))}):
            with self.assertRaises(ValueError):
                reader.summarize(broken, {'a', 'b'}, {5: set()})
        with self.assertRaises(ValueError):
            reader.summarize(self.rows, {'a', 'b'}, {5: {'c'}})

    def test_refuse_mixed_dataset_runs_and_wrong_fit(self):
        train = dict(run_id='d', reference='datasets/python', output='train')
        val = dict(train, output='validation')
        recipe = dict(run_id='f', reference='recipes/arm', output=None)
        audit = dict(train=train, validation=val)
        scored = {'data': val, '{recipe}': recipe}
        reader.check_inputs(audit, 'd', dict(data=train), scored, 'f')
        for audit_input, fit, result in [(dict(audit, validation=dict(val, run_id='other')), dict(data=train), scored),
                                         (audit, dict(data=val), scored),
                                         (audit, dict(data=train), dict(scored, data=dict(val, run_id='other'))),
                                         (audit, dict(data=train), dict(scored, **{'{recipe}': dict(recipe, run_id='g')}))]:
            with self.assertRaises(ValueError):
                reader.check_inputs(audit_input, 'd', fit, result, 'f')

    def test_case_mapping_requires_the_original_identity_and_split(self):
        rows = [dict(id=f'pkg.x{i}.py.9', split='validation',
                     meta=dict(case=f'pkg/x{i}.py@9', source=f'pkg/x{i}.py')) for i in range(32)]

        def parse(records):
            return reader.audit_cases(b'\n'.join(json.dumps(item).encode() for item in records))

        self.assertEqual(parse(rows)['pkg.x7.py.9'], 'pkg/x7.py@9')
        for invalid in [rows[:-1], rows + rows[:1], [dict(rows[0], split='test'), *rows[1:]],
                        [dict(rows[0], meta=rows[1]['meta']), *rows[1:]]]:
            with self.assertRaises(ValueError):
                parse(invalid)
