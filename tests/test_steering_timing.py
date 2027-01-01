"""Check the ordered steering comparison, including exact sign counts and the shuffle stream."""
from importlib import metadata, util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]/'examples/model-families'


def load(name):
    spec = util.spec_from_file_location('study_'+name, ROOT/'timing'/(name+'.py'))
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SteeringTiming(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use the CPU build of PyTorch.')
            metadata.version('numpy')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Use the model family CPU environment.') from exc
        cls.verify = load('verify')

    def test_ties_do_not_supply_evidence(self):
        test = self.verify.sign_test
        self.assertEqual(test([0]*32), dict(wins=0, losses=0, ties=32, p=None))
        self.assertEqual(test([-1]*7+[1]+[0]*24), dict(wins=7, losses=1, ties=24, p=18/256))
        with self.assertRaises(ValueError):
            test([-1]*31)
        with self.assertRaises(ValueError):
            test([-1]*31+[float('nan')])

    def test_second_test_requires_both_favorable_mean_and_signs(self):
        for gaps in ([0]*32, [-1]*31+[50], [-20]+[1]*31, [-2]*16+[1]*16, [-1]*32):
            row = dict(by_seed=gaps, clock_minus_arm=sum(gaps)/32)
            second = dict(by_seed=[-1]*32, clock_minus_arm=-1.)
            self.verify.decide(dict(constant=row, shuffle=second))
            self.assertEqual(row['passed'], gaps == [-1]*32)
            self.assertEqual('passed' in second, row['passed'])

    def test_shuffle_preserves_ticks_without_advancing_torch_rng(self):
        import numpy as np
        import torch
        with patch.dict(sys.modules), patch.object(sys, 'path', [str(ROOT/'code'), *sys.path]):
            timing = load('timing')
        before = np.random.get_state()
        self.addCleanup(np.random.set_state, before)
        np.random.seed(201)
        state = torch.get_rng_state()
        values = timing.readings(64, 'shuffle')
        expected = timing.readings(64, 'clock')
        self.assertTrue(torch.equal(values.sort(descending=True).values, expected))
        self.assertFalse(torch.equal(values[0], values[1]))
        self.assertEqual(timing.readings(64, 'constant').count_nonzero().item(), 0)
        self.assertTrue(torch.equal(state, torch.get_rng_state()))

    def test_fixed_clock_equivalent_to_a_hidden_bias(self):
        import torch
        panels = load('panels')
        w = torch.tensor([[1., 2., 3.], [-1., 1., -2.]])
        b = torch.tensor([.125, -.5])
        reduced = panels.fold({'0.weight': w, '0.bias': b}, -.5)
        z = torch.tensor([.5, -.25, -.5])
        torch.testing.assert_close(w @ z + b, reduced['0.weight'] @ z[:2] + reduced['0.bias'])
        self.assertEqual(w.shape, (2, 3))
