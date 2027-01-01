"""Mechanism checks for fixed steering policies and the ordered testing rule."""
from importlib import metadata, util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]/'examples/model-families'


def load(name):
    spec = util.spec_from_file_location('coasting_'+name, ROOT/'coasting'/(name+'.py'))
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Coasting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use a CPU-only PyTorch interpreter.')
            metadata.version('numpy')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Use the model family CPU environment.') from exc
        cls.verify = load('verify')
        with patch.dict(sys.modules), patch.object(sys, 'path', [str(ROOT/'code'), str(ROOT/'timing'), *sys.path]):
            cls.policy = load('coasting_eval')

    def test_direction_can_come_from_the_policy_that_would_coast(self):
        import torch
        zero = torch.tensor([True, False, False]), torch.tensor([-1, 1, 1])
        late = torch.tensor([False, True, False]), torch.tensor([1, -1, -1])
        used = torch.zeros(3, dtype=torch.bool)
        expected = dict(zero=[0, 1, 1], late=[1, 0, -1], gate=[-1, 0, 1],
                        direction=[0, -1, -1], veto=[0, 0, 1], once=[0, 0, 1])
        for key in self.policy.RULES:
            action, state = self.policy.intervene(key, zero, late, used)
            self.assertEqual(action.tolist(), expected[key])
            self.assertEqual(state.tolist(), [False, key == 'once', False])
        with self.assertRaises(ValueError):
            self.policy.intervene('other', zero, late, used)

    def test_single_suppression_is_per_trajectory_and_only_for_actual_thrust(self):
        import torch
        call = self.policy.intervene
        used = torch.zeros(4, dtype=torch.bool)
        wait = torch.ones_like(used), torch.ones(4)
        initial = torch.tensor([False, False, True, False]), torch.tensor([1, -1, 1, 0])
        action, used = call('once', initial, wait, used)
        self.assertFalse(action.any())
        self.assertEqual(used.tolist(), [True, True, False, False])
        active = torch.zeros_like(used), torch.tensor([-1, 1, 1, -1])
        action, used = call('once', active, wait, used)
        self.assertEqual(action.tolist(), [-1, 1, 0, 0])
        self.assertTrue(used.all())
        self.assertFalse(call('veto', active, wait, used)[0].any())

    def test_reflected_ties_and_panels(self):
        import torch
        x = torch.tensor([1., -1., 0., 0., 0.])
        v = torch.tensor([0., 0., 1., -1., 0.])
        coast, direction = self.policy.decisions(lambda features: torch.zeros_like(features), x, v, 0.)
        self.assertTrue(coast.all())
        self.assertEqual(direction.tolist(), [-1, 1, -1, 1, 0])
        for seed in (717193, 717194):
            torch.testing.assert_close(self.policy.panel(seed), torch.from_numpy(self.verify.panel(seed)), rtol=0, atol=0)

    def test_ordered_tests_stop_on_unfavorable_mean_or_insufficient_signs(self):
        test = self.verify.sign_test
        self.assertIsNone(test([0]*32)['p'])
        self.assertEqual(test([-1]+[1]*7+[0]*24)['p'], 18/256)
        levels = {k: dict(clock=[5.]*32, constant=[2.]*32) for k in self.verify.RULES}
        levels['gate']['clock'] = [3.]*32
        levels['direction']['clock'] = [2.]*32
        levels['veto']['clock'] = [1.]*32
        first, second, third, fourth = self.verify.comparisons(levels)
        self.assertTrue(first['passed'])
        self.assertFalse(second['passed'])
        self.assertNotIn('test', third)
        self.assertNotIn('test', fourth)
        for values in ([4.]*31+[50.], [0.]*16+[6.]*16, [5.]*32):
            levels['gate']['clock'] = values
            first, second, *_ = self.verify.comparisons(levels)
            self.assertFalse(first['passed'])
            self.assertNotIn('test', second)
