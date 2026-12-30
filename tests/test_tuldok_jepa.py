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
        # Keep the public error class shared with lazy recipe imports after restoring sys.modules.
        from tuldok_project import v1  # noqa: F401
        cls.torch = torch
        cls.addClassCleanup(torch.set_rng_state, torch.get_rng_state())
        cls.addClassCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        with patch.object(sys, 'path', [str(EXAMPLE), str(EXAMPLE.parent / 'plume-world/code'), *sys.path]), patch.dict(sys.modules):
            for name in ('prepare', 'simulate', 'jepa', 'forecast_trace', 'evaluate', 'fit_readouts', 'readout_data',
                         'score_readouts', 'verify', 'prepare_readouts', 'verify_readouts', 'verify_crossed'):
                sys.modules.pop(name, None)
            import evaluate
            import jepa
            import prepare
            import simulate
            import fit_readouts
            import prepare_readouts
            import readout_data
            import score_readouts
            import verify_readouts
            import verify_crossed
            cls.crossed = verify_crossed
            cls.fitting, cls.replication, cls.data = fit_readouts, prepare_readouts, readout_data
            cls.scoring, cls.checker = score_readouts, verify_readouts
            cls.prep, cls.evaluation, cls.study, cls.sim = prepare, evaluate, jepa, simulate

    def test_design_follows_final_controls_without_training_dependencies(self):
        from importlib import import_module
        from tuldok_project.check import check_folder

        prepare = self.replication.prepare
        generators = {
            'replication': (prepare, 2),
            'width': (lambda root, quick: prepare(root, quick, training_width=True), 4),
            'crossed': (lambda root, quick: prepare(root, quick, crossed_seeds=True), 8),
        }
        paths = [str(EXAMPLE), str(EXAMPLE.parent/'plume-world/code'), *sys.path]
        with patch.object(sys, 'path', paths), patch.dict(sys.modules):
            sys.modules['prepare_readouts'] = self.replication
            teacher = import_module('prepare_teacher')
            generators['teacher'] = (lambda root, quick: teacher.prepare(root, 'six', quick), 4)
            for study, size in [('material', 8), ('scale', 2), ('constraints', 2),
                                ('commands', 3), ('head', 4), ('update', 16)]:
                generators[study] = (import_module('prepare_' + study).generate, size)
        for name, (generate, size) in generators.items():
            with self.subTest(study=name), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)/name
                generate(root, True)
                project = root/'project'
                self.assertEqual([p for p in check_folder(project).problems if p.severity == 'error'], [])
                groups = json.loads((project/'tuldok.json').read_bytes())['groups']
                self.assertEqual(len(groups), 2)
                recipes = {'recipes/'+p.stem: json.loads(p.read_bytes()) for p in (project/'recipes').glob('*.json')}
                for group in groups:
                    members = {k: v for k, v in recipes.items() if v['group'] == group['id']}
                    self.assertEqual(len(members), size)
                    labels = {doc['labels']['short'] for doc in members.values()}
                    self.assertEqual(len(labels), size)
                    self.assertLessEqual(max(map(len, labels)), 16)
                    self.assertEqual(len({doc['run']['settings']['seed'] for doc in members.values()}), 1)
                    self.assertEqual(sum('derived_from' not in doc for doc in members.values()), 1)
                    for ref, doc in members.items():
                        self.assertEqual({i['from'] for i in doc['run']['inputs'].values()}, {'datasets/plumes'})
                        seen = set()
                        while 'derived_from' in doc:
                            self.assertNotIn(ref, seen)
                            seen.add(ref)
                            ref = doc['derived_from']
                            self.assertIn(ref, [c['recipe'] for c in doc['compared_with']])
                            doc = members[ref]
                if name == 'teacher':
                    for arm in ('center', 'radial', 'direct'):
                        self.assertEqual(recipes[f'recipes/{arm}-s307']['derived_from'], 'recipes/jepa-s307')
                if name == 'replication':
                    self.assertEqual(recipes['recipes/jepa-s307']['derived_from'], 'recipes/direct-s307')
                if name == 'crossed':
                    self.assertEqual(recipes['recipes/jepa-s311-w307-reverse']['derived_from'],
                                     'recipes/direct-s311-w307-reverse')
                if name == 'update':
                    variant = recipes['recipes/b311-s307-w307-m307-h307']
                    self.assertEqual(variant['derived_from'], 'recipes/b311-s307-w307-m307-h311')
                    self.assertEqual(len(variant['compared_with']), 4)

    def test_teacher_projection_reads_only_the_requested_spatial_information(self):
        torch = self.torch
        torch.manual_seed(317)
        model = self.study.JEPA(8).double().eval()
        state = {k: v.clone() for k, v in model.state_dict().items()}
        frame = torch.randn(2, 7, 7, dtype=torch.double)
        constant = torch.ones_like(frame)
        axes = (-2, -1)
        # Independent construction by averaging four rotated patch responses.
        first, activation, last = model.target
        radial = sum(first(frame.rot90(k, axes)[:, None]).rot90(-k, axes) for k in range(4)) / 4
        point = first.bias[None, :, None, None] + frame[:, None] * first.weight.sum((2, 3))[None, :, :, None]
        for view, hidden in [('radial', radial), ('center', point)]:
            actual = model.encode_target(frame, view)
            torch.testing.assert_close(actual, self.study.normalize(last(activation(hidden))))
            torch.testing.assert_close(actual.rot90(1, axes), model.encode_target(frame.rot90(1, axes), view))
            torch.testing.assert_close(model.encode_target(constant, view), model.encode_target(constant))
        changed = frame.clone()
        changed[:, 0, 0] += 10
        for view in ('center', 'radial'):
            delta = model.encode_target(changed, view) - model.encode_target(frame, view)
            self.assertEqual(delta[..., -1, -1].abs().max().item() == 0, view == 'center')
        with self.assertRaises(ValueError):
            model.encode_target(frame, 'unknown')
        for key, value in model.state_dict().items():
            self.assertTrue(torch.equal(value, state[key]))

    def test_design_refuses_an_incomplete_grid_before_annotating(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/'study'
            self.replication.templates(root, True)
            project = root/'project'
            (project/'recipes/direct-s311.json').unlink()
            with self.assertRaisesRegex(ValueError, 'Missing objective control'):
                self.replication.record_design(project, lambda seed: dict(objective='direct'), '{objective}')
            self.assertNotIn('groups', json.loads((project/'tuldok.json').read_bytes()))
            self.assertNotIn('derived_from', json.loads((project/'recipes/jepa-s307.json').read_bytes()))

    def test_readout_study_pairs_compute_and_separates_test_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/'readouts'
            self.replication.prepare(root, False)
            recipes = sorted((root/'project/recipes').glob('*.json'))
            self.assertEqual(len(recipes), 24)
            totals, seeds = set(), set()
            for recipe in recipes:
                cmd = json.loads(recipe.read_bytes())['run']
                self.assertEqual({s['output'] for s in cmd['inputs'].values()}, {'train', 'validation'})
                self.assertNotIn('score_readouts.py', cmd['sources'])
                cfg = cmd['settings']
                totals.add((cfg['steps'] + self.study.WARMUP)*self.study.cost(cfg))
                seeds.add((cfg['objective'], cfg['seed']))
            self.assertEqual(totals, {687*205848576})
            self.assertEqual(seeds, {(a, s) for a in ('jepa', 'direct') for s in self.replication.SEEDS})

    def test_crossed_order_keeps_each_batch_and_direct_only_tail(self):
        cfg = dict(seed=233, stream=227, batch=8, order='original', paired_steps=687, steps=696)
        rng = self.torch.Generator().manual_seed(228)
        expected = [self.torch.randint(1728, (8,), generator=rng).tolist() for _ in range(698)]

        def batches(**changes):
            return [b.tolist() for b in self.study.sampled_batches(dict(cfg, **changes), 1728)]

        self.assertEqual(batches(), expected)
        self.assertEqual(batches(seed=227), expected)
        self.assertNotEqual(batches(stream=233), expected)
        reverse = batches(order='reverse')
        self.assertEqual(reverse, expected[:687][::-1] + expected[687:])
        self.assertEqual(reverse[:687], batches(order='reverse', steps=685))
        for invalid in (dict(order='typo'), dict(paired_steps=0), dict(paired_steps=699)):
            with self.assertRaises(ValueError):
                batches(**invalid)

    def test_crossed_effects_keep_the_other_factor_fixed_and_check_both_levels(self):
        counts = {(i, w, order): values[i][w] for order, values in
                  [('original', [[0, 5], [30, 34]]), ('reverse', [[30, 30], [60, 60]])]
                  for i in range(2) for w in range(2)}
        result = self.crossed.contrasts(counts, 0, 1)
        self.assertEqual(result['original']['initialization'], [30, 29])
        self.assertFalse(result['original']['initialization_pass'])
        self.assertTrue(result['reverse']['initialization_pass'])
        self.assertEqual(result['original']['stream'], [5, 4])
        self.assertEqual(result['original']['interaction'], -1)
        self.assertEqual(result['order'], [30, 25, 30, 26])
        self.assertTrue(result['large_order_change'])

    def test_experimental_cells_keep_the_replication_training_budget(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/'crossed'
            self.replication.prepare(root, False, crossed_seeds=True)
            recipes = sorted((root/'project/recipes').glob('*.json'))
            self.assertEqual(len(recipes), 16)
            cells = set()
            for recipe in recipes:
                run = json.loads(recipe.read_bytes())['run']
                self.assertEqual({s['output'] for s in run['inputs'].values()}, {'train', 'validation'})
                cfg = run['settings']
                self.assertEqual(cfg['paired_steps'], 687)
                self.assertEqual(cfg['steps'] + 2, {'direct': 698, 'jepa': 687}[cfg['objective']])
                cells.add((cfg['seed'], cfg['stream'], cfg['order'], cfg['objective']))
            self.assertEqual(cells, {(i, w, order, arm) for i in (227, 233) for w in (227, 233)
                                     for order in ('original', 'reverse') for arm in ('direct', 'jepa')})

    def test_frozen_readouts_reproduce_every_future_and_detect_damaged_scores(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.data.build(root, True)
            calibration, tests = range(10000000, 10000002), range(11000000, 11000004)
            train = self.checker.panel(root, 'validation', calibration, 'ordinary')
            cases = {name: self.checker.panel(root, 'test', tests, name) for name in ('sharp', 'ordinary')}
            settings = root/'config.json'
            draws = set()
            for arm in ('jepa', 'direct'):
                recipe, output = root/arm, root/(arm+'-output')
                settings.write_text(json.dumps(dict(steps=2, batch=8, seed=307, conditioned=True,
                                                    objective=arm, width=16, paired_steps=4)))
                self.fitting.fit(root/'train.npz', root/'validation.npz', settings, recipe)
                info = json.loads((recipe/'fit.json').read_bytes())
                draws.add((info['initial_sha256'], info['prefix_sha256']))
                self.scoring.score(root/'test.npz', recipe/'probe.safetensors', arm, 'test', output)
                with self.torch.no_grad():
                    self.checker.check_model(recipe, output, train, cases, calibration, tests)
                    path = output/'results.json'
                    report = json.loads(path.read_bytes())
                    report['values'][-1]['value'] += 1
                    path.write_text(json.dumps(report))
                    with self.assertRaises(AssertionError):
                        self.checker.check_model(recipe, output, train, cases, calibration, tests)
            self.assertEqual(len(draws), 1)

    def test_narrow_training_matches_replacing_the_frames_under_the_original_schedule(self):
        import numpy as np
        from safetensors.torch import load_file

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.replication.prepare(root/'study', True, training_width=True)
            self.data.build(root, True, training_width=True)
            with np.load(root/'train.npz') as data:
                frames, actions = self.sim.simulate(data['ids'], width_scale=.5)
                np.testing.assert_array_equal(actions, data['actions'])
                np.testing.assert_array_equal(frames, data['narrow'])
                self.assertFalse(np.array_equal(frames, data['frames']))
                np.savez(root/'replacement.npz', frames=frames, actions=actions)
            for arm in ('direct', 'jepa'):
                recipe = root/'study/project/recipes'/f'narrow-{arm}-s307.json'
                cfg = json.loads(recipe.read_bytes())['run']['settings']
                original = dict(width=16, steps=8-self.study.WARMUP, batch=8, seed=307,
                                objective=arm, conditioned=True, paired_steps=8)
                states = []
                for name, config in [('train', cfg), ('replacement', original)]:
                    settings = root/'config.json'
                    settings.write_text(json.dumps(config))
                    out = root/(name+'-'+arm)
                    self.fitting.fit(root/(name+'.npz'), root/'validation.npz', settings, out)
                    states.append(load_file(out/'probe.safetensors'))
                left, right = states
                self.assertEqual(left.keys(), right.keys())
                for key in left:
                    self.assertTrue(self.torch.equal(left[key], right[key]), (arm, key))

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

    def test_inspector_shows_only_the_observed_forecast_step(self):
        import numpy as np
        from safetensors.torch import save_file
        torch = self.torch
        frames, commands = self.sim.simulate([1])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            np.savez(root / 'scene.npz', ids=[1], frames=frames, actions=commands)
            state = self.study.JEPA(8).state_dict()
            state.update(readout=torch.zeros(8, dtype=torch.float64), bias=torch.tensor(0.5),
                         conditioned=torch.tensor(False))
            save_file(state, root / 'model.safetensors')
            self.evaluation.evaluate(root / 'scene.npz', 'test', root / 'model.safetensors', 'blind', 'final', root)
            row, = json.loads((root / 'predictions.json').read_bytes())
            self.assertEqual((row['case'], row['step']), ('test-scene-1', 16))
            self.assertEqual(row['prediction'], 'continue 0.5 at (0, 0) | turn 0.5 at (0, 0)')
            for result in json.loads((root / 'results.json').read_bytes())['values']:
                self.assertEqual(row[result['metric']], result['value'])

    def test_training_has_no_evaluator_or_held_out_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'study'
            self.prep.prepare(root, quick=False)
            run = json.loads((root / 'project/recipes/jepa.json').read_text())['run']
            self.assertEqual(run['inputs'], {'data': {'from': 'datasets/plumes', 'output': 'train'}})
            self.assertNotIn('evaluate.py', run['sources'])
            self.assertNotIn('forecast_trace.py', run['sources'])
            self.assertTrue((root / 'code/forecast_trace.py').is_file())
            for split in ['validation', 'test']:
                bench = json.loads((root / f'project/benchmarks/{split}.json').read_text())
                self.assertEqual(bench['run']['inputs']['data']['output'], split)
                self.assertIn('evaluate.py', bench['run']['sources'])
                self.assertIn('forecast_trace.py', bench['run']['sources'])
                self.assertEqual(bench['run']['outputs']['predictions']['path'], 'predictions.json')
            design = json.loads((root / 'design.json').read_text())
            self.assertEqual([arm['flops_per_step'] for arm in design['arms']], ['205848576'] * 2)
            self.assertEqual(int(design['ceiling_flops']), 205848576 * 512)
