"""Check the time intervention independently of the large paired study."""
from itertools import product
from pathlib import Path
import runpy
import unittest

from importlib import metadata
import sys
from unittest.mock import patch

TIME = Path(__file__).resolve().parents[1]/'examples/model-families/time'


class SteeringTime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Choose CPU-only torch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Install CPU torch and safetensors.') from exc

    def test_exact_signs_ignore_ties_and_reject_missing_pairs(self):
        test = runpy.run_path(str(TIME/'verify.py'))['sign_test']
        self.assertIsNone(test([0.]*16)['p'])
        for n in (1, 4, 7):
            for k in range(n+1):
                sample = [-1]*k + [1]*(n-k) + [0]*(16-n)
                tail = sum(abs(sum(bits)) >= abs(sum(sample)) for bits in product((-1, 1), repeat=n))
                self.assertEqual(test(sample), dict(wins=k, losses=n-k, ties=16-n, p=tail/2**n))
        for bad in ([1]*15, [1]*15+[float('nan')]):
            with self.assertRaises(ValueError):
                test(bad)

    def test_first_last_and_handover_signal_use_absolute_time(self):
        import torch
        with patch.dict(sys.modules), patch.object(sys, 'path', [str(TIME), str(TIME.parent/'code'), *sys.path]):
            policy = runpy.run_path(str(TIME/'clock_policy.py'))
            score = runpy.run_path(str(TIME/'clock_eval.py'))
            calls = []

            def record(x):
                calls.append(float(x[0, 2]))
                return x

            initial = torch.zeros(2, 8)
            for signal, start in [('clock', 0), ('clock', 10), ('constant', 0)]:
                calls.clear()
                score['rollout'](record, signal, initial, start)
                self.assertEqual(len(calls), 20-start)
                for t, value in enumerate(calls, start):
                    self.assertAlmostEqual(value, (19-2*t)/19 if signal == 'clock' else 0.)
            calls.clear()
            policy['loss'](record, dict(batch=8, signal='clock'), torch.Generator().manual_seed(6))
            self.assertEqual(len(calls), 20)
            for t, value in enumerate(calls):
                self.assertAlmostEqual(value, (19-2*t)/19)
