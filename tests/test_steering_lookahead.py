"""Check the one-extra-attempt policy and the matched control."""
from importlib import metadata, util
from itertools import combinations
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class Lookahead(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use a CPU-only PyTorch interpreter.')
            metadata.version('numpy')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Use the model family CPU environment.') from exc
        root = Path(__file__).resolve().parents[1]/'examples/model-families'
        spec = util.spec_from_file_location('lookahead_check', root/'lookahead/verify.py')
        cls.check = util.module_from_spec(spec)
        spec.loader.exec_module(cls.check)
        spec = util.spec_from_file_location('lookahead_feedback', root/'lookahead/feedback.py')
        cls.feedback = util.module_from_spec(spec)
        spec.loader.exec_module(cls.feedback)
        paths = [str(root/name) for name in ('coasting', 'code', 'timing')]
        with patch.dict(sys.modules), patch.object(sys, 'path', paths+sys.path):
            spec = util.spec_from_file_location('lookahead', root/'lookahead/lookahead_eval.py')
            cls.policy = util.module_from_spec(spec)
            spec.loader.exec_module(cls.policy)

    def test_compare_against_all_equal_size_subsets_and_include_unchanged_rows(self):
        import numpy as np
        base = np.array([4., 1., 3., 2.])
        cheap = np.array([1., 1., 8., 0.])
        early = np.array([True, False, True, True])
        for count in range(4):
            actual = self.policy.matched(base, cheap, early, count)
            outcomes = []
            for selected in combinations([0, 2, 3], count):
                outcome = base.copy()
                outcome[list(selected)] = cheap[list(selected)]
                outcomes.append(outcome)
            np.testing.assert_allclose(actual, np.mean(outcomes, axis=0))
        np.testing.assert_array_equal(self.policy.matched(base, base, np.zeros(4, bool), 0), base)
        with self.assertRaises(ValueError):
            self.policy.matched(base, cheap, early, 4)

    def test_rejection_preserves_original_veto(self):
        import torch
        calls = []

        def decisions(net, x, v, tick):
            # Reject a cheap first coast. At the next opportunity the intact veto fires.
            return torch.full_like(x, tick < 0 and len(calls) > 0, dtype=torch.bool), x.sign().long()

        def loss(net, x, v, available):
            calls.append(available)
            return torch.full_like(x, 0. if available else 1.)

        states = torch.tensor([[.01, 0.], [-.01, 0.]])
        with patch.object(self.policy, 'decisions', decisions), patch.object(self.policy, 'next_cost', loss):
            result = self.policy.rollout(None, states, 'lookahead')
        self.assertEqual(calls, [True, False])
        self.assertEqual(result['offer'].tolist(), [0])
        self.assertEqual(result['first'].tolist(), [1])
        self.assertEqual(result['actions'][0].tolist(), [1, 0]+[1]*8)
        self.assertEqual(result['extra_calls'], 6)

    def test_never_reconsider_a_rejected_skip(self):
        import torch

        def decisions(net, x, v, tick):
            return torch.zeros_like(x, dtype=torch.bool), x.sign().long()

        def loss(net, x, v, available):
            return torch.full_like(x, 0. if available else 1.)

        states = torch.tensor([[.01, 0.], [-.01, 0.]])
        with patch.object(self.policy, 'decisions', decisions), patch.object(self.policy, 'next_cost', loss):
            result = self.policy.rollout(None, states, 'lookahead')
        self.assertEqual(result['offer'].tolist(), [0])
        self.assertEqual(result['first'].tolist(), [10])
        self.assertEqual(result['extra_calls'], 6)

    def test_restore_veto_only_on_proposed_thrust_branch(self):
        import torch
        x = torch.tensor([.2])
        v = torch.zeros_like(x)

        def decisions(net, x, v, tick):
            return torch.full_like(x, tick < 0, dtype=torch.bool), torch.ones_like(x, dtype=torch.long)

        with patch.object(self.policy, 'decisions', decisions):
            reserved = self.policy.next_cost(None, x, v, True)
            used = self.policy.next_cost(None, x, v, False)
        torch.testing.assert_close(reserved, x*x)
        self.assertGreater(used.item(), reserved.item())

    def test_one_outlier_is_insufficient_even_if_there_are_fewer_losing_fits(self):
        def row(value):
            levels = dict(cheap=-1., intact=0., matched=-.5, lookahead=value)
            panel = dict(levels=levels, offered=2, blocked=1, loss=1, gain=0, tie=0, extra_calls=6,
                         prevented=1., forgone=0.)
            return dict(levels=levels, panels={str(n): panel for n in self.check.PANELS})

        self.assertTrue(self.check.summarize([row(0.)]*32)['passes'])
        result = self.check.summarize([row(-1.)]*31+[row(32.)])
        self.assertGreater(result['changes']['lookahead_minus_matched']['mean'], 0)
        self.assertEqual(result['changes']['lookahead_minus_cheap']['omit_one_seed'][0], 0)
        self.assertFalse(result['passes'])

    def test_time_and_direction_are_separate_from_acceptance(self):
        import numpy as np
        sample = tuple(map(np.array, [[True, True, False, False], [-1, 1, 0, -1],
                                      [2., 3., -1., -2.], [-4., -1., 5., 2.]]))
        parts = self.feedback.split([sample])
        self.assertEqual(parts['accepted']['toward']['net'], -2.)
        self.assertEqual(parts['accepted']['all']['reversed'], 1)
        self.assertEqual(parts['blocked']['zero']['helped'], 1)
        self.assertEqual(parts['blocked']['all']['reversed'], 1)
        self.assertEqual(parts['blocked']['toward']['hurt'], 0)
