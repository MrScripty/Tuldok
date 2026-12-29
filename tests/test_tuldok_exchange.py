"""Frozen components must reproduce their source forecasts before exchange."""
import hashlib
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class Exchange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest(str(exc)) from exc
        import torch
        cls.t = torch
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/p) for p in ('plume-jepa', 'plume-world/code')]
        with patch.object(sys, 'path', [*paths, *sys.path]), patch.dict(sys.modules):
            for name in ('simulate', 'jepa', 'exchange', 'offset_control'):
                sys.modules.pop(name, None)
            import offset_control
            import exchange
            cls.offset = offset_control
            cls.exchange = exchange

    def test_native_check_catches_wrong_readout(self):
        t = self.t
        x = t.arange(8).reshape(2, 1, 2, 2)
        models = dict.fromkeys(self.exchange.ARMS, lambda x, u, predict: x)
        heads = dict.fromkeys(models, (t.ones(1, dtype=t.double), 0.))
        expected = dict.fromkeys(models, {'sharp': hashlib.sha256(x.numpy().astype('<f8').tobytes()).hexdigest()})
        panel = {'sharp': (None, x, None, None)}
        self.exchange.check_native(models, heads, panel, expected)
        heads['paired'] = heads['paired'][0], 1.
        with self.assertRaisesRegex(ValueError, 'paired sharp'):
            self.exchange.check_native(models, heads, panel, expected)

    def test_offset_uses_only_calibration_and_cannot_change_command_difference(self):
        t = self.t
        x = t.arange(8, dtype=t.double).reshape(2, 2, 2)
        calibration = [None, x, None, x+3]
        test = [('sharp', [1], x, None, (2*x+7).reshape(1, 2, 2, 2))]

        class Model:
            def __call__(self, x, u, predict):
                return self.context(x)
            def context(self, x):
                return x[:, None]

        with patch.object(self.offset, 'load', side_effect=lambda _: (Model(), (t.ones(1).double(), 0.))):
            rows = {r['arm']: r for r in self.offset.control(Path(), 1, calibration, test)}
        before, after = rows['original'], rows['intercept']
        self.assertEqual(after['adjustment'], 3.)
        self.assertLess(after['shared'], before['shared'])
        for key in ('response', 'centered'):
            self.assertGreater(before[key], 0)
            self.assertAlmostEqual(before[key], after[key])
