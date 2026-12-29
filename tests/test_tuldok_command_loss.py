"""One observed state, two commanded futures and three matched learning signals."""
from importlib import metadata
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

EXAMPLE = Path(__file__).resolve().parents[1]/'examples/plume-jepa'


class CommandLoss(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Requires PyTorch and SafeTensors.') from exc
        import torch
        cls.torch = torch
        cls.addClassCleanup(torch.set_rng_state, torch.get_rng_state())
        cls.addClassCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        with patch.object(sys, 'path', [str(EXAMPLE), str(EXAMPLE.parent/'plume-world/code'), *sys.path]), patch.dict(sys.modules):
            for key in ('prepare_commands', 'command_data', 'fit_commands', 'score_commands', 'fit_readouts',
                        'prepare_readouts', 'simulate', 'jepa', 'prepare', 'readout_data'):
                sys.modules.pop(key, None)
            import command_data
            import fit_commands
            import score_commands
            import prepare_commands
            cls.data, cls.fit, cls.score, cls.prep = command_data, fit_commands, score_commands, prepare_commands

    def test_same_start_and_all_eight_commands_at_both_boundaries(self):
        import numpy as np
        t = self.torch
        frames, actions = self.data.simulate([7, 13])
        target = self.data.paired_futures(frames, actions)
        keys = [(0, 0, 0), (0, 1, 32), (1, 0, 1), (1, 1, 31)]
        index = t.tensor([66*i+33*j+k for i, j, k in keys])
        x, u, y = self.fit.batch(t.from_numpy(frames[:, :, 8:-8]), t.from_numpy(actions[:, :, 8:]),
                                 t.from_numpy(target), index)
        for row, (scene, branch, start) in enumerate(keys):
            for future in (0, 1):
                n = 2*row+future
                state = frames[scene, branch, start+8]
                commands = actions[scene, future, start+8:start+16]
                np.testing.assert_array_equal(x[n], state)
                np.testing.assert_array_equal(u[n], commands)
                for velocity in commands:
                    state = self.data.step(state, velocity)
                np.testing.assert_array_equal(y[n], state)
                if future == branch:
                    np.testing.assert_allclose(state, frames[scene, branch, start+16], atol=3e-7)

    def test_rotating_moves_both_target_and_prediction(self):
        t = self.torch
        y = t.tensor([1., 3., 5., 2.])
        x = t.tensor([1., 3., 5.5, 2.5], requires_grad=True)
        base = self.fit.objective(x, y, 'base')
        self.assertAlmostEqual(base.item(), .0625)
        # Both forecasts from a given frame have the same error.
        self.assertEqual(self.fit.objective(x, y, 'paired'), base)
        rotated = self.fit.objective(x, y, 'rotated')
        self.assertAlmostEqual(rotated.item(), .1875)
        rotated.backward()
        self.assertTrue(t.equal(x.grad, t.tensor([-.25, -.25, .375, .375])))
        with self.assertRaises(ValueError):
            self.fit.objective(x, y, 'other')

    def test_one_vote_per_family_and_no_command_response(self):
        t = self.torch
        y = t.tensor([1., 3., 3., 1.]).reshape(4, 1, 1)
        shape = t.arange(1., 10.).reshape(1, 3, 3)
        readings = self.score.measurements((y*0+2)*shape, t.zeros_like(y*shape), y*shape)
        t.testing.assert_close(readings['magnitude'], t.ones(2))
        t.testing.assert_close(readings['gain'], t.zeros(2))
        t.testing.assert_close(readings['density'], t.full((2,), 2/3))
        t.testing.assert_close(readings['response'], t.full((2,), .2))

    def test_arms_differ_only_in_the_selected_loss_setting(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'study'
            self.prep.generate(root, False)
            project = root/'project'
            benchmark = json.loads((project/'benchmarks/test.json').read_bytes())
            self.assertEqual(len(benchmark['subjects']), 36)
            for seed in self.prep.FULL:
                commands = []
                for arm in self.prep.ARMS:
                    run = json.loads((project/f'recipes/{arm}-s{seed}.json').read_bytes())['run']
                    self.assertEqual(run['settings'].pop('arm'), arm)
                    self.assertEqual(run['settings']['seed'], seed)
                    self.assertNotIn('score_commands.py', run['sources'])
                    commands.append(run)
                self.assertEqual(commands[1:], commands[:-1])
