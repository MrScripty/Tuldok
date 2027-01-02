"""Check the two synchronized steering paths against separate policy calls."""
from importlib import import_module, metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class SteeringFork(unittest.TestCase):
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
        paths = [str(root/name) for name in ('fork', 'margin', 'coasting', 'code', 'timing', 'lookahead')]
        # Restore only the example modules. Removing native packages from
        # sys.modules can make the next import initialize them twice.
        names = ('fork_eval', 'replay', 'batching', 'summary', 'common', 'timing',
                 'control', 'coasting_eval', 'lookahead_eval', 'margin_eval')
        previous = {name: sys.modules.pop(name) for name in names if name in sys.modules}

        def restore():
            for name in names:
                sys.modules.pop(name, None)
            sys.modules.update(previous)

        cls.addClassCleanup(restore)
        with patch.object(sys, 'path', paths+sys.path):
            cls.fork = import_module('fork_eval')
            cls.replay = import_module('replay')
            cls.batching = import_module('batching')
            cls.summary = import_module('summary')

    def test_offer_cutoff_and_ties(self):
        f = self.fork
        torch = f.torch
        offer = torch.tensor([0, 8, 9, 10])
        commands = torch.zeros((2, 4, 10), dtype=torch.int8)
        costs = torch.zeros_like(commands, dtype=torch.float32)
        costs[0, 0, 0] = costs[1, 0, 1] = costs[0, 0, 2] = 1
        costs[0, 1, 8] = costs[1, 1, 9] = costs[0, 2, 9] = 1
        self.assertEqual(f.decide(offer, commands, costs, 2)['skip'].tolist(), [False, False, True, False])
        self.assertEqual(f.decide(offer, commands, costs)['skip'].tolist(), [True, False, True, False])

    def test_independent_paths_and_batched_controls(self):
        f = self.fork
        torch = f.torch
        with torch.inference_mode():
            class Outward(torch.nn.Module):
                def forward(self, inputs):
                    x = inputs[:, 0]
                    return torch.stack((-x, torch.zeros_like(x), x), 1)

            net = Outward()
            states, _ = f.starts(1)
            states = states[:64]
            data = f.measure(net, states, 1)
            self.assertTrue((data['offer'] < 10).any())
            for spend in (0, 1):
                offer, commands, costs = self.replay.reference(net, states, bool(spend))
                self.assertTrue(torch.equal(offer, data['offer']))
                self.assertTrue(torch.equal(commands, data['commands'][spend]))
                self.assertTrue(torch.equal(costs, data['costs'][spend]))
            for method in ('short', 'deep'):
                control = self.batching.optimized(net, states, method, 1)
                self.assertTrue(torch.equal(control['cost'], data[method]))

    def test_one_harmed_controller_blocks_the_cost_claim(self):
        np = self.summary.np
        base = np.ones((24, 4, 512))
        complete = np.zeros_like(base)
        complete[0] = 2
        result = self.summary.contrast(base, complete, base != complete)
        self.assertFalse(result['passes'])
        self.assertEqual(result['better'], 23)
        self.assertEqual(result['worst_case'], '401/721001-0')
        self.assertEqual(result['harmed'], 2048)
