"""Check the steering intervention independently of the retained project."""
from importlib import metadata, util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]/'examples/model-families'


def load(name):
    spec = util.spec_from_file_location('reflection_'+name, ROOT/'reflection'/(name+'.py'))
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SteeringReflection(unittest.TestCase):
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
        with patch.dict(sys.modules), patch.object(sys, 'path', [str(ROOT/'code'), str(ROOT/'timing'), *sys.path]):
            cls.policy = load('reflection_eval')

    def test_sign_test_excludes_ties_and_requires_positive_mean(self):
        test = self.verify.summarize
        self.assertIsNone(test([0]*32)['p'])
        self.assertEqual(test([1]*7+[-1]+[0]*24)['p'], 18/256)
        self.assertTrue(test([1]*6+[0]*26)['passed'])
        self.assertFalse(test([1]*31+[-32])['passed'])
        self.assertFalse(test([-1]*31+[32])['passed'])
        for bad in ([1]*31, [1]*31+[float('nan')]):
            with self.assertRaises(ValueError):
                test(bad)

    def test_ties_respect_reflection(self):
        import torch
        x = torch.tensor([1., 0., 0., 1., 1.])
        v = torch.tensor([-1., -1., 0., 0., 0.])
        logits = torch.tensor([[2., 1., 2.]]*3+[[2., 2., 1.], [1., 3., 4.]])
        choose = self.policy.reflected_choice
        action = choose(logits, x, v)
        self.assertEqual(action.tolist(), [-1, 1, 0, 0, 1])
        self.assertTrue(torch.equal(-action, choose(logits.flip(1), -x, -v)))

    def test_constant_bias_is_removed_by_both_rules(self):
        import torch
        states = torch.tensor([[.5, 0.], [-.5, 0.]])

        def net(features):
            x = features[:, 0]
            return torch.stack([x-2, torch.zeros_like(x), 2-x], 1)

        raw, _ = self.policy.rollout(net, states, 0., 'raw')
        self.assertEqual(raw[:, 0].tolist(), [1, 1])
        for rule in ('center', 'reflect'):
            actions, costs = self.policy.rollout(net, states, 0., rule)
            self.assertEqual(actions[:, 0].tolist(), [-1, 1])
            self.assertTrue(torch.equal(actions[0], -actions[1]))
            self.assertEqual(costs[0], costs[1])

    def test_handover_matches_independent_simulator_on_both_panels(self):
        import numpy as np
        for number in (717193, 92651):
            np.testing.assert_array_equal(self.policy.handover(number).numpy(), self.verify.handover(number))
