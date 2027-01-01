"""Exercise a single-use veto inside a bounded feedback forecast."""
from importlib import metadata, util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class Depth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use a CPU-only PyTorch interpreter.')
            metadata.version('numpy')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Use the model family CPU environment.') from exc
        import torch
        cls.torch = torch
        root = Path(__file__).resolve().parents[1]/'examples/model-families'
        paths = [str(root/name) for name in ('coasting', 'code', 'timing', 'lookahead')]
        with patch.dict(sys.modules), patch.object(sys, 'path', paths+sys.path):
            spec = util.spec_from_file_location('depth_eval', root/'depth/depth_eval.py')
            cls.policy = util.module_from_spec(spec)
            spec.loader.exec_module(cls.policy)

    def test_first_future_thrust_consumes_only_the_available_veto(self):
        torch = self.torch
        x = torch.tensor([0.3, -0.3])
        v = torch.zeros_like(x)
        seen = []

        def observe(x, v, action):
            seen.append(action.tolist())
            return x, v, x.square()

        p = self.policy
        with patch.object(p, 'transition', observe), patch.object(
                p, 'proposal', return_value=x.sign().long()), patch.object(
                p, 'decisions', return_value=(x != 0, None)):
            _, calls = p.future(None, x, v, True, 3, 'feedback')
            self.assertEqual(seen, [[0, 0], [1, -1], [1, -1]])
            self.assertEqual(calls, 12)
            seen.clear()
            _, calls = p.future(None, x, v, False, 3, 'drift')
            self.assertEqual(seen, [[1, -1], [0, 0], [0, 0]])
            self.assertEqual(calls, 2)
            seen.clear()
            costs, calls = p.future(None, x, v, True, 0, 'feedback')
            self.assertEqual((seen, calls, costs.tolist()), ([], 0, []))

    def test_last_offer_uses_only_the_remaining_commands(self):
        torch = self.torch
        p = self.policy
        states = torch.tensor([[.01, 0.], [-.01, 0.]])
        attempts = [torch.zeros(2, dtype=torch.long)]*8 + [torch.tensor([1, -1])]
        attempts += [torch.tensor([1, -1])]*3
        with patch.object(p, 'proposal', side_effect=attempts), patch.object(
                p, 'decisions', return_value=(torch.zeros(2, dtype=torch.bool), None)):
            run = p.predict(None, states, 'feedback')
        self.assertEqual(run['offer'].tolist(), [8])
        self.assertEqual(run['extra_calls'], 6)
        self.assertEqual(run['first'].tolist(), [8])

    def test_no_extra_decision_on_a_late_veto(self):
        torch = self.torch
        p = self.policy
        states = torch.tensor([[.01, 0.], [-.01, 0.]])
        with patch.object(p, 'proposal', return_value=torch.tensor([1, -1])), patch.object(
                p, 'decisions', return_value=(torch.ones(2, dtype=torch.bool), None)):
            for rule in ('feedback', 'drift'):
                run = p.predict(None, states, rule)
                self.assertEqual(run['offer'].tolist(), [10])
                self.assertEqual(run['first'].tolist(), [0])
                self.assertEqual(run['extra_calls'], 0)
                self.assertEqual(run['actions'][0].tolist(), [0]+[1]*9)
