"""Independent CPU oracles for the conditional character flow study."""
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

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/character-flow'


class CharacterFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Choose CPU-only torch.')
            metadata.version('safetensors')
            metadata.version('pillow')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Install torch+cpu, Pillow and safetensors.') from exc
        import numpy as np
        import torch
        from safetensors.torch import load_file

        cls.torch, cls.np, cls.weights = torch, np, staticmethod(load_file)
        previous = torch.get_num_threads(), torch.are_deterministic_algorithms_enabled(), torch.get_rng_state()
        cls.addClassCleanup(torch.set_num_threads, previous[0])
        cls.addClassCleanup(torch.use_deterministic_algorithms, previous[1])
        cls.addClassCleanup(torch.set_rng_state, previous[2])
        torch.set_num_threads(1)
        paths = [str(EXAMPLE), str(EXAMPLE / 'code'), str(EXAMPLE / 'samplers'), *sys.path]
        with patch.object(sys, 'path', paths), patch.dict(sys.modules):
            for name in ['prepare', 'data', 'flow', 'train', 'evaluate', 'solver', 'verify']:
                sys.modules.pop(name, None)
            import prepare
            import data
            import evaluate
            import flow
            import train
            import solver
            import verify
            cls.verify = verify
            cls.solver = solver
            cls.prep, cls.data, cls.flow, cls.train, cls.evaluate = prepare, data, flow, train, evaluate

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = self.prep.settings('quick')

    def test_two_requested_stops_preserve_the_uninterrupted_fit(self):
        from measured_stop_check import check_stops
        check_stops(self, self.data_file(), self.cfg)

    def test_fixed_cost_solvers(self):
        torch = self.torch
        labels = torch.tensor([1, 9])
        noise = torch.tensor([[2., 3.], [1., 0.]])
        start = noise.clone()
        calls = []

        def linear(x, t, y):
            calls.append(t.tolist())
            self.assertTrue(torch.equal(y, labels))
            return x + t[:, None]

        # For x' = x + t, z = x + t + 1 advances by a constant factor per step.
        for method, n in [('euler32', 32), ('euler8', 8), ('midpoint4', 4)]:
            calls.clear()
            paths = self.solver.solve(method, linear, noise, labels)
            count = 32 if n == 32 else 8
            self.assertEqual(calls, [[i/count]*2 for i in range(count)])
            self.assertTrue(torch.equal(noise, start))
            factor = 1 + 1/n + (1/(2*n*n) if n == 4 else 0)
            expected = torch.stack([(start+1) * factor**(i*n//4) - i/4 - 1 for i in range(5)])
            torch.testing.assert_close(paths, expected)
        with self.assertRaisesRegex(ValueError, 'Non-finite'):
            self.solver.solve('midpoint4', linear, noise * torch.inf, labels)

    def test_sampler_reference_rows_and_draws(self):
        np, torch = self.np, self.torch
        path = self.root / 'source.npz'
        ids = np.arange(1280)
        data = dict(images=np.zeros((1280, 28, 28), dtype='u1'), labels=ids % 10)
        np.savez(path, ids=ids, **data)
        for split, start, seed in [('validation', 0, 419), ('test', 64, 2821)]:
            _, labels, selected, noise = self.solver.references(path, split)
            np.testing.assert_array_equal(selected, ids.reshape(128, 10)[start:start+64].T.ravel())
            torch.testing.assert_close(labels, torch.arange(10).repeat_interleave(64))
            draws = torch.randn(64, 784, generator=torch.Generator().manual_seed(seed))
            self.assertTrue(torch.equal(noise, draws.repeat(10, 1)))
        ids[-1] = ids[0]
        np.savez(path, ids=ids, **data)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            self.solver.references(path, 'test')

    def test_data_boundaries_and_corruption(self):
        np = self.np
        x = np.random.default_rng(83).integers(0, 256, (80, 28, 28), dtype=np.uint8)
        y = np.arange(40, dtype=np.uint8) % 10
        panels = self.data.partition((x[:40], y), (x[40:], y), holdout=1)
        train, valid, test = [panels[name][2] for name in ('train', 'validation', 'test')]
        self.assertEqual(train.shape, (10, 3))
        self.assertEqual(valid.shape, (10, 1))
        self.assertEqual(sorted(np.concatenate((train, valid), 1).flatten()), list(range(40)))
        self.assertEqual(sorted(test.flatten()), list(range(40)))
        x[-1] = x[0]
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            self.data.partition((x[:40], y), (x[40:], y), holdout=1)
        for name in self.data.FILES:
            (self.root / name).write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, 'digest'):
            self.data.build(self.root, self.root / 'destination')

    def test_cuda_study_uses_the_build_and_pins_the_distribution_version(self):
        destination = self.root / 'gpu'
        version = metadata.version
        with patch.object(metadata, 'version', lambda name: '2.10.0' if name == 'torch' else version(name)), \
                patch.object(self.torch.version, 'cuda', '12.8'), \
                patch.object(self.torch.cuda, 'is_available', side_effect=AssertionError), \
                patch.object(self.prep, 'FILES', ()):
            self.prep.prepare(destination, self.root, 'study')
        environment = json.loads((destination / 'project/environments/python.json').read_bytes())
        self.assertEqual(environment['packages']['torch'], '2.10.0')
        self.assertEqual(environment['device'], 'cuda')
        with patch.object(metadata, 'version', return_value='2.10.0+cu128'), self.assertRaisesRegex(ValueError, 'CUDA'):
            self.prep.prepare(self.root / 'invalid-build', self.root, 'study')
        self.assertFalse((self.root / 'invalid-build').exists())

    def test_bridge_and_exact_constant_field(self):
        torch = self.torch
        x, y = torch.randn(2, 784), torch.randn(2, 784)
        point, v = self.flow.bridge(x, y, torch.tensor([0., 1.]))
        self.assertTrue(torch.equal(point[0], x[0]) and torch.equal(point[1], y[1]))
        self.assertTrue(torch.equal(v, y-x))
        labels = torch.arange(2)
        times = []

        def field(x, t, k):
            times.append(t[0].item())
            return (k+1)[:, None]

        path = self.flow.integrate(field, torch.zeros_like(x), labels)
        self.assertEqual(times, [i / 32 for i in range(32)])
        expected = torch.arange(5)[:, None, None] / 4 * (labels + 1)[None, :, None]
        self.assertTrue(torch.equal(path, expected.expand_as(path)))
        with self.assertRaisesRegex(ValueError, 'multiple'):
            self.flow.integrate(field, x, labels, steps=6)

    def test_energy_v_statistic(self):
        torch = self.torch
        a = torch.stack([torch.zeros(196), torch.ones(196)])
        self.assertEqual(self.evaluate.distance(a, a), (0., 0.5))
        self.assertEqual(self.evaluate.distance(a, a[:1]), (0.5, 0.5))
        self.assertEqual(self.evaluate.distance(a[:1], a[1:]), (2., 0.))

    def test_dense_flops_including_backward(self):
        torch = self.torch
        from torch.utils.flop_counter import FlopCounterMode
        for profile, size in [('quick', 248464), ('pilot', 1399568)]:
            cfg = self.prep.settings(profile)
            n = cfg['batch']
            for gated in [False, True]:
                model = self.flow.Flow(cfg['width'], cfg['depth'], gated)
                self.assertEqual(sum(p.numel() for p in model.parameters()), size)
                with FlopCounterMode(display=False) as counter:
                    model(torch.zeros(n, 784), torch.zeros(n), torch.arange(n) % 10).sum().backward()
                ops = counter.get_flop_counts()['Global']
                self.assertEqual(ops[torch.ops.aten.mm] + ops[torch.ops.aten.addmm], self.flow.cost(cfg))

    def data_file(self):
        path = self.root / 'source.npz'
        np = self.np
        x = np.random.default_rng(53).integers(0, 256, (100, 28, 28), dtype=np.uint8)
        np.savez(path, images=x, labels=np.arange(100) % 10)
        return path

    def test_cuda_pilot_uses_study_shape_and_bounds_each_fit(self):
        version = metadata.version
        with patch.object(metadata, 'version', lambda name: '2.10.0+cu128' if name == 'torch' else version(name)), \
                patch.object(self.torch.version, 'cuda', '12.8'), patch.object(self.prep, 'FILES', ()), \
                patch.object(self.torch.cuda, 'is_available', side_effect=AssertionError):
            for profile in ('cuda-pilot', 'study'):
                self.prep.prepare(self.root / profile, self.root, profile)
        for profile, updates, saves, seeds in [('cuda-pilot', 2048, 1024, [17, 29]),
                                              ('study', 20000, 1000, [17, 29, 43, 59])]:
            root = self.root / profile
            job = json.loads((root / 'project/recipes/flow.json').read_bytes())['run']
            expected = dict(self.prep.settings('study'), steps=updates - 2, save_every=saves)
            self.assertEqual(job['settings'], expected)
            self.assertEqual((expected['width'], expected['depth'], expected['batch']), (768, 8, 256))
            self.assertTrue(job['resources']['gpu'])
            self.assertEqual(job['resources']['wall_hours'] * 3600, 120 if profile == 'cuda-pilot' else 28800)
            self.assertEqual(job['env']['CUBLAS_WORKSPACE_CONFIG'], ':4096:8')
            design = json.loads((root / 'design.json').read_bytes())
            self.assertEqual(design['seeds'], seeds)
            self.assertNotIn('recovery', design)
            self.assertEqual(int(design['ceiling_flops']), updates * self.flow.cost(expected))
            self.assertEqual([int(a['flops_per_step']) for a in design['arms']], [self.flow.cost(expected)] * 2)

    def test_recovery_and_shorter_training_limit_are_predeclared(self):
        root = self.root / 'study'
        with patch.object(self.torch.version, 'cuda', '12.8'), patch.object(self.prep, 'FILES', ()), \
                patch.object(self.torch.cuda, 'is_available', side_effect=AssertionError):
            for invalid in [0, -1, True, 420.5, 28801]:
                with self.subTest(seconds=invalid), self.assertRaisesRegex(ValueError, 'fit'):
                    self.prep.prepare(root, self.root, 'study', fit_seconds=invalid)
                self.assertFalse(root.exists())
            self.prep.prepare(root, self.root, 'study', fit_seconds=420, effective_updates=True)
        design = json.loads((root / 'design.json').read_bytes())
        self.assertEqual(design['recovery'], 'effective-updates')
        job = json.loads((root / 'project/recipes/flow.json').read_bytes())['run']
        self.assertEqual(job['settings'], self.prep.settings('study'))
        self.assertEqual(job['resources']['wall_hours'] * 3600, 420)
        self.assertEqual(json.loads((root / 'project/datasets/characters.json').read_bytes())
                         ['run']['resources']['wall_hours'], 0.1666)

    def test_ema_uses_updated_weights(self):
        fit = self.train.Fit(self.data_file(), self.cfg)
        old = [p.clone() for p in fit.ema.parameters()]
        fit.update(None)
        for previous, current, ema in zip(old, fit.model.parameters(), fit.ema.parameters(), strict=True):
            self.assertFalse(ema.requires_grad)
            self.torch.testing.assert_close(ema, 0.99 * previous + 0.01 * current, atol=1e-7, rtol=1e-6)

    def test_repeated_steps_match_across_two_interruptions(self):
        from safetensors.numpy import save_file

        parent, retry, child, direct = [self.root / key for key in ('parent', 'retry', 'child', 'direct')]
        for directory in (parent, retry, child, direct):
            directory.mkdir()
        for directory in (child, direct):
            for number, name in enumerate(('raw', 'ema')):
                save_file({'w': self.np.array([number])}, directory / (name + '.safetensors'))
        rows = [json.dumps(dict(step=i, batch=f'{i:064x}', lr=0.001)).encode() + b'\n' for i in range(1, 7)]
        (direct / 'trace.jsonl').write_bytes(b''.join(rows))
        (parent / 'trace.jsonl').write_bytes(b''.join(rows[:5]) + b'{"step":')
        (retry / 'trace.jsonl').write_bytes(b''.join(rows[2:5]))
        (child / 'trace.jsonl').write_bytes(b''.join(rows[4:]))
        segments = [(parent, 2), (retry, 2), (child, 2)]
        self.assertEqual(self.verify.training(child, segments), self.verify.training(direct))
        # Both discarded copies of update five must agree with the final attempt.
        for path, first in [(parent, 0), (retry, 2)]:
            file = path / 'trace.jsonl'
            original = file.read_bytes()
            file.write_bytes(b''.join(rows[first:4]) + b'{"step":5,"batch":"other"}\n')
            with self.assertRaisesRegex(ValueError, 'Repeated update 5'):
                self.verify.training(child, segments)
            file.write_bytes(original)
        (parent / 'trace.jsonl').write_bytes(b''.join(rows) + b'{"step":7}\n')
        with self.assertRaisesRegex(ValueError, 'Extra training updates'):
            self.verify.training(child, segments)

    def test_paired_fit_requires_the_complete_stream_and_rate_schedule(self):
        from safetensors.numpy import save_file

        paths = {side: self.root / side for side in ('add', 'gate')}
        fits = {}
        rows = [dict(step=i, batch=f'{i:064x}', lr=0.001 / i, loss=0.4) for i in range(1, 5)]

        def write(path, records):
            (path / 'trace.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in records))

        for side, path in paths.items():
            path.mkdir()
            fits[f'chars-{side}-s17'] = dict(run=side, window=dict(steps=2, training=dict(warmup_steps=2)))
            for number, name in enumerate(('raw', 'ema')):
                save_file({'w': self.np.array([number])}, path / (name + '.safetensors'))
            (path / 'fit.json').write_text('{}')
            write(path, rows)
        report = dict(fits=fits, seeds=[17], name='chars', control='add', finalist='gate')
        write(paths['gate'], rows[:-1])
        with self.assertRaisesRegex(ValueError, 'Incomplete training trace'):
            self.verify.paired_training(report, paths)
        for edit in [dict(batch='a'*64), dict(lr=0.01)]:
            write(paths['gate'], [dict(rows[0], **edit), *rows[1:]])
            with self.assertRaisesRegex(ValueError, 'seed 17'):
                self.verify.paired_training(report, paths)
        write(paths['gate'], [dict(rows[0], loss=0.3), *rows[1:]])
        checked = self.verify.paired_training(report, paths)
        self.assertEqual(checked['chars-add-s17']['schedule_sha256'], checked['chars-gate-s17']['schedule_sha256'])
        self.assertNotEqual(checked['chars-add-s17']['identity'], checked['chars-gate-s17']['identity'])

    def test_budget_separates_measured_logs_and_two_live_states(self):
        data = self.data_file()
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

    def test_restores_ema_and_replays_draws_after_interruption(self):
        cfg = self.cfg
        data = self.data_file()
        parent, resumed, control = [self.root / d for d in ('parent', 'resumed', 'control')]
        update = self.train.Fit.update

        def interrupted(fit, measurement):
            if fit.step == 10:
                raise RuntimeError('injected interruption')
            return update(fit, measurement)

        with patch.object(self.train.Fit, 'update', interrupted), self.assertRaisesRegex(RuntimeError, 'injected'):
            self.train.train(data, cfg, parent)
        item = checkpoints.inspect_checkpoint(parent, 8)
        self.assertEqual(item.window['steps'], 6)
        self.assertEqual(item.window['training']['warmup_steps'], 2)
        selection = parent, 8, item.identity
        with self.assertRaisesRegex(checkpoints.CheckpointError, 'Incompatible'):
            self.train.train(data, dict(cfg, gated=True), self.root / 'changed', resume=selection)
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
        self.assertEqual((resumed / 'trace.jsonl').read_bytes().splitlines(), expected[8:])

        for name in ['raw', 'ema']:
            final = self.weights(control / (name + '.safetensors'))
            actual = self.weights(resumed / (name + '.safetensors'))
            self.assertEqual(final.keys(), actual.keys())
            for key in final:
                self.assertTrue(self.torch.equal(final[key], actual[key]), key)
        with self.assertRaisesRegex(ValueError, 'weights'):
            self.evaluate.load(control / 'raw.safetensors')

    @unittest.skipUnless(os.environ.get('TULDOK_KMNIST_CACHE'), 'Provide a verified KMNIST cache.')
    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Use a disposable PostgreSQL cluster.')
    def test_managed_quick_matches_direct_and_reuses_all_fits(self):
        self.check_study(interrupt=False)

    @unittest.skipUnless(os.environ.get('TULDOK_KMNIST_CACHE'), 'Provide a verified KMNIST cache.')
    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Use a disposable PostgreSQL cluster.')
    def test_recovered_matrix_matches_direct_through_test(self):
        self.check_study(interrupt=True)

    def check_study(self, *, interrupt):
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

        options = ['--effective-updates', '--fit-seconds', '90'] if interrupt else []
        command(sys.executable, EXAMPLE / 'prepare.py', root, os.environ['TULDOK_KMNIST_CACHE'], *options)
        self.addCleanup(store.drop_project, json.loads((project / 'tuldok.json').read_bytes())['id'])
        if interrupt:
            trainer = root / 'code/train.py'
            source = trainer.read_text()
            point = '            if fit.step %'
            self.assertEqual(source.count(point), 1)
            trainer.write_text(source.replace(point, """            if fit.step == 10 and not bare and not resume:
                if cfg['seed'] == 17 and not cfg['gated']:
                    raise RuntimeError('Stop after ten updates.')
""" + point))
        command(*GIT, '-C', root, 'init', '-q')
        commit('Pin study.')
        cli('connect', 'python', sys.executable)
        design = json.loads((root / 'design.json').read_bytes())
        preview = v1.matrix(project, design)
        v1.matrix(project, design, save=preview['review'])
        commit('Pair the seeds.')
        direct = self.root / 'direct'
        command(sys.executable, EXAMPLE / 'direct.py', root, direct)
        if interrupt:
            ref = 'recipes/chars-add-s17'
            failed = subprocess.run([sys.executable, '-m', 'tuldok_project', 'build', project, ref, '--yes'],
                                    capture_output=True, timeout=180)
            self.assertNotEqual(failed.returncode, 0)
            parent = next(r for r in json.loads(cli('runs', '--json')) if r['reference'] == ref)
            detail = json.loads(cli('run', parent['id'], '--json'))
            self.assertEqual(detail['state'], 'failed')
            checkpoint, = detail['recovery']['checkpoints']
            self.assertEqual(checkpoint['step'], 8)
            review = self.root / 'review.json'
            cli('plan', ref, '--continue-from', parent['id'], '8', checkpoint['identity'], '--save-review', review)
            cli('build', '--review', review, '--yes')
        for stage, builds in [('validation', 4 if interrupt else 6), ('final', 1)]:
            if stage == 'final':
                cli('save')
                commit('Record validation.')
                choice = v1.matrix(project, design, finalist='gate')
                v1.matrix(project, design, finalist='gate', save=choice['review'])
                commit('Freeze the test pair.')
            target = 'benchmarks/chars-' + stage
            plan = json.loads(cli('plan', target, '--json'))
            self.assertEqual((plan['counts']['build'], plan['gpu_steps']), (builds, 0))
            cli('build', target, '--yes')
            self.assertEqual(json.loads(cli('plan', target, '--json'))['counts']['build'], 0)
            check_paired_cases(self, cli, design, target)
        raw = command(sys.executable, EXAMPLE / 'verify.py', root, '--direct', direct / 'fit')
        report = json.loads(raw)

        self.assertEqual(report['matched_direct'], 'chars-add-s17')
        if interrupt:
            full = v1.matrix(project, design, finalist='gate', report=True)
            fit = full['fits']['chars-add-s17']
            self.assertEqual((fit['window']['steps'], fit['recovery']['steps']), (8, 14))
            self.assertEqual(fit['recovery']['logged_step_gap'], 2)
            self.assertEqual(report['training']['chars-add-s17']['identity']['updates'], 16)
        for split in ('validation', 'test'):
            self.assertEqual(len(report[split]), 4)
            for row in report[split].values():
                self.assertEqual(len(row['by_class']), 10)
                self.assertLessEqual(row['max_error'], 1e-6)
        command(sys.executable, EXAMPLE / 'compare.py', root, self.root / 'paired.png')
        before = json.loads(cli('runs', '--json'))
        command(sys.executable, EXAMPLE / 'samplers/add.py', root)
        commit('Add sampler comparisons.')
        for stage in ('validation', 'final'):
            original = 'benchmarks/chars-' + stage
            target = 'benchmarks/sampling-' + stage
            self.assertEqual(json.loads(cli('plan', original, '--json'))['counts']['build'], 0)
            plan = json.loads(cli('plan', target, '--json'))
            self.assertEqual((plan['counts']['build'], plan['gpu_steps']), (1, 0))
            cli('build', target, '--yes')
            self.assertEqual(json.loads(cli('plan', target, '--json'))['counts']['build'], 0)
        checked = json.loads(command(sys.executable, EXAMPLE / 'samplers/report.py', root))
        after = json.loads(cli('runs', '--json'))
        self.assertEqual(len(after), len(before) + 24)
        self.assertTrue({r['id'] for r in before} <= {r['id'] for r in after})
        for split in ('validation', 'test'):
            self.assertEqual(set(checked[split]), set(report['training']))
            for name, row in checked[split].items():
                self.assertEqual(row['fit'], report['training'][name]['run'])
                self.assertEqual({k: m['calls'] for k, m in row['methods'].items()},
                                 {'euler32': 32, 'euler8': 8, 'midpoint4': 8})
