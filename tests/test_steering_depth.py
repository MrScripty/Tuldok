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
