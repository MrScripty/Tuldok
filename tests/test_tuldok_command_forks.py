"""Check gradient matching against independently differentiated objectives."""
from importlib import metadata
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch


class CommandForks(unittest.TestCase):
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
        path = Path(__file__).resolve().parents[1]/'examples/plume-jepa'
        with patch.object(sys, 'path', [str(path), *sys.path]), patch.dict(sys.modules):
            for name in ('jepa', 'simulate', 'prepare', 'prepare_readouts', 'readout_data',
                         'verify', 'fit_readouts', 'verify_readouts'):
                sys.modules.pop(name, None)
            cls.code = runpy.run_path(str(path/'fork_commands.py'))

    def test_gradient_matches_direction_and_full_vector_length(self):
        t = self.t
        x = t.tensor([[1., 2.], [3., -1.], [0., 4.], [-1., 0.]])
        y = t.tensor([2., -1., 5., 3.])
        for arm in self.code['ARMS']:
            w, b = t.tensor([.3, .25], requires_grad=True), t.tensor(.5, requires_grad=True)
            z = x @ w + b
            error = (z - y).reshape(2, 2)
            loss = t.nn.SmoothL1Loss()

            def reduce(values):
                return loss(values, t.zeros_like(values))

            base = reduce(error)
            paired = base + 4 * reduce(error.diff(dim=1)/2)
            balanced = paired + 4 * reduce(error.mean(dim=1))

            def vector(objective):
                dw, db = t.autograd.grad(objective, (w, b), retain_graph=True)
                return t.cat((dw, db[None]))

            direction = vector(dict(base=base, paired=paired, scaled=base, balanced=balanced)[arm])
            norm = vector(base if arm == 'base' else paired).norm()
            self.code['backward']([w, b], z, y, arm)
            t.testing.assert_close(t.cat((w.grad, b.grad[None])), direction * (norm / direction.norm()))

    def test_zero_gradient_cannot_match_norm(self):
        x = self.t.ones(4, requires_grad=True)
        with self.assertRaisesRegex(ValueError, 'Undefined gradient match'):
            self.code['backward']([x], x, x.detach(), 'scaled')
