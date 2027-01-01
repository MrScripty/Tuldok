from importlib import metadata, util
from pathlib import Path
import unittest


def load(name):
    path = Path(__file__).resolve().parents[1]/'examples/model-families/online'/(name+'.py')
    spec = util.spec_from_file_location('online_'+name, path)
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Online(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            metadata.version('numpy')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Needs NumPy') from exc
        cls.policy = load('online_eval')

    def test_only_first_eligible_veto_and_no_phantom_coasts(self):
        veto = self.policy.veto
        self.assertFalse(veto('both', False, True, False, 0))
        self.assertFalse(veto('both', False, False, True, 0))
        self.assertTrue(veto('both', False, True, True, 0))
        self.assertTrue(veto('both', True, False, False, 0))
        self.assertFalse(veto('last', False, False, True, 8))
        self.assertTrue(veto('last', False, False, True, 9))
        with self.assertRaises(ValueError):
            veto('other', True, True, True, 3)

    def test_random_rule_preserves_intact_when_no_extension_occurs(self):
        import numpy as np
        actions = np.array([[1, -1, 1], [0, -1, 0], [0, 0, 0]])
        intact = np.array([1, 3, 3])
        gains = np.array([[1., 2., 3.], [4., 5., 6.], [7., 8., 9.]])
        for count, rate, expected in [(0, 0, [2, 0, 0]), (1, .5, [1.5, 2.5, 0]), (2, 1, [1, 5, 0])]:
            result, p = self.policy.random_rule(actions, intact, gains, count)
            self.assertAlmostEqual(p, rate)
            np.testing.assert_allclose(result, expected, rtol=0, atol=1e-12)
        with self.assertRaises(ValueError):
            self.policy.random_rule(actions, intact, gains, 3)

    def test_two_chances_on_one_path_and_one_on_another(self):
        import numpy as np
        result, p = self.policy.random_rule(np.array([[1, 0, 1], [0, -1, 0]]), np.array([3, 3]),
                                            np.array([[1., 200., 3.], [200., 4., 200.]]), 1)
        # Solve (1-p)^2 + (1-p) = 1.
        self.assertAlmostEqual(p, (3-5**.5)/2)
        np.testing.assert_allclose(result, [p+3*p*(1-p), 4*p], atol=1e-12, rtol=0)

    def test_no_opportunities(self):
        import numpy as np
        result, p = self.policy.random_rule(np.array([[1, -1]]), np.array([0]), np.array([[-2., 3.]]), 0)
        self.assertEqual(p, 0)
        np.testing.assert_array_equal(result, [-2.])


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('numpy')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Needs the model family CPU environment.') from exc
        cls.verify = load('verify')

    def test_ignore_natural_coast_then_resume_normal_thrust_after_one_skip(self):
        from unittest.mock import patch
        import sys
        import torch
        policy = load('online_eval')
        root = Path(__file__).resolve().parents[1]/'examples/model-families'
        paths = [str(root/name) for name in ('coasting', 'code', 'timing')]
        with patch.dict(sys.modules), patch.object(sys, 'path', paths+sys.path):
            import coasting_eval
            baseline = 0

            def decisions(net, x, v, tick):
                nonlocal baseline
                if tick == 0:
                    baseline += 1
                return torch.full_like(x, bool(tick or baseline == 1), dtype=torch.bool), x.sign().long()

            states = torch.tensor([[1., 0.], [-1., 0.]])
            with patch.object(coasting_eval, 'decisions', decisions):
                first, actions, _ = policy.rollout(None, states, 'both')
            self.assertEqual(first.tolist(), [1])
            self.assertEqual(actions[0].tolist(), [0, 0]+[1]*8)
            self.assertEqual(actions[1].tolist(), [0, 0]+[-1]*8)

    def test_new_coverage_and_earlier_actions_have_a_common_denominator(self):
        import numpy as np
        split = self.verify.events(np.array([10, 10, 5, 2]), np.array([2, 3, 4, 2]), np.array([4., 0., -3., 0.]))
        self.assertEqual(split['added'], dict(benefit=1, harm=0, tie=1, contribution=1.))
        self.assertEqual(split['earlier'], dict(benefit=0, harm=1, tie=0, contribution=-.75))

    def test_control_refuses_a_mismatched_rate(self):
        import numpy as np
        with self.assertRaises(AssertionError):
            self.verify.expected_random(np.array([[0, 1]]), np.array([2]), np.array([1]), np.zeros((1, 2)), .5)


class CostAttribution(unittest.TestCase):
    def test_last_step_has_no_rebound_and_original_veto_is_not_new(self):
        try:
            import numpy as np
        except ImportError as exc:
            raise unittest.SkipTest('Needs NumPy') from exc
        feedback = load('feedback')
        # Half the starts already skip the last thrust. Adding it on the rest
        # costs nothing at rest and saves exactly one transition.
        states = np.zeros((1024, 2), np.float32)
        original = np.full(512, 10)
        original[::2] = 9
        actions = np.zeros((1024, 10), np.int8)
        actions[1::2, 9] = 1
        actions[512:] = -actions[:512]
        gains = np.zeros((512, 10))
        gains[:, 9] = .045**2*1.4+.002
        cheap = np.full(512, 9)
        values, events = feedback.parts(dict(states=states, gains=gains, intact_actions=actions,
                                             cheap_actions=np.zeros_like(actions), intact_first=original,
                                             both_first=original, cheap_first=cheap, last_first=cheap))
        self.assertEqual(events, dict(early=0, final=256, blocked=256, delayed=0))
        self.assertEqual(values['later'], 0.)
        self.assertAlmostEqual(values['immediate'], (.045**2*1.4+.002)/2)
