"""Check the two synchronized steering paths against separate policy calls."""
from importlib import import_module, metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class SteeringImpulse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
            metadata.version('numpy')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Install the model family CPU environment.') from exc
        root = Path(__file__).resolve().parents[1]/'examples/model-families'
        paths = [str(root/name) for name in ('impulse', 'fork', 'margin', 'coasting', 'code', 'timing', 'lookahead')]
        # Restore only the example modules. Removing native packages from
        # sys.modules can make the next import initialize them twice.
        names = ('impulse_eval', 'fork_eval', 'replay', 'batching', 'summary', 'common', 'timing',
                 'control', 'coasting_eval', 'lookahead_eval', 'margin_eval')
        previous = {name: sys.modules.pop(name) for name in names if name in sys.modules}

        def restore():
            for name in names:
                sys.modules.pop(name, None)
            sys.modules.update(previous)

        cls.addClassCleanup(restore)
        with patch.object(sys, 'path', paths+sys.path):
            cls.study = import_module('impulse_eval')

    def test_after_the_offer_only_and_no_second_veto(self):
        f = self.study
        torch = f.torch

        class AlwaysVeto(torch.nn.Module):
            def forward(self, inputs):
                x, _, tick = inputs.unbind(1)
                return torch.stack((-x, -100*tick, x), 1)

        states = torch.tensor([[0.5, 0.0]]*3)
        offer = torch.tensor([0, 9, 10])
        commands = torch.ones((2, 3, 10), dtype=torch.int8)
        commands[1, 0, 0] = commands[1, 1, 9] = 0
        live, cost = f.finish(AlwaysVeto(), states, offer, commands, f.PUSH, True)
        self.assertEqual(live[0, 0].tolist(), [1, 0]+[1]*8)
        self.assertEqual(live[1, 0].tolist(), [0]+[1]*9)
        self.assertTrue(torch.equal(live[:, 1:], commands[:, 1:]))
        _, clean = f.finish(None, states, offer, commands, 0, False)
        self.assertTrue(torch.equal(cost[:, 1:], clean[:, 1:]))
        self.assertTrue(torch.equal(cost[:, 0, 0], clean[:, 0, 0]))
        self.assertFalse(torch.equal(cost[:, 0, 1], clean[:, 0, 1]))

    def test_disagreement_and_mean_cancellation(self):
        f = self.study
        torch = f.torch
        offer = torch.tensor([0, 1, 10])
        actions = torch.zeros((2, 3, 10), dtype=torch.int8)
        actions[0, 0, 0] = actions[0, 1, 1] = 1
        states = torch.tensor([[0., 0.], [-0.25, 0.1], [0., -0.1]])
        totals = []
        for push in (-f.PUSH, 0, f.PUSH):
            chosen, cost = f.finish(None, states, offer, actions, push, False)
            self.assertTrue(torch.equal(chosen, actions))
            totals.append(cost.double().sum(2))
        penalty = (totals[0]+totals[2])/2-totals[1]
        self.assertTrue(torch.all(penalty[:, :2] > 0))
        torch.testing.assert_close(penalty[0], penalty[1], atol=3e-6, rtol=0)
        self.assertFalse(torch.equal(totals[0][:, 0], totals[2][:, 0]))
