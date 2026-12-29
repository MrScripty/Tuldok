"""CPU model checks, exact continuation and an independent third-party module exercise."""
from importlib import metadata
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tuldok_log import checkpoints
from tuldok_project import store

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/model-families'


class ModelFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Choose CPU-only torch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Install torch+cpu, NumPy and safetensors.') from exc
        import numpy as np
        import torch
        cls.torch, cls.np = torch, np
        cls.addClassCleanup(torch.set_num_threads, torch.get_num_threads())
        cls.addClassCleanup(torch.use_deterministic_algorithms, torch.are_deterministic_algorithms_enabled())
        cls.addClassCleanup(torch.set_rng_state, torch.get_rng_state())
        cls.addClassCleanup(random.setstate, random.getstate())
        cls.addClassCleanup(np.random.set_state, np.random.get_state())
        torch.set_num_threads(1)
        with patch.object(sys, 'path', [str(EXAMPLE), str(EXAMPLE / 'code'), *sys.path]), patch.dict(sys.modules):
            for name in ['prepare', 'common', 'train', 'score', 'verify']:
                sys.modules.pop(name, None)
            import prepare
            import common
            import train
            import score
            import verify
            cls.prep, cls.common, cls.train, cls.score, cls.verify = prepare, common, train, score, verify

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_signed_step_and_moments(self):
        torch = self.torch
        control = self.common.family('control')
        variable = torch.nn.Parameter(torch.tensor([1., 0., -2.], dtype=torch.float64))
        optimizer = control.SignedMomentum([variable], 0.05, look=0.8, decay=0.6)
        x, m = [1., 0., -2.], [0., 0., 0.]
        for gradient in [[3., 0., -1.], [-0.1, 1., 4.], [-2., -1., -0.1]]:
            variable.grad = torch.tensor(gradient, dtype=torch.float64)
            optimizer.step()
            for k, g in enumerate(gradient):
                u = 0.8*m[k] + 0.2*g
                x[k] -= 0.05*((u > 0) - (u < 0))
                m[k] = 0.6*m[k] + 0.4*g
            self.np.testing.assert_allclose(variable.detach().numpy(), x, atol=1e-14, rtol=0)
            self.np.testing.assert_allclose(optimizer.state[variable]['moment'].numpy(), m, atol=1e-14, rtol=0)

    def test_odd_nibble_zero_rows_and_frozen_adapter(self):
        torch = self.torch
        vision = self.common.family('vision')
        layer = torch.nn.Linear(3, 3, bias=False)
        with torch.no_grad():
            layer.weight.copy_(torch.tensor([[-7., 0., 7.], [0., 0., 0.], [3., -4., 7.]]))
        packed = vision.Packed(layer)
        self.assertEqual(packed.codes.tolist(), [112, 126, 119, 58, 126])
        torch.testing.assert_close(packed.weight_fp32(), layer.weight, rtol=0, atol=0)
        for compressed in (False, True):
            self.common.seed(27)
            net = vision.Adapter(vision.Camera(), compressed)
            before = self.common.fingerprint(net.base.state_dict())
            x, words, y = vision.examples(8, self.torch.Generator().manual_seed(2), True)
            expected = net.base(x, words)
            self.assertTrue(torch.equal(expected, net(x, words)))
            optimizer = torch.optim.AdamW(net.delta.parameters(), lr=0.1)
            for _ in range(3):
                optimizer.zero_grad(set_to_none=True)
                torch.nn.functional.cross_entropy(net(x, words).reshape(-1, 3), y.flatten()).backward()
                self.assertTrue(all(p.grad is None for p in net.base.parameters()))
                optimizer.step()
            self.assertTrue(all(p.grad.abs().max() > 0 for p in net.delta.parameters()))
            self.assertEqual(before, self.common.fingerprint(net.base.state_dict()))
            torch.testing.assert_close(net(x, words), net.merged()(x, words))

    def test_sound_recurrence_and_frequency_split(self):
        sound = self.common.family('sound')
        self.assertTrue(set(sound.TRAIN).isdisjoint(sound.HELD))
        self.common.seed(41)
        with self.torch.inference_mode():
            model = sound.Synth()
            table = self.common.family('sound_eval').evaluate(sound, model, {}, self.root)
            info = self.verify.check_audio(sound, model, self.root/'notes.wav', table)
            self.assertLess(info['recursive_max_error'], 1e-4)

    def test_validation_rejects_forged_results_and_incomplete_replays(self):
        row = dict(case='x', metric='cost', value=1.)
        for rows in ([row, row], [], [dict(row, value=float('inf'))]):
            with self.assertRaises(ValueError):
                self.verify.metrics(rows, 1, {'cost'})
        a = dict(runs={'x': dict(fit='fit', evaluation='score', identity={'weights': 'w'})})
        with self.assertRaisesRegex(ValueError, 'fresh'):
            self.verify.replay(a, a)
        b = dict(runs={'x': dict(fit='new', evaluation='other', identity={'weights': 'x'})})
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.verify.replay(a, b)

    def test_family_map_keeps_independent_seeds_and_both_adapter_branches(self):
        study = self.root/'study'
        self.prep.prepare(study, pilot=True)
        project = study/'project'
        groups = self.verify.read(project/'tuldok.json')['groups']
        self.assertEqual([g['id'] for g in groups], ['sound', 'vision', 'control'])
        labels = set()
        for path in (project/'recipes').glob('*.json'):
            doc = self.verify.read(path)
            task, seed = path.stem.split('-s')
            labels.add(doc['labels']['short'])
            if task in ('lora', 'int4'):
                self.assertEqual(doc['group'], 'vision')
                self.assertEqual(doc['derived_from'], 'recipes/vision-s' + seed)
                self.assertEqual(doc['run']['inputs']['base'], {'from': doc['derived_from'], 'output': 'model'})
            else:
                self.assertEqual(doc['group'], task)
                self.assertNotIn('derived_from', doc)
        self.assertEqual(len(labels), 10)

    def test_planned_stop_past_midpoint_preserves_every_update(self):
        study = self.root/'study'
        self.prep.prepare(study)
        cfg = self.verify.read(study/'project/recipes/sound-s17.json')['run']['settings']
        control, parent, child = (self.root/name for name in ('control', 'parent', 'child'))
        self.train.train(cfg, control, bare=True)
        update = self.train.Fit.update

        def interrupt(fit):
            row = update(fit)
            if fit.step == 9:
                (self.root/'checkpoint-request').touch()
            return row

        with (patch.dict(os.environ, TULDOK_CHECKPOINT_STOP=str(self.root), TULDOK_RUN_ID='a'*32),
              patch.object(self.train.Fit, 'update', interrupt), self.assertRaises(SystemExit) as stopped):
            self.train.train(cfg, parent)
        self.assertEqual(stopped.exception.code, 75)
        self.assertFalse((self.root/'checkpoint-ready').exists())
        self.assertFalse((parent/'model.safetensors').exists())
        receipt = json.loads((self.root/'checkpoint-stopped').read_bytes())
        self.assertEqual(receipt['step'], 9)
        self.train.train(cfg, child, resume=(parent, 9, receipt['identity']))
        self.assertEqual((parent/'trace.jsonl').read_bytes() + (child/'trace.jsonl').read_bytes(),
                         (control/'trace.jsonl').read_bytes())
        self.assertEqual(self.verify.read(child/'fit.json')['weights'], self.verify.read(control/'fit.json')['weights'])

    def test_all_families_restore_moments_and_draws(self):
        study = self.root/'study'
        self.prep.prepare(study)
        for task in ('control', 'sound', 'vision', 'lora', 'int4'):
            name = task+'-s17'
            cfg = self.verify.read(study/'project/recipes'/(name+'.json'))['run']['settings']
            base = self.root/'vision-s17/model.safetensors' if task in ['lora','int4'] else None
            control, parent, child = [self.root/(name+s) for s in ['', '-failed', '-resumed']]
            self.train.train(cfg, control, base, bare=True)
            update = self.train.Fit.update

            def interrupted(fit):
                if fit.step == 8:
                    raise RuntimeError('interrupted')
                return update(fit)

            with patch.object(self.train.Fit, 'update', interrupted), self.assertRaisesRegex(RuntimeError, 'interrupted'):
                self.train.train(cfg, parent, base)
            selection = parent, 6, checkpoints.inspect_checkpoint(parent, 6).identity
            with self.assertRaisesRegex(checkpoints.CheckpointError, 'Incompatible'):
                self.train.train(dict(cfg, seed=29), self.root/(name+'-bad'), base, resume=selection)
            self.train.train(cfg, child, base, resume=selection)

            def trace(folder):
                return (folder/'trace.jsonl').read_bytes().splitlines()

            self.assertEqual(trace(parent), trace(control)[:8])
            self.assertEqual(trace(child), trace(control)[6:])
            self.assertEqual(self.verify.read(child/'fit.json')['weights'], self.verify.read(control/'fit.json')['weights'])
            for folder in (control, child):
                self.score.score(cfg['module'], folder/'model.safetensors', name, task, folder)
            artifact = self.verify.read(study/'project/benchmarks'/(task+'.json'))['run']['outputs']['artifact']['path']
            for file in [artifact, 'results.json']:
                self.assertEqual((child/file).read_bytes(), (control/file).read_bytes())

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Use a disposable PostgreSQL cluster.')
    def test_external_family_and_evaluator_only_change(self):
        from test_tuldok_project_builds import GIT, _writable

        # Supply a new task without changing the shared training or scoring scripts.
        src = self.root/'examples/custom'
        shutil.copytree(EXAMPLE/'code', src/'code', ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(EXAMPLE.parents[1]/'tuldok_log', self.root/'tuldok_log')
        (src/'code/pulse.py').write_text("""import torch

def model(cfg, base):
    return torch.nn.Linear(1, 1)

def loss(net, cfg, rng):
    x = torch.rand(cfg['batch'], 1, generator=rng)
    return (net(x) - 3*x).square().mean()
""")
        (src/'code/pulse_eval.py').write_text("""import torch

def evaluate(module, net, cfg, out):
    prediction = net(torch.ones(1, 1)).item()
    (out/'prediction.txt').write_text(str(prediction))
    return {'unit': {'error': abs(prediction - 3)}}
""")
        spec = dict(module='pulse', title='Linear response', batch=8, unit='points', steps=40, lr=0.02,
                    cases=1, artifact='prediction.txt', metrics=dict(error='lower'))
        (src/'families.json').write_text(json.dumps(dict(pulse=spec)))
        root, home = self.root/'study', self.root/'products'
        project = root/'project'
        self.addCleanup(_writable, home)
        with patch.object(self.prep, 'HERE', src):
            self.prep.prepare(root)
        self.addCleanup(store.drop_project, self.verify.read(project/'tuldok.json')['id'])
        environment = dict(os.environ, TULDOK_PROJECT_HOME=str(home), TULDOK_SETTINGS=str(self.root/'settings.json'),
                           CUDA_VISIBLE_DEVICES='', PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(EXAMPLE.parents[1]))

        def command(*argv):
            result = subprocess.run(argv, capture_output=True, text=True, timeout=180, env=environment)
            self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])
            return result.stdout

        def commit(subject):
            command(*GIT, '-C', root, 'add', 'project', 'code')
            command(*GIT, '-C', root, 'commit', '-qm', subject)

        def cli(action, *args):
            return command(sys.executable, '-m', 'tuldok_project', action, project, *args)

        target = 'benchmarks/pulse'
        command(*GIT, '-C', root, 'init', '-q')
        commit('Pin new family.')
        cli('connect', 'cpu', sys.executable)
        direct = self.root/'direct'
        command(sys.executable, EXAMPLE/'direct.py', root, direct)
        plan = json.loads(cli('plan', target, '--json'))
        self.assertEqual((plan['counts']['build'], plan['gpu_steps']), (2, 0))
        cli('build', target, '--yes')
        result = command(sys.executable, EXAMPLE/'verify.py', root, '--direct', direct)
        first = json.loads(result)['runs']['pulse-s17']
        self.assertIsNone(first['learning'])
        self.assertEqual(json.loads(cli('plan', target, '--json'))['counts']['build'], 0)
        evaluator = root/'code/pulse_eval.py'
        evaluator.write_text(evaluator.read_text().replace('abs(prediction - 3)', '(prediction - 3)**2'))
        commit('Score squared error.')
        self.assertEqual(json.loads(cli('plan', target, '--json'))['counts']['build'], 1)
        cli('build', target, '--yes')
        updated = json.loads(command(sys.executable, EXAMPLE/'verify.py', root))['runs']['pulse-s17']
        self.assertEqual(updated['fit'], first['fit'])
        self.assertNotEqual(updated['evaluation'], first['evaluation'])
        self.assertAlmostEqual(updated['means']['error'], first['means']['error']**2)
