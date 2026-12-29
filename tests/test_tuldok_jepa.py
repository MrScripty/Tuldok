"""Architecture and split invariants for the action-conditioned JEPA study."""
from importlib import metadata
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/plume-jepa'


class PlumeJEPA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Requires CPU PyTorch and SafeTensors.') from exc
        import torch
        cls.torch = torch
        cls.addClassCleanup(torch.set_rng_state, torch.get_rng_state())
        cls.addClassCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        with patch.object(sys, 'path', [str(EXAMPLE), str(EXAMPLE.parent / 'plume-world/code'), *sys.path]), patch.dict(sys.modules):
            for name in ('prepare', 'simulate', 'jepa', 'evaluate'):
                sys.modules.pop(name, None)
            import evaluate
            import jepa
            import prepare
            import simulate
            cls.prep, cls.evaluation, cls.study, cls.sim = prepare, evaluate, jepa, simulate

    def test_window_boundaries_and_excluded_future(self):
        torch = self.torch
        frames = torch.arange(20).view(2, 10)
        actions = frames[:, :-1]
        x, commands, target = self.study.window(frames, actions, torch.arange(4))
        self.assertEqual(x.tolist(), [0, 1, 10, 11])
        self.assertEqual(target.tolist(), [8, 9, 18, 19])
        self.assertEqual(commands.tolist(), [list(range(i, i + 8)) for i in x.tolist()])

    def test_target_is_detached_and_tracks_the_online_encoder(self):
        torch = self.torch
        torch.manual_seed(11)
        model = self.study.JEPA(8)
        frame = torch.rand(2, 8, 8, requires_grad=True)
        future = torch.rand_like(frame, requires_grad=True)
        expected = model.encode_target(future)
        self.assertFalse(expected.requires_grad)
        prediction = model(frame, torch.randn(2, 8, 8, 8, 2), True)
        (prediction - expected).square().mean().backward()
        self.assertIsNone(future.grad)
        for part in [model.predictor, model.context]:
            self.assertGreater(sum(p.grad.abs().sum() for p in part.parameters()).item(), 0)
        self.assertTrue(all(p.grad is None for p in model.target.parameters()))
        original = next(model.target.parameters()).clone()
        with torch.no_grad():
            next(model.context.parameters()).add_(1)
        model.update_target()
        torch.testing.assert_close(next(model.target.parameters()), original + 0.01)

    def test_blind_arm_cannot_distinguish_shared_history_and_action_can(self):
        torch = self.torch
        torch.manual_seed(17)
        model = self.study.JEPA(8)
        frames, commands = self.sim.simulate([1])
        x = torch.from_numpy(frames[0, :, 8])
        u = torch.from_numpy(commands[0, :, 8:16])
        blind = model(x, u, False)
        self.assertTrue(torch.equal(blind[0], blind[1]))
        pred = model(x, u, True)
        self.assertFalse(torch.equal(pred[0], pred[1]))
        torch.testing.assert_close(model(x, u.flip(0), True), pred.flip(0))
        held = frames[:, :, 8].astype('f8')
        target = frames[:, :, 16].astype('f8')
        scores = self.evaluation.scores(held, target, held)
        self.assertEqual(scores['response'][0], 1.)
        self.assertEqual(scores['swapped'][0], scores['endpoint'][0])

    def test_training_has_no_evaluator_or_held_out_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'study'
            self.prep.prepare(root, quick=False)
            run = json.loads((root / 'project/recipes/jepa.json').read_text())['run']
            self.assertEqual(run['inputs'], {'data': {'from': 'datasets/plumes', 'output': 'train'}})
            self.assertNotIn('evaluate.py', run['sources'])
            for split in ['validation', 'test']:
                bench = json.loads((root / f'project/benchmarks/{split}.json').read_text())
                self.assertEqual(bench['run']['inputs']['data']['output'], split)
                self.assertIn('evaluate.py', bench['run']['sources'])
            design = json.loads((root / 'design.json').read_text())
            self.assertEqual([arm['flops_per_step'] for arm in design['arms']], ['205848576'] * 2)
            self.assertEqual(int(design['ceiling_flops']), 205848576 * 512)
