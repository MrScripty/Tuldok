"""Check quota selection, tie handling, veto state and the expected random budget."""
from importlib import metadata, util
from itertools import combinations
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class Margin(unittest.TestCase):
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
        paths = [str(root/name) for name in ('coasting', 'code', 'timing', 'lookahead')]
        with patch.dict(sys.modules), patch.object(sys, 'path', paths+sys.path):
            for name in ('margin_eval', 'verify'):
                spec = util.spec_from_file_location(name, root/'margin'/f'{name}.py')
                module = util.module_from_spec(spec)
                spec.loader.exec_module(module)
                setattr(cls, name, module)

    def test_equal_absolute_gaps_use_the_first_index(self):
        p = self.margin_eval
        gaps = p.torch.tensor([-3., -2., 3., 2., 4., -4., 2., -4.])
        self.assertEqual(p.allocate(gaps, 'close', 17).tolist(), [1, 3])
        self.assertEqual(p.allocate(gaps, 'far', 17).tolist(), [4, 5])
        for rule in ('close', 'far', 'random'):
            self.assertEqual(len(p.allocate(gaps[:3], rule, 17)), 0)

    def test_random_expectation_matches_all_subsets(self):
        import numpy as np
        v = self.verify
        first = np.array([2]*9 + [7]*4 + [8, 9, 10])
        gaps = np.arange(len(first), dtype=float)
        masks, chance = v.allocation(first, gaps, 79)
        samples = [np.isin(np.arange(len(first)), [*a, b]) for a in combinations(range(9), 2)
                   for b in range(9, 13)]
        np.testing.assert_array_equal(chance, np.mean(samples, axis=0))
        for rule in ('close', 'far', 'random'):
            self.assertEqual(v.work(first, masks[rule]), [46, 40*16 + 6*(14+5)])
            self.assertFalse(masks[rule][13:].any())

    def test_first_path_can_consume_its_veto_only_once(self):
        p = self.margin_eval
        torch = p.torch
        x = torch.tensor([.05, -.05])
        zero = torch.zeros_like(x)

        def predict(rows):
            pos, _, tick = rows.unbind(1)
            return torch.stack((-pos, -tick, pos), 1)

        _, pair = p.advance(predict, x, zero, x, zero, x != 0)
        self.assertFalse(pair[-1].any())
        self.assertTrue(torch.equal(pair[1], zero))
        self.assertTrue(torch.equal(pair[3], x.sign()*.045))
        _, pair = p.advance(predict, *pair)
        self.assertTrue(torch.equal(pair[1], x.sign()*.045))

    def test_final_two_steps_cannot_be_extended(self):
        p = self.margin_eval
        torch = p.torch
        states = torch.zeros((8, 2))
        for time in (8, 9):
            def proposal(net, x, v):
                return torch.full_like(x, int(proposal.tick == time), dtype=torch.long)

            def decisions(net, x, v, tick):
                proposal.tick += 1
                return torch.zeros_like(x, dtype=torch.bool), None

            proposal.tick = 0
            with patch.object(p, 'proposal', proposal), patch.object(p, 'decisions', decisions):
                result = p.drive(torch.zeros_like, states, 'deep', 79)
            self.assertFalse(result['extended'].any())
            self.assertTrue((result['offer'] == time).all())
