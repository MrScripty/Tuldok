"""Independent CPU oracles for the controlled transport study."""
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tuldok_log import checkpoints
from tuldok_project import store, v1

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/plume-world'


class PlumeWorld(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Choose CPU-only torch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Install torch+cpu and safetensors.') from exc
        import numpy as np
        import torch
        cls.torch, cls.np = torch, np
        previous = torch.get_num_threads(), torch.are_deterministic_algorithms_enabled(), torch.get_rng_state()
        cls.addClassCleanup(torch.set_num_threads, previous[0])
        cls.addClassCleanup(torch.use_deterministic_algorithms, previous[1])
        cls.addClassCleanup(torch.set_rng_state, previous[2])
        torch.set_num_threads(1)
        with patch.object(sys, 'path', [str(EXAMPLE), str(EXAMPLE / 'code'), *sys.path]), patch.dict(sys.modules):
            for name in ['prepare', 'simulate', 'transport', 'forecast_trace', 'forecast', 'verify', 'train', 'evaluate', 'stress',
                         'compare', 'diagnose', 'endpoint_error']:
                sys.modules.pop(name, None)
            import prepare
            import simulate
            import forecast
            import verify
            import compare
            import diagnose
            cls.diagnose = diagnose
            import stress
            import evaluate
            import transport
            import train
            cls.prep, cls.sim, cls.transport, cls.train, cls.evaluate = prepare, simulate, transport, train, evaluate
            cls.forecast, cls.verify = forecast, verify
            cls.stress = stress
            cls.compare = compare

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = self.prep.settings('quick')

    def test_two_requested_stops_preserve_the_uninterrupted_fit(self):
        from measured_stop_check import check_stops
        frames, actions = self.sim.simulate([1, 2])
        data = self.root / 'data.npz'
        self.np.savez(data, frames=frames, actions=actions)
        check_stops(self, data, self.cfg)

    def test_peak_error_uses_row_major_ties_and_the_control_ending_at_that_step(self):
        frames, actions = self.sim.simulate([33])
        reference = frames[0]
        velocities = actions[0]
        predicted = reference.copy()
        # Make both errors exact, including after converting stored FP32 to double.
        reference[:, 9, 1, 7] = reference[:, 9, 2, 3] = 0.5
        predicted[:, 9, 1, 7] = 0.25
        predicted[:, 9, 2, 3] = 0.75
        result = self.compare.scene_data(33, reference, [predicted], velocities)
        for branch in (0, 1):
            peak = result['peaks'][0][branch]
            self.assertEqual(peak[7][:2], [0, 0])
            self.assertEqual(peak[8], [7, 1, *velocities[branch, 8, 1, 7]])
        for bad in (velocities[::-1], velocities[:, 1:], velocities[..., ::-1]):
            with self.assertRaisesRegex(ValueError, 'commands'):
                self.compare.scene_data(33, reference, [predicted], bad)

    def test_endpoint_budget_preserves_cancellation_and_explicitly_marks_perfect_forecasts(self):
        torch, np = self.torch, self.np
        self.addCleanup(torch.set_rng_state, torch.get_rng_state())
        model = self.transport.Transport(8, False).eval()
        with torch.no_grad():
            model.net[-1].weight.zero_()
            model.net[-1].bias.copy_(torch.tensor([0., -1000., -1000., -1000., -1000.]))
        forecast = np.ones((1, 2, 49, 24, 24), dtype='f4')
        actions = np.zeros((1, 2, 48, 24, 24, 2), dtype='f4')
        truth = forecast.copy()
        truth[:, :, 1] = 2
        truth[:, 0, -1] = 0.5
        first, perfect = self.compare.endpoint_trace(model, truth, forecast, actions)[0]
        np.testing.assert_allclose(first['local'], [-2, 2] + [0]*45 + [1], atol=1e-10)
        self.assertEqual(first['routing'], [0]*48)
        self.assertEqual(first['residual'], [0]*48)
        self.assertIsNone(perfect)
        truth[:, 1, -1] = 0
        with self.assertRaisesRegex(ValueError, 'zero'):
            self.compare.endpoint_trace(model, truth, forecast, actions)

    def test_endpoint_budget_closes_both_rules_and_rejects_a_broken_history(self):
        torch, np = self.torch, self.np
        frames, actions = self.sim.simulate([33])
        self.addCleanup(torch.set_rng_state, torch.get_rng_state())
        torch.manual_seed(21)
        for scatter in (False, True):
            model = self.transport.Transport(8, scatter).eval()
            with torch.inference_mode():
                follow = model.rollout(torch.from_numpy(frames[0, :, 0]), torch.from_numpy(actions[0]))
            forecast = np.concatenate([frames[:, :, :1], follow.numpy()[None]], axis=2)
            rows = self.compare.endpoint_trace(model, frames, forecast, actions)
            for i, row in enumerate(rows[0]):
                target = frames[0, i, -1].astype('f8')
                expected = np.linalg.norm(forecast[0, i, -1] - target) / np.linalg.norm(target)
                self.assertAlmostEqual(sum(map(sum, row.values())), expected, places=9)
                self.assertEqual(row['routing'][0], 0)
            for k in (0, 21):
                broken = forecast.copy()
                broken[0, 1, k, 5, 6] += 0.1
                with self.assertRaisesRegex(ValueError, 'initial|replay'):
                    self.compare.endpoint_trace(model, frames, broken, actions)
            self.assertFalse(model.net._forward_hooks)

    def test_guidance_moves_the_forecast_without_resetting_it_at_the_fork(self):
        torch = self.torch
        self.addCleanup(torch.set_rng_state, torch.get_rng_state())
        model = self.transport.Transport(4, False)
        frames, actions = self.sim.simulate([33])
        x, commands = [torch.from_numpy(a).flatten(0, 1) for a in (frames, actions)]
        with torch.inference_mode():
            for parameter in model.parameters():
                parameter.zero_()
            free = model.rollout(x[:, 0], commands)
            forced, endpoints = self.diagnose.guided_routes(model, x, commands, free)
            self.assertEqual(set(endpoints), {'prefix', 'suffix', 'full'})
            for value in endpoints.values():
                self.assertTrue(torch.equal(value, free[:, -1]))
            self.assertFalse(torch.equal(forced[:, -1], free[:, -1]))
            self.assertFalse(model.net._forward_hooks)
            x[0, 8, 0, 0] = float('nan')
            with self.assertRaisesRegex(ValueError, 'finite'):
                self.diagnose.guided_routes(model, x, commands, free)

    def test_guidance_sees_the_previous_density_only_in_the_chosen_window(self):
        torch = self.torch
        self.addCleanup(torch.set_rng_state, torch.get_rng_state())
        model = self.transport.Transport(4, False)
        frames, actions = self.sim.simulate([33])
        x, commands = [torch.from_numpy(a).flatten(0, 1) for a in (frames, actions)]
        with torch.inference_mode():
            for parameter in model.parameters():
                parameter.zero_()
            for layer in (0, 2, 4):
                model.net[layer].weight[0, 0] = 3
            free = model.rollout(x[:, 0], commands)
            calls = []
            with model.net.register_forward_hook(lambda *_: calls.append(1)):
                _, endpoints = self.diagnose.guided_routes(model, x, commands, free)
            self.assertEqual(len(calls), 48 + 40)
            for k, affected in [(7, {'prefix', 'full'}), (8, {'suffix', 'full'}), (48, set())]:
                changed = x.clone()
                changed[:, k] += 1
                _, other = self.diagnose.guided_routes(model, changed, commands, free)
                self.assertEqual({name for name in endpoints if not torch.equal(endpoints[name], other[name])},
                                 affected)
            self.assertFalse(model.net._forward_hooks)

    def test_equal_windows_guide_only_previous_densities_and_share_prefixes(self):
        torch = self.torch
        self.addCleanup(torch.set_rng_state, torch.get_rng_state())
        model = self.transport.Transport(4, False)
        frames, actions = self.sim.simulate([33])
        x, commands = [torch.from_numpy(a).flatten(0, 1) for a in (frames, actions)]
        with torch.inference_mode():
            for parameter in model.parameters():
                parameter.zero_()
            free = model.rollout(x[:, 0], commands)
            _, fixed = self.diagnose.guided_routes(model, x, commands, free, windows=True)
            for endpoint in fixed.values():
                self.assertTrue(torch.equal(endpoint, free[:, -1]))
            for layer in (0, 2, 4):
                model.net[layer].weight[0, 0] = 3
            free = model.rollout(x[:, 0], commands)
            calls = []
            with model.net.register_forward_hook(lambda *_: calls.append(1)):
                teacher, result = self.diagnose.guided_routes(model, x, commands, free, windows=True)
            self.assertEqual(len(calls), 48 + 40 + 32 + 24 + 16 + 8)
            original, whole = self.diagnose.guided_routes(model, x, commands, free)
            self.assertTrue(torch.equal(original, teacher))
            for name in whole:
                self.assertTrue(torch.equal(result[name], whole[name]))
            windows = ['1-8', '9-16', '17-24', '25-32', '33-40', '41-48']
            self.assertEqual(set(result) - set(whole), set(windows))
            self.assertTrue(torch.equal(result['1-8'], result['prefix']))
            for k in [7, 8, 15, 16, 23, 24, 31, 32, 39, 40, 47, 48]:
                changed = x.clone()
                changed[:, k] += 1
                _, other = self.diagnose.guided_routes(model, changed, commands, free, windows=True)
                affected = [name for name in windows if not torch.equal(result[name], other[name])]
                self.assertEqual(affected, windows[k // 8:k // 8 + 1])
            self.assertFalse(model.net._forward_hooks)

            _, summary, _ = self.diagnose.score(model, frames, actions, windows=True)
            self.assertEqual(set(summary['routing']), {'free', *result})
            for name in windows:
                self.assertEqual(summary['routing'][name].shape, (1, 2))

    def test_guidance_report_pairs_commands_and_omits_whole_families(self):
        np = self.np
        scores = dict(from_step=6, to_step=10, seed=7, torch='test', inference='CPU FP32',
                      data_run='data', data_digest='digest', endpoint_change=0.5,
                      checkpoints=[dict(step=k, run='r', commit='c', checkpoint=str(k)) for k in (4, 6, 8, 10)])
        late = dict(free=np.array([[1., 3.], [-1., -1.]]), prefix=np.full((2, 2), 0.25),
                    suffix=np.zeros((2, 2)), full=np.array([[2., 0.], [0., 0.]]))
        early = {name: np.ones((2, 2)) for name in late}
        endpoints = {6: early, 10: {name: early[name] + change for name, change in late.items()}}
        report = self.diagnose.routing_report([33, 50], endpoints, scores)
        self.assertEqual([r['step'] for r in report['checkpoints']], [6, 10])
        self.assertEqual(report['feedback_effect'], 0)
        self.assertEqual(report['interaction'], 0.75)
        self.assertEqual(report['mean_endpoint'][6]['full'], 1)
        self.assertEqual(report['mean_endpoint'][10]['full'], 1.5)
        self.assertEqual(report['families']['33']['feedback_effect'], 1)
        self.assertEqual(report['families']['33']['without_family'], -1)
        self.assertEqual(report['families']['50']['without_family'], 1)
        with self.assertRaisesRegex(ValueError, 'disagree'):
            self.diagnose.routing_report([33, 50], endpoints, dict(scores, endpoint_change=0))
        with self.assertRaisesRegex(ValueError, 'distinct'):
            self.diagnose.routing_report([33, 33], endpoints, scores)

        self.assertNotIn('fork_contrast', report)
        for values in endpoints.values():
            for start in range(1, 49, 8):
                values[f'{start}-{start + 7}'] = values['prefix'].copy()
        # Two family contrasts of +0.5 and -0.25. Omitting one reverses the mean.
        endpoints[10]['9-16'] = np.array([[0.25, 1.25], [1.25, 1.75]])
        contrast = self.diagnose.routing_report([33, 50], endpoints, scores)['fork_contrast']
        self.assertEqual(contrast['mean'], 0.125)
        self.assertEqual(contrast['by_command'], [0.5, -0.25])
        self.assertEqual(contrast['by_family'], {'33': 0.5, '50': -0.25})
        self.assertEqual(contrast['without_family'], {'33': -0.25, '50': 0.5})
        self.assertFalse(contrast['stable'])
        endpoints[10]['9-16'] = np.ones((2, 2))
        contrast = self.diagnose.routing_report([33, 50], endpoints, scores)['fork_contrast']
        self.assertTrue(contrast['stable'])
        self.assertEqual(contrast['positive'], 2)

    def test_mass_budget_tracks_all_periodic_sources_in_both_rules(self):
        torch, np = self.torch, self.np
        density = torch.arange(1, 13, dtype=torch.float32).reshape(1, 3, 4)
        weights = torch.eye(5)[torch.arange(12).reshape(1, 3, 4) % 5]
        # Debit each source once, then explicitly visit each destination.
        expected = -density.numpy().copy()
        for y in range(3):
            for x in range(4):
                dx, dy = [(0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)][(4*y+x) % 5]
                src = (0, (y+dy) % 3, (x+dx) % 4)
                expected[src] += density.numpy()[src]
        np.testing.assert_array_equal(self.compare.source_balance(density, weights, False), expected)
        np.testing.assert_array_equal(self.compare.source_balance(density, weights, True), 0)

    def test_mass_trace_replays_the_actual_previous_forecast_and_refuses_mismatches(self):
        torch, np = self.torch, self.np
        frames, actions = self.sim.simulate([33])
        self.addCleanup(torch.set_rng_state, torch.get_rng_state())
        torch.manual_seed(22)
        for scatter in (False, True):
            model = self.transport.Transport(8, scatter).eval()
            previous = torch.from_numpy(frames[0, :, 0])
            with torch.inference_mode():
                follow = model.rollout(previous, torch.from_numpy(actions[0]))
            forecast = np.concatenate([frames[:, :, :1], follow.numpy()[None]], axis=2)
            before = len(model.net._forward_hooks)
            balance = self.compare.mass_trace(model, forecast, actions)
            self.assertEqual(balance.shape, (1, 2, 48, 24, 24))
            if scatter:
                self.assertLess(abs(balance).max(), 1e-6)
            else:
                self.assertTrue(np.any(balance != 0))
            np.testing.assert_allclose(balance.sum((-2, -1), dtype='f8'),
                                       np.diff(forecast.sum((-2, -1), dtype='f8'), axis=2), atol=1e-5)
            with self.assertRaisesRegex(ValueError, 'replay'):
                self.compare.mass_trace(model, forecast, np.roll(actions, 1, axis=2))
            broken = forecast.copy()
            broken[0, 0, 8, 3, 7] += 0.1
            with self.assertRaisesRegex(ValueError, 'replay'):
                self.compare.mass_trace(model, broken, actions)
            with self.assertRaisesRegex(ValueError, 'positive'):
                self.compare.mass_trace(model, np.zeros_like(forecast), actions)
            self.assertEqual(len(model.net._forward_hooks), before)

    def test_cuda_study_uses_the_build_and_pins_the_distribution_version(self):
        destination = self.root / 'gpu'
        version = metadata.version
        with patch.object(metadata, 'version', lambda name: '2.10.0' if name == 'torch' else version(name)), \
                patch.object(self.torch.version, 'cuda', '12.8'), \
                patch.object(self.torch.cuda, 'is_available', side_effect=AssertionError):
            self.prep.prepare(destination, 'study')
        environment = json.loads((destination / 'project/environments/python.json').read_bytes())
        self.assertEqual(environment['packages']['torch'], '2.10.0')
        self.assertEqual(environment['device'], 'cuda')
        with patch.object(metadata, 'version', return_value='2.10.0+cu128'), self.assertRaisesRegex(ValueError, 'CUDA'):
            self.prep.prepare(self.root / 'invalid-build', 'study')
        self.assertFalse((self.root / 'invalid-build').exists())

    def test_capacity_uses_full_shape_and_bounds_only_the_training_command(self):
        destination = self.root / 'capacity'
        with patch.object(self.torch.version, 'cuda', '12.8'), \
                patch.object(self.torch.cuda, 'is_available', side_effect=AssertionError):
            self.prep.prepare(destination, 'capacity')
        run = json.loads((destination / 'project/recipes/transport.json').read_bytes())['run']
        self.assertEqual(run['settings'], dict(self.prep.settings('study'), steps=126, save_every=64))
        self.assertEqual(run['resources']['wall_hours'] * 3600, 30)
        self.assertTrue(run['resources']['gpu'])
        self.assertEqual(run['env']['CUBLAS_WORKSPACE_CONFIG'], ':4096:8')
        self.assertEqual(json.loads((destination / 'design.json').read_bytes())['ceiling_flops'],
                         str(128 * self.transport.cost(run['settings'])))
        self.assertEqual(self.prep.settings('study')['steps'], 4998)

    def test_interrupted_trace_uses_only_each_retained_prefix(self):
        first, last = self.root / 'first', self.root / 'last'
        for path, steps in [(first, [1, 2, 3]), (last, [3, 4])]:
            path.mkdir()
            (path / 'trace.jsonl').write_bytes(b''.join(json.dumps(dict(step=s)).encode()+b'\n' for s in steps))
        with (first / 'trace.jsonl').open('ab') as stream:
            stream.write(b'{"step":')
        expected = b''.join(json.dumps(dict(step=s)).encode()+b'\n' for s in range(1, 5))
        self.assertEqual(self.verify.training_trace([(first, 2), (last, 2)]), (4, hashlib.sha256(expected).hexdigest()))
        for counts in [(3, 2), (2, 1), (2, 3)]:
            with self.assertRaises(ValueError):
                self.verify.training_trace([(first, counts[0]), (last, counts[1])])

    def test_overlap_checks_only_complete_repeated_updates_after_the_selected_checkpoint(self):
        for name in ['parent', 'child']:
            (self.root / name / 'output').mkdir(parents=True)
        parent, child = [self.root / name / 'output/trace.jsonl' for name in ['parent', 'child']]

        def row(step, **changes):
            record = dict(step=step, loss=0.25, grad=0.5, lr=0.001, batch='a'*64)
            return json.dumps({**record, **changes}).encode() + b'\n'

        parent.write_bytes(row(6) + row(7) + row(8) + row(9) + b'{"step":')
        child.write_bytes(row(8) + row(9) + row(10))
        check = self.verify.trace_overlap
        self.assertEqual(check(parent, child, 5, 7), 2)
        child.write_bytes(row(8) + b'{"step":')
        self.assertEqual(check(parent, child, 5, 7), 1)
        for changes in [dict(batch='c'*64), dict(loss=1), dict(grad=0), dict(lr=0)]:
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, 'update 9'):
                child.write_bytes(row(8) + row(9, **changes))
                check(parent, child, 5, 7)
        for contents in [b'', row(9), row(True), row(8) + row(10), b'{"step": 8}\n']:
            with self.subTest(contents=contents), self.assertRaises(ValueError):
                child.write_bytes(contents)
                check(parent, child, 5, 7)
        child.write_bytes(row(10))
        with self.assertRaisesRegex(ValueError, 'No complete'):
            check(parent, child, 5, 9)

    def test_uninterrupted_trace_requires_all_counted_updates(self):
        trace = self.root / 'trace.jsonl'
        fit = dict(window=dict(steps=2, training=dict(warmup_steps=2)))
        for steps in [[], [1, 2, 3], [True, 2, 3, 4], [1, 2, 3, 4, 5]]:
            with self.subTest(steps=steps), self.assertRaises(ValueError):
                trace.write_bytes(b''.join(json.dumps(dict(step=i)).encode()+b'\n' for i in steps))
                self.verify.training_trace(self.verify.trace_segments(None, fit, self.root))

    def test_gather_floor_uses_periodic_neighbors_and_the_true_previous_density(self):
        np = self.np
        previous = np.zeros((1, 2, 2, 4, 4))
        previous[..., 0, 0] = 2
        truth = np.zeros_like(previous)
        truth[..., 0, -1] = 1  # west edge is reachable
        truth[..., -1, -1] = 1  # diagonal is not
        predicted = np.zeros_like(previous)
        bound, observed = self.diagnose.squared_errors(previous, truth, predicted)
        np.testing.assert_array_equal(bound, [4])
        np.testing.assert_array_equal(observed, [8])
        predicted[..., 0, 0] = 2.01
        with self.assertRaisesRegex(ValueError, 'convex'):
            self.diagnose.squared_errors(previous, truth, predicted)

    def test_gather_endpoint_correction_uses_initial_mass_without_target_access(self):
        np = self.np
        initial = np.array([[[1., 2.], [3., 4.]]])
        fix = self.diagnose.adjust_mass
        np.testing.assert_array_equal(fix(initial, 0.25 * initial), initial)
        shifted = np.roll(initial, 1, axis=-1)
        np.testing.assert_array_equal(fix(initial, shifted), shifted)
        for bad in (initial * 0, initial * np.nan):
            with self.assertRaises(ValueError):
                fix(initial, bad)

    def test_diagnosis_follows_the_verified_parent_and_refuses_unrelated_or_damaged_saves(self):
        source = self.root / 'train.npz'
        frames, actions = self.sim.simulate([1, 2])
        self.np.savez(source, frames=frames, actions=actions)
        fit = self.train.Fit(source, self.cfg)
        rows = []
        item = None
        for run in ('parent', 'child'):
            directory = self.root / run
            output = directory / 'output'
            output.mkdir(parents=True)
            row = dict(id=run, reference='recipes/plume-gather-s17', commit='a'*40, scratch=False,
                       state='cancelled', directory=str(directory))
            if item:
                row['continuation'] = dict(run='parent', step=item.step, identity=item.identity)
            rows.append(row)
            with patch.dict(os.environ, TULDOK_RUN_ID=run):
                for _ in range(2):
                    fit.update(None)
                    item = checkpoints.publish(output, fit.step, fit.write, compatibility=fit.key, parent=item)
        chain = list(self.diagnose.trajectory(*rows))
        self.assertEqual([save.step for _, save, _ in chain], [1, 2, 3, 4])
        model = self.diagnose.restore(output, item, fit.key, self.cfg['width'])
        for actual, expected in zip(model.parameters(), fit.model.parameters(), strict=True):
            self.assertTrue(self.torch.equal(actual, expected))
        _, summary, predictions = self.diagnose.score(model, frames, actions)
        self.assertEqual(predictions.shape, frames.shape)
        self.assertGreater(summary['pooled_bound_fraction'], 0)
        with self.assertRaises(ValueError):
            self.diagnose.restore(output, item, 'another-trainer', self.cfg['width'])
        with patch.dict(rows[1]['continuation'], identity='0'*64), self.assertRaisesRegex(ValueError, 'parent'):
            list(self.diagnose.trajectory(*rows))
        state = output / 'checkpoints-v1' / 'step-4' / 'state'
        raw = state.read_bytes()
        state.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
        with self.assertRaisesRegex(ValueError, 'verified'):
            list(self.diagnose.trajectory(*rows))

    def test_family_boundaries_and_fork(self):
        np = self.np
        ids = np.array([2, 5])
        frames, actions = self.sim.simulate(ids)
        seen = {}
        self.sim.check(ids, frames, actions, seen)
        self.assertEqual(set(seen), {2, 5})
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            self.sim.check(ids+10, frames, actions, seen)
        frames[1, 1, 8, 0, 0] += 1
        with self.assertRaisesRegex(ValueError, 'branching'):
            self.sim.check(ids, frames, actions, {})

    def test_periodic_single_cell_transport(self):
        np = self.np
        x = np.zeros((24, 24))
        x[0, -1] = 1
        a = np.zeros((24, 24, 2))
        a[0, -1] = [0.3, -0.2]
        expected = np.zeros_like(x)
        expected[0, -1] = 1-0.5-4*0.03
        expected[0, 0], expected[-1, -1] = 0.33, 0.23
        expected[1, -1] = expected[0, -2] = 0.03
        np.testing.assert_allclose(self.sim.step(x, a), expected, atol=1e-14, rtol=0)
        result = self.stress.upwind(x[None], a[None, None])
        np.testing.assert_allclose(result[0, 0], expected, atol=1e-14, rtol=0)

    def test_conservation_convexity_and_causal_commands(self):
        torch = self.torch
        torch.manual_seed(53)
        state = torch.rand(3, 24, 24)
        actions = torch.rand(3, 8, 24, 24, 2)*0.6-0.3
        other = actions.clone()
        other[:, 5:] *= -1
        for scatter in [False, True]:
            model = self.transport.Transport(16, scatter)
            y = model.rollout(state, actions)
            z = model.rollout(state, other)
            self.assertTrue(torch.equal(y[:, :5], z[:, :5]))
            self.assertFalse(torch.equal(y[:, 5:], z[:, 5:]))
            self.assertTrue((y >= 0).all())
            if scatter:
                mass = state.double().sum((1, 2))[:, None].expand(-1, 8)
                torch.testing.assert_close(y.double().sum((2, 3)), mass, atol=0, rtol=1e-6)
            else:
                self.assertLessEqual(y.max(), state.max())
                self.assertGreaterEqual(y.min(), state.min())

    def test_dense_flops_for_unrolled_updates(self):
        torch = self.torch
        from torch.utils.flop_counter import FlopCounterMode
        for profile in ['quick', 'pilot']:
            cfg = self.prep.settings(profile)
            b, h = cfg['batch'], cfg['horizon']
            for scatter in [True, False]:
                model = self.transport.Transport(cfg['width'], scatter)
                with FlopCounterMode(display=False) as mode:
                    model.rollout(torch.rand(b, 24, 24), torch.rand(b, h, 24, 24, 2)).sum().backward()
                ops = mode.get_flop_counts()['Global']
                self.assertEqual(ops[torch.ops.aten.mm] + ops[torch.ops.aten.addmm], self.transport.cost(cfg))

    def test_forecast_trace_matches_each_observed_prefix(self):
        np = self.np
        frames, _ = self.sim.simulate(np.array([2, 5]))
        actual = np.roll(frames[:, :, 1:], 1, axis=-1)
        teacher = frames[:, :, 1:] * 0.9
        scores, curves = self.evaluate.measure(frames, actual, teacher)
        rows = self.evaluate.predictions(['a', 'b'], frames, actual, scores, curves)
        self.assertEqual(len(rows), 96)
        for case, index in [('a', 0), ('b', 1)]:
            panel = [row for row in rows if row['case'] == case]
            self.assertEqual([row['step'] for row in panel], list(range(1, 49)))
            for row in panel[:8]:
                self.assertNotIn('response', row)
            for step in [9, 16, 48]:
                prefix, _ = self.evaluate.measure(frames[:, :, :step+1], actual[:, :, :step], teacher[:, :, :step])
                for metric, vector in prefix.items():
                    self.assertAlmostEqual(panel[step-1][metric], vector[index], places=12)
            for metric, vector in scores.items():
                self.assertEqual(panel[-1][metric], vector[index])

    def test_known_error_and_undefined_response(self):
        np = self.np
        truth = np.ones((1, 2, 3, 2, 2))
        truth[0, 1, -1] *= 2
        actual = np.ones_like(truth[:, :, 1:])
        scores, curves = self.evaluate.measure(truth, actual, truth[:, :, 1:])
        self.assertEqual(scores['response'][0], 1)
        self.assertEqual(scores['endpoint'][0], 0.25)
        self.assertEqual(scores['average'][0], 0.125)
        self.assertEqual(curves['one_step'].max(), 0)
        self.assertEqual(curves['mass'].max(), 0)
        with self.assertRaisesRegex(ValueError, 'zero reference'):
            self.evaluate.measure(np.ones_like(truth), actual, actual)

    def test_replay_rejects_reuse_and_mutated_evidence(self):
        def report(prefix):
            stages = {key: {'a': dict(run=prefix + key, identity='abc', cases={'case': 1})}
                      for key in ['training', 'validation', 'test']}
            return dict(matrix='test', **stages)

        a, b = report('a'), report('b')
        self.verify.replay(a, b)
        with self.assertRaisesRegex(ValueError, 'fresh'):
            self.verify.replay(a, a)
        b['test']['a']['cases']['case'] = 2
        with self.assertRaisesRegex(ValueError, 'changed cases'):
            self.verify.replay(a, b)

    def test_budget_separates_measured_logs_and_two_live_states(self):
        frames, actions = self.sim.simulate([1, 2])
        data = self.root / 'data.npz'
        self.np.savez(data, frames=frames, actions=actions)
        out = self.root / 'training'
        self.train.train(data, dict(self.cfg, steps=14, save_every=4), out)
        report = json.loads((out / 'fit.json').read_bytes())
        window = report['window']
        self.assertEqual(window['format'], 'tuldok_work_v5')
        phase = window['phases']['checkpoint']
        self.assertEqual((phase['offset'], phase['count'], phase['keep_last']), (2, 3, 2))
        self.assertEqual([s['update'] for s in report['snapshots']], [4, 8, 12])
        states = list((out / 'checkpoints-v1').glob('step-*/state'))
        self.assertEqual({p.parent.name for p in states}, {'step-8', 'step-12'})
        self.assertEqual(phase['retained_bytes'], sum(p.stat().st_size for p in states))
        logs = [out / 'trace.jsonl', out / 'training/metrics.jsonl']
        self.assertEqual(window['step_output_bytes'],
                         sum(len(line) for path in logs for line in path.read_bytes().splitlines(True)[2:]))
        self.assertGreater(phase['elapsed_ns'], 0)

    def test_recovery_and_novel_command_inference(self):
        cfg = dict(self.cfg, scatter=True)
        frames, actions = self.sim.simulate([1, 2])
        data = self.root / 'data.npz'
        self.np.savez(data, frames=frames, actions=actions)
        parent, resumed, control = [self.root / d for d in ('parent', 'resumed', 'control')]
        update = self.train.Fit.update

        def interrupted(fit, measurement):
            if fit.step == 10:
                raise RuntimeError('injected interruption')
            return update(fit, measurement)

        with patch.object(self.train.Fit, 'update', interrupted), self.assertRaisesRegex(RuntimeError, 'injected'):
            self.train.train(data, cfg, parent)
        item = checkpoints.inspect_checkpoint(parent, 8)
        selection = parent, 8, item.identity
        with self.assertRaisesRegex(checkpoints.CheckpointError, 'Incompatible'):
            self.train.train(data, dict(cfg, scatter=False), self.root / 'changed', resume=selection)
        self.train.train(data, cfg, resumed, resume=selection)
        self.train.train(data, cfg, control)
        child_window = json.loads((resumed / 'fit.json').read_bytes())['window']
        self.assertEqual(child_window['phases']['checkpoint']['count'], 0)
        self.assertEqual(child_window['phases']['checkpoint']['offset'], 0)
        self.assertEqual(child_window['step_output_bytes'], sum((resumed / path).stat().st_size
                         for path in ('trace.jsonl', 'training/metrics.jsonl')))
        self.assertEqual(item.window['format'], 'tuldok_work_v4')
        self.assertEqual(json.loads((resumed / 'continuation.json').read_bytes())['parent_checkpoint'], item.identity)
        expected = (control / 'trace.jsonl').read_bytes().splitlines()
        self.assertEqual(len(expected), 16)
        self.assertEqual((parent / 'trace.jsonl').read_bytes().splitlines(), expected[:10])
        child = (resumed / 'trace.jsonl').read_bytes().splitlines()
        self.assertEqual(child, expected[8:])
        self.assertEqual((parent / 'trace.jsonl').read_bytes().splitlines()[:8] + child, expected)
        self.assertEqual(self.verify.fit_identity(control), self.verify.fit_identity(resumed, [(parent, 8), (resumed, 8)]))
        initial = frames[0, 0, 0]
        commands = actions[0, 0, ::-1].copy()
        weights = resumed / 'model.safetensors'
        y = self.forecast.forecast(weights, initial, commands)
        self.assertEqual(y.shape, (48, 24, 24))
        self.np.testing.assert_allclose(y.sum((1, 2)), initial.sum(), rtol=1e-6)
        with self.assertRaisesRegex(ValueError, 'velocity'):
            self.forecast.forecast(weights, initial, commands+2)

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Use a disposable PostgreSQL cluster.')
    def test_managed_quick_matches_direct_and_reuses_all_fits(self):
        from paired_case_check import check_paired_cases
        from test_tuldok_project_builds import GIT, _writable

        root, project = self.root / 'study', self.root / 'study/project'
        home = self.root / 'products'
        self.addCleanup(_writable, home)
        environment = dict(TULDOK_PROJECT_HOME=str(home), TULDOK_SETTINGS=str(self.root / 'settings.json'),
                           CUDA_VISIBLE_DEVICES='', PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(EXAMPLE.parents[1]))
        variables = patch.dict(os.environ, environment)
        variables.start()
        self.addCleanup(variables.stop)

        def command(*argv):
            result = subprocess.run(argv, capture_output=True, text=True, timeout=180)
            self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])
            return result.stdout

        def commit(subject):
            command(*GIT, '-C', root, 'add', 'project', 'design.json', 'code')
            command(*GIT, '-C', root, 'commit', '-qm', subject)

        def cli(action, *args):
            return command(sys.executable, '-m', 'tuldok_project', action, project, *args)

        command(sys.executable, EXAMPLE / 'prepare.py', root)
        self.addCleanup(store.drop_project, json.loads((project / 'tuldok.json').read_bytes())['id'])
        command(*GIT, '-C', root, 'init', '-q')
        commit('Pin study.')
        cli('connect', 'python', sys.executable)
        design = json.loads((root / 'design.json').read_bytes())
        preview = v1.matrix(project, design)
        v1.matrix(project, design, save=preview['review'])
        commit('Pair the seeds.')
        direct = self.root / 'direct'
        command(sys.executable, EXAMPLE / 'direct.py', root, direct)
        for stage, builds in [('validation', 6), ('final', 1)]:
            if stage == 'final':
                cli('save')
                commit('Record validation.')
                choice = v1.matrix(project, design, finalist='scatter')
                v1.matrix(project, design, finalist='scatter', save=choice['review'])
                commit('Freeze the test pair.')
            target = 'benchmarks/plume-' + stage
            plan = json.loads(cli('plan', target, '--json'))
            self.assertEqual((plan['counts']['build'], plan['gpu_steps']), (builds, 0))
            cli('build', target, '--yes')
            self.assertEqual(json.loads(cli('plan', target, '--json'))['counts']['build'], 0)
            check_paired_cases(self, cli, design, target)
        raw = command(sys.executable, EXAMPLE / 'verify.py', root, '--direct', direct / 'fit')
        report = json.loads(raw)

        self.assertEqual(report['matched_direct'], 'plume-gather-s17')
        for split in ('validation', 'test'):
            self.assertEqual(len(report[split]), 4)
            for row in report[split].values():
                self.assertEqual(len(row['cases']), 12)
                self.assertLessEqual(row['maximum_score_error'], 1e-6)
        export = self.root / 'paired.html'
        command(sys.executable, EXAMPLE / 'compare.py', root, export)
        payload, _ = json.JSONDecoder().raw_decode(export.read_text().split('const data = ', 1)[1])
        scenes = {scene['id']: scene for scene in payload['scenes']}
        self.assertTrue(all('balances' not in scene for scene in scenes.values()))
        traced = self.root / 'traced.html'
        command(sys.executable, EXAMPLE / 'compare.py', root, traced, '--mass-budget', '--error-budget', '--scene', '33')
        updated, _ = json.JSONDecoder().raw_decode(traced.read_text().split('const data = ', 1)[1])
        self.assertEqual(updated['runs'], payload['runs'])
        only, = updated['scenes']
        balances = only.pop('balances')
        contributions = only.pop('contributions')
        self.assertEqual(len(contributions), 2)
        for pair in contributions:
            self.assertEqual(len(pair), 2)
            for row in pair:
                self.assertEqual(set(row), {'local', 'routing', 'residual'})
                self.assertEqual(len(row['local']), 48)
        self.assertEqual(only, scenes[33])
        self.assertEqual(len(balances), 2)
        expected = json.loads(command(sys.executable, EXAMPLE / 'check_drift.py', root, '--seed', '17'))
        self.assertEqual(len(expected), 48)
        for row in expected:
            index = ['gather', 'scatter'].index(row['rule'])
            self.assertEqual(payload['runs'][row['rule']]['evaluation'], report['test'][f"plume-{row['rule']}-s17"]['run'])
            peaks = scenes[row['scene']]['peaks'][index][row['branch']]
            self.assertEqual(peaks, [[x, y, u, v] for x, y, _, u, v in row['samples']])
