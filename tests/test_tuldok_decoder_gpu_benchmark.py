"""Negative controls for the full GPU comparison. No device access."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from scripts import benchmark_decoder_gpu as bench


def trial(engine, seconds=200.0):
    fit = dict(start_step=0, timed_tokens=4094 * 4096, parameters=50759680, seconds=seconds,
               window=None if engine == 'direct' else dict(steps=4094, timing='synchronized', units=4094 * 4096,
                                                          batch_size=8, context_length=512, precision='bf16'),
               snapshots=[dict(step=i * 512, seconds=0.5, size=100) for i in range(1, 8)])
    gpu = dict(samples=410, peak_compute_bytes=2500 << 20, min_free_bytes=20000 << 20,
               peak_background_bytes=55 << 20, stop=None, policy=bench.POLICY)
    identity = dict.fromkeys(('recipe', 'sources', 'data', 'trace', 'schedule', 'weights', 'checkpoint'), 'a' * 64)
    return dict(engine=engine, command_seconds=seconds + 5, fit=fit, gpu=gpu, identity=dict(identity, updates=4096))


class DecoderGPUComparison(unittest.TestCase):
    def setUp(self):
        self.rows = [trial('direct'), trial('tuldok', 210), trial('tuldok', 240), trial('direct')]

    def test_ratios_use_rates_and_flag_only_the_slower_pair(self):
        result = bench.compare(self.rows)
        self.assertAlmostEqual(result['median_ratio'], (200 / 210 + 200 / 240) / 2)
        self.assertEqual(result['below_target'], [2])
        self.assertFalse(result['median_pass'])

    def test_recompute_published_comparison_from_the_four_measurements(self):
        path = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research/b6-decoder.json'
        record = bench.b1.read(path)
        self.assertEqual(bench.compare(record['rows']), record['summary'])

    def test_missing_order_and_nonidentical_trials_are_rejected(self):
        a, b, c, d = self.rows
        changed = dict(d, identity=dict(d['identity'], weights='b' * 64))
        for bad in ([a, b, c], [a, b, d, c], [a, b, c, changed]):
            with self.assertRaises(ValueError):
                bench.compare(bad)

    def test_four_incomplete_identities_cannot_count_as_agreement(self):
        for row in self.rows:
            del row['identity']['checkpoint']
        with self.assertRaises(ValueError):
            bench.compare(self.rows)

    def test_wrong_precision_in_managed_work_never_matches(self):
        self.rows[1]['fit']['window']['precision'] = 'fp32'
        with self.assertRaises(ValueError):
            bench.compare(self.rows)

    def test_cannot_compare_incomplete_work_or_monitoring(self):
        for field, key, value in [('fit', 'timed_tokens', 1), ('fit', 'seconds', float('nan')),
                                  ('fit', 'snapshots', []), ('fit', 'window', None),
                                  ('gpu', 'samples', 0), ('gpu', 'stop', 'external'),
                                  ('gpu', 'peak_compute_bytes', None), ('gpu', 'min_free_bytes', 1),
                                  ('gpu', 'peak_background_bytes', 129 << 20)]:
            rows = [trial(e) for e in bench.ORDER]
            rows[1][field][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                bench.compare(rows)

    def test_wrong_device_or_unbounded_policy_never_reaches_setup(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(bench, 'prepare') as prepare:
            for device, limit in [('', '6144'), ('0', '6145')]:
                with mock.patch.dict(os.environ, CUDA_VISIBLE_DEVICES=device, TULDOK_GPU_LIMIT_MIB=limit,
                                     TULDOK_GPU_RESERVE_MIB='8192', TULDOK_GPU_BACKGROUND_MIB='128'):
                    with self.assertRaises(ValueError):
                        bench.run(Path(folder), Path('/missing'), 1)
            prepare.assert_not_called()
