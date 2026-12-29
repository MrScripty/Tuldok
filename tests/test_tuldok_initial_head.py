"""Separate supervised-head initialization from the direct plume model's backbone."""
from importlib import metadata
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


class InitialHead(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
            metadata.version('numpy')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest(str(exc)) from exc
        import torch
        cls.torch = torch
        cls.addClassCleanup(torch.set_rng_state, torch.get_rng_state())
        cls.addClassCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/'plume-jepa'), str(examples/'plume-world/code')]
        with patch.object(sys, 'path', paths+sys.path), patch.dict(sys.modules):
            for name in ('fit_head', 'verify_head', 'prepare_head', 'verify_readouts', 'verify', 'prepare',
                         'jepa', 'simulate', 'readout_data', 'fit_readouts', 'prepare_readouts'):
                sys.modules.pop(name, None)
            import fit_head
            import prepare_head
            import verify_head
            cls.fit, cls.prep, cls.check = fit_head, prepare_head, verify_head

    def test_donor_is_the_post_backbone_draw_not_a_fresh_random_head(self):
        left = self.check.original(227).state_dict()
        right = self.check.original(233).state_dict()
        crossed = self.fit.initialize(16, 227, 233).state_dict()
        self.assertEqual(left.keys(), crossed.keys())
        for key, value in crossed.items():
            donor = right if key.startswith('head.') else left
            self.assertTrue(self.torch.equal(donor[key], value), key)
        self.assertFalse(self.torch.equal(left['head.weight'], right['head.weight']))

    def test_all_eight_cells_train_direct_without_test_or_control_access(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/'head'
            self.prep.generate(root, False)
            recipes = list((root/'project/recipes').glob('*.json'))
            self.assertEqual(len(recipes), 8)
            cells = set()
            for path in recipes:
                run = json.loads(path.read_bytes())['run']
                cfg = run['settings']
                self.assertEqual((cfg['steps'], cfg['objective']), (696, 'direct'))
                self.assertEqual({v['output'] for v in run['inputs'].values()}, {'train', 'validation'})
                cells.add((cfg['seed'], cfg['head'], cfg['stream']))
            self.assertEqual(cells, {(b, h, w) for b in (227, 233) for h in (227, 233) for w in (227, 233)})

    def test_direction_check_holds_starting_backbone_fixed(self):
        deltas = {(b, h, w): self.torch.tensor([1., 0.] if h == 227 else [0., 2.])
                  for b, h, w in self.prep.cells(False)}
        for row in self.check.update_alignment(deltas):
            self.assertEqual(row['change_head'], 0.)
            self.assertEqual(row['change_stream'], 1.)
        deltas[227, 227, 233].zero_()
        with self.assertRaisesRegex(ValueError, 'zero update'):
            self.check.update_alignment(deltas)

    def test_factor_must_reduce_error_at_both_settings_on_both_streams(self):
        scores = {(b, h, w): (.35 if h == 227 else .25) for b, h, w in self.prep.cells(False)}
        scores[233, 233, 233] = .32
        result = self.check.effects(scores)
        self.assertAlmostEqual(result['233']['interaction'], -7.)
        self.assertEqual(result['passes'], dict(head=False, backbone=False))
        scores[233, 233, 233] = .26
        self.assertEqual(self.check.effects(scores)['passes'], dict(head=True, backbone=False))
