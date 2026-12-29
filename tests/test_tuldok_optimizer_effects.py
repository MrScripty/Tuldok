"""The optimizer diagnostic must leave the real JEPA trajectory unchanged."""
from copy import deepcopy
from importlib import metadata
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch


class OptimizerEffects(unittest.TestCase):
    def test_interventions_preserve_both_model_and_optimizer_after_warmup(self):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                self.skipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            self.skipTest(str(exc))
        import torch
        self.addCleanup(torch.set_rng_state, torch.get_rng_state())
        self.addCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        path = Path(__file__).resolve().parents[1]/'examples/plume-jepa'
        with patch.object(sys, 'path', [str(path), *sys.path]), patch.dict(sys.modules):
            for name in ('jepa', 'simulate'):
                sys.modules.pop(name, None)
            code = runpy.run_path(str(path/'optimizer_effects.py'))
        torch.manual_seed(251)
        model = code['JEPA'](16)
        model.head = torch.nn.Conv2d(16, 1, 1)
        opt = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), foreach=False)
        data = (torch.rand(2, 24, 24), torch.rand(2, 8, 24, 24, 2), torch.rand(2, 24, 24))
        code['update'](model, opt, data, 1, .1)
        control, original = deepcopy((model, opt))
        code['update'](control, original, data, 1, .1)
        row = code['diagnose'](model, opt, data, .1)
        self.assertEqual(row['values'], 7376)
        self.assertGreater(row['zero_l2'], 0)
        self.assertGreater(row['interaction_l2'], 0)
        torch.testing.assert_close(model.state_dict(), control.state_dict(), atol=0, rtol=0)
        torch.testing.assert_close(opt.state_dict(), original.state_dict(), atol=0, rtol=0)
