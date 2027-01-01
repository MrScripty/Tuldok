"""Feedback must start at the intended step in each steering trajectory."""
from importlib import metadata, util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]/'examples/model-families'


def load(name):
    spec = util.spec_from_file_location('feedback_'+name, ROOT/'feedback'/(name+'.py'))
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Feedback(unittest.TestCase):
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
        paths = [str(ROOT/name) for name in ('coasting', 'code', 'timing')]
        with patch.dict(sys.modules), patch.object(sys, 'path', paths+sys.path):
            cls.policy = load('feedback_eval')

    def test_first_omission_excludes_later_changes_and_never_triggered_cases(self):
        import torch
        zero = torch.tensor([[1, -1, 0], [1, 0, -1], [1, 0, 1]])
        once = torch.tensor([[0, 1, 1], [1, 0, 0], [1, 0, 1]])
        self.assertEqual(self.policy.first_omission(zero, once).tolist(), [0, 2, 3])
        for pair in [(1, -1), (0, 1)]:
            zero[0, 0], once[0, 0] = pair
            with self.assertRaisesRegex(ValueError, 'suppress'):
                self.policy.first_omission(zero, once)

    def test_one_held_command_means_one_after_the_omission(self):
        import torch
        planned = torch.ones((4, 5), dtype=torch.long)
        states = torch.zeros(8, 2)
        first = torch.tensor([0, 1, 4, 5]*2)
        zero = torch.cat([planned, -planned])
        wait = torch.ones(8, dtype=torch.bool)
        with patch.object(self.policy, 'decisions', return_value=(wait, zero[:, 0])):
            actual, _ = self.policy.delayed(None, states, zero, first, 1)
            self.assertEqual(actual[:4].tolist(), [[0, 1, 0, 0, 0], [1, 0, 1, 0, 0],
                                                    [1, 1, 1, 1, 0], [1, 1, 1, 1, 1]])
        with patch.object(self.policy, 'decisions', side_effect=AssertionError):
            held, _ = self.policy.delayed(None, states, zero, first, 10)
            self.assertEqual(held[0].tolist(), [0, 1, 1, 1, 1])

    def test_displacement_decays_and_cost_components_are_separate(self):
        import numpy as np
        zero = np.zeros((2, 10, 2))
        commands = np.zeros((2, 10))
        commands[:, 8] = [1, -1]
        actual = zero.copy()
        actual[0, 8:] = [[-.045, -.045], [-.0855, -.0405]]
        actual[1] = -actual[0]
        self.verify.check_displacement(zero, actual, commands, np.array([8, 8]))
        costs, parts = self.verify.costs(actual, commands)
        self.assertAlmostEqual(parts['thrust'], .002)
        self.assertAlmostEqual(parts['position'], .045**2 + .0855**2)
        self.assertAlmostEqual(parts['speed'], .4*(.045**2+.0405**2))
        self.assertAlmostEqual(costs[0], sum(parts.values()))
        actual[1, 9, 0] = .045
        with self.assertRaises(AssertionError):
            self.verify.check_displacement(zero, actual, commands, np.array([8, 8]))
