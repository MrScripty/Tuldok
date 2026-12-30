"""Regression checks for the encoder and predictor initialization study."""
from importlib import metadata
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class InitialParts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Requires CPU PyTorch and SafeTensors.') from exc
        import torch
        from safetensors import torch as tensors  # noqa: F401
        from tuldok_project import v1  # noqa: F401
        cls.torch = torch
        cls.addClassCleanup(torch.set_rng_state, torch.get_rng_state())
        root = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(root/'plume-jepa'), str(root/'plume-world/code'), *sys.path]
        with patch.object(sys, 'path', paths), patch.dict(sys.modules):
            for name in ('jepa', 'prepare_teacher', 'prepare_readouts', 'prepare_initial_parts', 'verify',
                         'verify_components', 'verify_teacher', 'verify_initial_parts', 'simulate', 'fit_readouts'):
                sys.modules.pop(name, None)
            import jepa
            import prepare_initial_parts
            import verify_initial_parts
            cls.model, cls.study, cls.audit = jepa, prepare_initial_parts, verify_initial_parts

    def test_predictor_comes_from_an_intact_draw_and_teacher_follows_context(self):
        torch = self.torch
        mixed = self.model.initialize(dict(seed=97, encoder_seed=71, predictor_seed=83, width=16))
        for name, seed in [('context', 71), ('target', 71), ('predictor', 83)]:
            torch.manual_seed(seed)
            intact = self.model.JEPA(16)
            for a, b in zip(getattr(mixed, name).parameters(), getattr(intact, name).parameters(), strict=True):
                self.assertTrue(torch.equal(a, b))
                self.assertEqual(a.requires_grad, name != 'target')

    def test_strict_half_sign_and_omissions(self):
        grid = {(97, 97): -4}
        for k in range(5):
            grid.update({(k, 97): -1, (97, k): -2, (k, k): 0})
        result = self.audit.contrasts(grid, 97)
        self.assertEqual(result['mean'], dict(encoder=3, predictor=2, both=4, interaction=-1))
        self.assertEqual(result['sufficient'], dict(encoder=True, predictor=False))
        grid[0, 97] = -4
        self.assertFalse(self.audit.contrasts(grid, 97)['sufficient']['encoder'])
        grid[0, 97] = 10
        grid[1, 97] = grid[2, 97] = -3
        self.assertFalse(self.audit.contrasts(grid, 97)['sufficient']['encoder'])
        for value in [float('nan'), float('inf')]:
            with self.assertRaises(ValueError):
                self.audit.contrasts({**grid, (0, 0): value}, 97)
        del grid[1, 97]
        with self.assertRaises(ValueError):
            self.audit.contrasts(grid, 97)

    def test_design_retains_every_single_switch_and_fixed_stream(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/'parts'
            self.study.prepare(root)
            recipes = {p.stem: json.loads(p.read_bytes()) for p in (root/'project/recipes').glob('*.json')}
            self.assertEqual(len(recipes), 32)
            self.assertEqual([k for k, v in recipes.items() if 'derived_from' not in v], ['jepa-e97-p97'])
            for doc in recipes.values():
                cfg = doc['run']['settings']
                self.assertEqual((cfg['seed'], cfg['stream']), (97, 97))
                keys = ('encoder_seed', 'predictor_seed', 'objective')
                controls = doc.get('compared_with', [])
                self.assertEqual(len(controls), sum(cfg[k] != base for k, base in zip(keys, (97, 97, 'jepa'))))
                for other in controls:
                    changed = recipes[other['recipe'].split('/')[1]]['run']['settings']
                    self.assertEqual(sum(changed[k] != cfg[k] for k in cfg), 1)
            with self.assertRaises(ValueError):
                self.study.prepare(root)
