"""Exercise the restart clock and order checks without training."""
import unittest
from pathlib import Path

from scripts import benchmark_decoder_restore as benchmark


class RestoreTimings(unittest.TestCase):
    def setUp(self):
        # The deliberately slow warmup must be excluded from both endpoints.
        self.rows = []
        for block, order in enumerate(benchmark.ORDERS):
            for mode in order:
                seconds = 1000 if not block else {'direct': 7, 'sequential': 4, 'overlap': block}[mode]
                self.rows.append(dict(block=block, mode=mode, restored=seconds, first=seconds+1, past=seconds+3))

    def test_compares_the_two_clocks_against_their_declared_controls(self):
        result = benchmark.summarize(self.rows)
        self.assertEqual(result['seconds']['overlap'], dict(restored=3.5, first=4.5, past=6.5))
        self.assertEqual(result['restore_ratio'], 3.5/4)
        self.assertEqual(result['progress_ratio'], 6.5/10)

    def test_missing_or_misordered_launch_prevents_summary(self):
        for rows in (self.rows[1:], self.rows[:-1], self.rows[::-1], self.rows+self.rows[-1:]):
            with self.assertRaisesRegex(ValueError, 'Missing or reordered'):
                benchmark.summarize(rows)


    def test_retained_comparison_and_managed_recovery_match_the_same_fit(self):
        load = benchmark.base.read
        root = Path(__file__).resolve().parents[1]/'docs/plans/single-computer-ai-research'
        data = load(root/'b48-starts.json')
        resumed = load(root/'b48-continuation.json')
        self.assertEqual(data['summary'], benchmark.summarize(data['trials']))
        self.assertEqual(resumed['sources'], data['sources'])
        self.assertEqual(resumed['edits']['before'], resumed['edits']['after'])
        self.assertEqual(resumed['edits']['ordinary_state'], 'out-of-date')
        self.assertEqual(resumed['updates']['combined'], data['control']['trace'])
        for key, value in data['control'].items():
            self.assertEqual(resumed['observed'][key], value)
        self.assertEqual(resumed['final_plan']['build'], 0)
        report = resumed['report']
        self.assertEqual(report['status'], 'confirmed')
        self.assertEqual(report['logged_step_gap'], resumed['updates']['repeated'])
        self.assertEqual(report['first_after_parent']['step'], 27)
        for field in ('restore_seconds', 'construction_seconds'):
            self.assertGreater(report[field], 0)
        for row in data['trials']:
            self.assertLessEqual(row['peak_kib'], 3*1024**2)
            self.assertTrue(0 < row['startup'] < row['restored'] < row['first'] < row['past'])

    def test_interrupted_write_with_overlapped_setup_keeps_only_verified_state(self):
        root = Path(__file__).resolve().parents[1]/'docs/plans/single-computer-ai-research'
        data = benchmark.base.read(root/'b48-joint-recovery.json')
        prior = next(row for row in benchmark.base.read(root/'r28-results.json') if row['study'] == 'byte-decoder')
        audit, receipt = data['audit'], data['receipt']
        selected, = audit['checkpoints']
        self.assertEqual((audit['status'], audit['unpublished_writes'], data['partial_bytes']), ('verified', 1, 32768))
        self.assertEqual(data['selection'], dict(run=audit['run'], step=12, identity=selected['identity']))
        self.assertEqual(receipt['parent_run'], audit['run'])
        self.assertEqual(receipt['parent_checkpoint'], selected['identity'])
        self.assertEqual(receipt['restored_step'], 12)
        self.assertGreater(receipt['construction_seconds'], 0)
        self.assertEqual(data['updates']['repeated'], 12)
        self.assertEqual(data['restoration']['first_after_parent']['step'], 25)
        self.assertEqual(data['plan']['build'], 0)
        self.assertEqual(data['updates']['combined'], prior['trace'])
        for field in ('weights', 'validation'):
            self.assertEqual(data[field], prior[field])
        # The trainer source is part of the compatibility key.
        state = data['final_checkpoint']
        self.assertNotEqual(state['key'], prior['state_fields']['key'])
        self.assertEqual(state, dict(prior['state_fields'], key=state['key']))
