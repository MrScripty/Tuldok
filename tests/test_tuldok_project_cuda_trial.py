"""CPU-only scheduling and evidence tests. No CUDA library or physical GPU is needed."""

from importlib import metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import DATABASE, run
from tuldok_project import builds, environments, local, scripts, store, v1


class Declarations(unittest.TestCase):
    def test_partial_probe_failure_cannot_count_as_available(self):
        definition = dict(device='cuda', packages={'torch': '2.5.1'}, python='3.12')
        found = dict(python='3.12.1', packages=definition['packages'],
                     cuda=dict(available=True, device=None, error='Device query failed'))
        ok, problems = environments.compare(definition, found)
        self.assertFalse(ok)
        self.assertIn('Device query failed', ' '.join(problems))

    def test_explicit_cuda_and_existing_cpu_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = Path(tmp)
            (code / 'fit.py').write_text('raise AssertionError("must never run")')
            folder = code / 'project'
            v1.initialize(folder, 'fixture')
            options = dict(outputs={'result': 'result'}, packages={'torch': '2.5.1'}, for_save=True)
            for device in ('cpu', 'cuda'):
                preview = v1.preview_script(folder, 'fit', ['python', 'fit.py'], device=device, **options)
                request = preview['environment_request']
                self.assertEqual(request.get('device', 'cpu'), device)
                self.assertEqual(preview['environment'], 'environments/' + device)
                self.assertEqual(preview['definition']['run']['resources'].get('gpu', False), device == 'cuda')
                self.assertEqual(scripts.reopen_preview(folder, preview, None)[2], preview['definition'])
                if device == 'cpu':
                    self.assertEqual(set(request), {'python', 'packages'})
                else:
                    del request['device']
                    preview['save_identity'] = scripts._save_identity(json.loads((folder / 'tuldok.json').read_text()),
                                                                      preview)
                    with self.assertRaises(v1.Error):
                        scripts.reopen_preview(folder, preview, None)

    def test_cli_preview_refuses_incompatible_packages_and_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'fit.py').touch()
            for flags in (['--stdlib'], ['--package', 'numpy=2.0.0']):
                made = run('script', '--device', 'cuda', '--preview', *flags, '--output', 'result=result',
                           Path(tmp) / 'project', 'fit', '--', 'python', 'fit.py', database=False)
                self.assertNotEqual(made.returncode, 0)
                self.assertIn('torch', made.stderr)
            self.assertFalse((Path(tmp) / 'project').exists())


@unittest.skipUnless(DATABASE, 'Use a disposable project database.')
class CudaTrial(unittest.TestCase):
    """The wrapper answers isolated metadata checks, then runs only standard library code with CUDA hidden."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / 'project'
        masks = patch.dict(os.environ, {local.HOME_VARIABLE: str(self.root / 'private'),
                                       'CUDA_VISIBLE_DEVICES': 'fixture-only'})
        masks.start()
        (self.root / 'private').mkdir()
        self.addCleanup(masks.stop)
        self.addCleanup(self.drop)
        self.python = self.root / 'interpreter'
        self.python.write_bytes(Path(__file__).with_name('project_cuda_stand_in.py').read_bytes())
        self.python.chmod(0o700)
        (self.root / 'fit.py').write_text("""import os, pathlib, sys
assert os.environ['CUDA_VISIBLE_DEVICES'] == ''
pathlib.Path(sys.argv[1]).write_text('id,score\\nfirst,' + sys.argv[2] + '\\n')
""")
        self.command = ['python', 'fit.py', '{output}/cases.csv', '1']
        self.options = dict(interpreter=str(self.python), use=['torch'], device='cuda', seconds=15,
                            outputs={'cases': 'cases.csv'})

    def drop(self):
        manifest = self.folder / 'tuldok.json'
        if manifest.exists():
            store.drop_project(json.loads(manifest.read_bytes())['id'])

    def trial(self, confirm):
        return v1.trial(self.folder, 'base', self.command, confirm=confirm, **self.options)

    def test_jax_without_torch_checks_and_launches_on_the_reviewed_backend(self):
        self.options['use'] = ['jax', 'jaxlib']
        code = self.root / 'fit.py'
        code.write_text("import os\nassert os.environ['JAX_PLATFORMS'] == 'cuda'\n"
                        "assert os.environ['XLA_PYTHON_CLIENT_PREALLOCATE'] == 'false'\n" + code.read_text())
        reviews = []
        result = self.trial(lambda review: reviews.append(review) or True)
        self.assertEqual(result['state'], 'succeeded', result)
        self.assertEqual(reviews[0]['cuda']['backend'], 'jax')
        self.assertEqual(set(reviews[0]['packages']), {'jax', 'jaxlib'})
        self.assertEqual((self.root / 'checks').read_text().splitlines()[-1], 'reserved')
        with store.open_project(self.folder) as project:
            product = builds.inspection_product(project, result['run'])
            self.assertEqual(builds.trial_inputs(builds.Inspection(project), product), [])

    def test_cli_identifies_the_checked_jax_runtime(self):
        result = run('trial', '--cuda', self.python, '--use', 'jax', '--output', 'cases=cases.csv',
                     '--yes', self.folder, 'linear', '--', *self.command)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('JAX (fixture) on Fixture GPU', result.stdout)

    def test_jax_rechecks_the_device_after_approval(self):
        def event(kind, item):
            if kind == 'start':
                (self.root / 'changed').touch()
        result = v1.trial(self.folder, 'jax', self.command, confirm=lambda review: True, on_event=event,
                          **{**self.options, 'use': ['jax']})
        self.assertEqual(result['state'], 'failed')
        self.assertIn('changed', result['problem'])
        self.assertFalse((self.root / 'started').exists())

    def test_jax_refuses_cpu_fallback_and_preallocation_overrides(self):
        for name, value in [('JAX_PLATFORMS', 'cpu'), ('XLA_PYTHON_CLIENT_PREALLOCATE', 'true'),
                            ('JAX_CUDA_VISIBLE_DEVICES', '1'), ('JAX_PLATFORM_NAME', 'cpu'), ('JAX_DEFAULT_DEVICE', 'cpu')]:
            with self.subTest(name=name):
                result = v1.trial(self.folder, name.lower().replace('_', '-'), self.command, extra_env={name: value},
                                  confirm=lambda review: True, **{**self.options, 'use': ['jax']})
                self.assertEqual(result['state'], 'failed', result)
                self.assertIn(name, result['problem'])
                self.assertFalse((self.root / 'started').exists())

    def test_cuda_preview_requires_local_selection_and_reserves_the_slot(self):
        v1.initialize(self.folder, 'first')
        preview = v1.preview_script(self.folder, 'base', self.command, outputs=self.options['outputs'],
                                    device='cuda', packages={'torch': '2.5.1'}, python='3.12', for_save=True)
        with self.assertRaisesRegex(v1.Error, 'cuda'):
            v1.trial_from_preview(self.folder, preview, interpreter=str(self.python), confirm=self.fail)
        with self.assertRaisesRegex(v1.Error, 'CUDA_VISIBLE_DEVICES'):
            v1.trial_from_preview(self.folder, preview, device='cuda', extra_env={'CUDA_VISIBLE_DEVICES': '0'},
                                  interpreter=str(self.python), confirm=self.fail)
        self.assertFalse((self.root / 'checks').exists())
        path = self.root / 'preview.json'
        path.write_text(json.dumps(preview))
        trial = run('trial', '--cuda', self.python, '--from-preview', path, self.folder, '--yes')
        self.assertEqual(trial.returncode, 0, trial.stderr)
        self.assertIn('Fixture GPU', trial.stdout)
        self.assertIn('60 s', trial.stdout)
        self.assertEqual((self.root / 'checks').read_text().splitlines()[-1], 'reserved')
        self.assertTrue((self.root / 'started').exists())

    def test_python_decline_reuse_and_runtime_conflict(self):
        reviews = []
        declined = self.trial(lambda review: reviews.append(review) or False)
        self.assertIsNone(declined['run'])
        self.assertFalse((self.root / 'started').exists())
        review, = reviews
        self.assertEqual(review['device'], 'cuda')
        self.assertEqual(review['cuda']['device'], 'Fixture GPU')
        self.assertEqual(review['seconds'], 15)
        self.assertEqual(review['plan']['gpu_steps'], 1)
        with self.assertRaisesRegex(v1.Error, 'differs'):
            v1.script(self.folder, 'wrong', self.command, environment='cuda', outputs=self.options['outputs'])
        done = v1.trial(self.folder, 'next', self.command, device='cuda', confirm=lambda _: True,
                        outputs=self.options['outputs'])
        self.assertEqual(done['state'], 'succeeded', done)
        self.assertEqual((self.root / 'checks').read_text().splitlines()[-1], 'reserved')

    def test_cached_availability_is_insufficient_after_waiting(self):
        def event(kind, item):
            if kind == 'start':
                (self.root / 'unavailable').touch()
        failed = v1.trial(self.folder, 'base', self.command, confirm=lambda _: True, on_event=event, **self.options)
        self.assertEqual(failed['state'], 'failed')
        self.assertIn('CUDA is not available', failed['problem'])
        self.assertFalse((self.root / 'started').exists())
        with store.open_project(self.folder) as project:
            self.assertFalse(builds.products(project, 'steps/base'))

    def test_changed_device_is_not_the_approved_device(self):
        def change(_):
            (self.root / 'changed').touch()
            with store.open_project(self.folder) as project:
                environments.check(project, 'cuda')
            return True
        with self.assertRaisesRegex(v1.Error, 'changed'):
            self.trial(change)
        self.assertFalse((self.root / 'started').exists())

    def test_changed_mask_during_confirmation_refuses_launch(self):
        def change(_):
            os.environ['CUDA_VISIBLE_DEVICES'] = ''
            return True
        with self.assertRaisesRegex(v1.Error, 'changed'):
            self.trial(change)
        self.assertFalse((self.root / 'started').exists())

    def test_busy_slot_blocks_recheck_and_rebinding_before_probe(self):
        self.trial(lambda _: False)
        other = self.root / 'another'
        other.symlink_to(self.python)
        with builds.gpu_slot(True), store.open_project(self.folder) as project:
            with self.assertRaisesRegex(v1.Error, 'GPU is busy'):
                environments.check(project, 'cuda')
            with self.assertRaisesRegex(v1.Error, 'GPU is busy'):
                environments.connect(project, 'cuda', str(other))
            self.assertEqual(environments.show(project, 'cuda')['interpreter'], str(self.python))
        self.assertEqual((self.root / 'checks').read_text().splitlines(), ['reserved'])

    def test_cancel_before_acquisition_skips_the_launch_check(self):
        def cancel(kind, item):
            if kind == 'start':
                with store.open_project(self.folder) as project:
                    builds.cancel(project, item['run_id'])

        self.trial(lambda _: False)
        with builds.gpu_slot(True):
            result = v1.trial(self.folder, 'cancel', self.command, device='cuda', outputs=self.options['outputs'],
                              confirm=lambda _: True, on_event=cancel)
        self.assertEqual(result['state'], 'cancelled')
        self.assertEqual((self.root / 'checks').read_text().splitlines(), ['reserved'])
        self.assertFalse((self.root / 'started').exists())

    def test_fresh_probe_refuses_different_device_with_cuda_still_available(self):
        def event(kind, item):
            if kind == 'start':
                (self.root / 'changed').touch()
        failed = v1.trial(self.folder, 'base', self.command, confirm=lambda _: True, on_event=event, **self.options)
        self.assertEqual(failed['state'], 'failed')
        self.assertIn('changed', failed['problem'])
        self.assertFalse((self.root / 'started').exists())

    def test_cpu_only_torch_cannot_approve_a_cuda_trial(self):
        try:
            version = metadata.version('torch')
        except metadata.PackageNotFoundError:
            self.skipTest('Run in the isolated CPU-only PyTorch interpreter.')
        if not version.endswith('+cpu'):
            self.skipTest('Use only a CPU PyTorch wheel for this test.')
        with patch.dict(os.environ, {'CUDA_VISIBLE_DEVICES': ''}):
            with self.assertRaisesRegex(v1.Error, 'CUDA is not available'):
                v1.trial(self.folder, 'base', self.command, confirm=lambda _: self.fail('reached approval'),
                         **{**self.options, 'interpreter': sys.executable})
        with store.open_project(self.folder) as project:
            self.assertFalse(builds.runs(project))
            self.assertEqual(environments.show(project, 'cuda')['state'], 'failing')

    def test_cli_saveable_cuda_preview_without_an_interpreter(self):
        v1.initialize(self.folder, 'preview')
        made = run('script', '--device', 'cuda', '--preview', '--for-save', '--package', 'torch=2.5.1',
                   '--output', 'cases=cases.csv', '--environment', 'lab', self.folder, 'fit', '--', *self.command,
                   database=False)
        self.assertEqual(made.returncode, 0, made.stderr)
        receipt = self.root / 'declaration.json'
        receipt.write_text(made.stdout)
        bad = run('script', self.folder, '--from-preview', receipt, '--device', 'cpu')
        self.assertNotEqual(bad.returncode, 0)
        saved = run('script', self.folder, '--from-preview', receipt)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        step = json.loads((self.folder / 'steps/fit.json').read_text())
        self.assertEqual(step, json.loads(made.stdout)['definition'])
        self.assertEqual(step['run']['resources']['wall_hours'] * 3600, 60)
        self.assertEqual(json.loads((self.folder / 'environments/lab.json').read_text())['device'], 'cuda')
        self.assertFalse((self.root / 'checks').exists())

    def test_cli_trial_variant_and_committed_validation(self):
        def tu(*args):
            result = run(*args)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            return result.stdout

        output = tu('trial', '--cuda', self.python, '--use', 'torch', '--seconds', '15', '--yes', '--output',
                    'cases=cases.csv', self.folder, 'base', '--', *self.command)
        self.assertIn('Fixture GPU', output)
        self.assertIn('Fixture GPU', tu('vary', self.folder, 'base', 'candidate', '--replace', '1=2', '--yes'))
        for name in ('base', 'candidate'):
            step = json.loads((self.folder / 'steps' / (name + '.json')).read_text())
            self.assertTrue(step['run']['resources']['gpu'])
            self.assertEqual(step['run']['environment'], 'environments/cuda')
        env = json.loads((self.folder / 'environments/cuda.json').read_text())
        self.assertEqual((env['device'], env['packages']), ('cuda', {'torch': '2.5.1'}))
        for command in (['init', '-q'], ['add', 'fit.py', 'project'], ['commit', '-qm', 'fixture']):
            subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
                            '-c', 'commit.gpgsign=false', *command], cwd=self.root, check=True)
        checked = tu('check-trials', self.folder, 'steps/candidate', '--control', 'steps/base', '--build', '--yes')
        self.assertIn('File comparison matched', checked)
        with store.open_project(self.folder) as project:
            rows = builds.runs(project)
        self.assertEqual(sorted(row['scratch'] for row in rows), [False, False, True, True])
        self.assertTrue(all(row['environment']['found']['cuda']['device'] == 'Fixture GPU' for row in rows))
        self.assertTrue(all(row['state'] == 'succeeded' for row in rows))
        self.assertTrue(all(check == 'reserved' for check in (self.root / 'checks').read_text().splitlines()))

        # Turn both committed predictions into an ordinary study. Adding the evaluator must reuse them.
        (self.root / 'score.py').write_text("""import csv, json, pathlib, sys
_, name, first, second, output = sys.argv
with open(first if name == 'base' else second) as handle:
    row = next(csv.DictReader(handle))
value = dict(case=row['id'], metric='score', value=int(row['score']))
document = dict(format='tuldok_results_v1', benchmark='score', subject=name, commit='',
                produced='2026-12-26', values=[value])
pathlib.Path(output).write_text(json.dumps(document))
""")
        subjects = ['base', 'candidate']
        v1.script(self.folder, 'score', ['python', 'score.py', '{subject.name}', '{inputs.base}', '{inputs.candidate}',
                                        '{output}/values.json'], outputs={'results': 'values.json'}, device='cuda',
                  inputs={name: ('steps/' + name, 'cases') for name in subjects},
                  study=dict(subjects=[dict(name=name) for name in subjects], cases=dict(count=1),
                             metrics=[dict(id='score', title='Score', better='higher')]))
        subprocess.run(['git', 'add', 'score.py', 'project'], cwd=self.root, check=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
                        '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Add evaluator'], cwd=self.root, check=True)
        tu('build', self.folder, 'benchmarks/score', '--yes')
        with v1.Project(self.folder) as client:
            for i, subject in enumerate(subjects, 1):
                observed = client.call('values', benchmark='score', subject=subject)['rows']
                self.assertEqual([(r['case'], r['value']) for r in observed], [('first', i)])
            self.assertEqual(client.plan('benchmarks/score')['counts']['build'], 0)
        with store.open_project(self.folder) as project:
            rows = builds.runs(project)
        self.assertEqual(len(rows), 6)
        self.assertEqual([r['reference'] for r in rows[:2]], ['benchmarks/score'] * 2)

    def test_invalid_requests_leave_no_project(self):
        for invalid in (dict(device='auto'), dict(stdlib=True, use=[]), dict(use=['numpy']),
                        dict(extra_env={'CUDA_VISIBLE_DEVICES': ''})):
            with self.subTest(invalid=invalid), self.assertRaises(v1.Error):
                v1.trial(self.folder, 'base', self.command, confirm=lambda _: True, **{**self.options, **invalid})
            self.assertFalse(self.folder.exists())
