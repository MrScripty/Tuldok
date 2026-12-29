"""Independent fits can overlap only within a reviewed, bounded group."""
from pathlib import Path
import signal
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase, DATABASE, REPOSITORY
from test_tuldok_project_cli import run
from tuldok_project import builds, store

A, B = 'recipes/fit-a', 'recipes/fit-b'


class Limits(unittest.TestCase):
    def test_invalid_modes_before_confirmation(self):
        for options in [dict(recipe_jobs=n) for n in [True, 0, 5, 1.5, '2']] + [
                dict(recipe_jobs=2, scratch=True), dict(recipe_jobs=2, expect={}), dict(recipe_jobs=2, stop=lambda: False)]:
            with self.subTest(options=options), self.assertRaises(store.ProjectError):
                builds.execute('.', {}, confirm=self.fail, **options)
        for plan in [dict(sweep='s'), dict(continuation={'run': 'r'})]:
            with self.assertRaises(store.ProjectError):
                builds.execute('.', plan, confirm=self.fail, recipe_jobs=2)


@unittest.skipUnless(DATABASE, 'Use disposable PostgreSQL.')
class RecipeJobs(BuildCase):
    def prepare(self, hook=''):
        # Markers model a rendezvous outside the project, never a timing inference.
        self.write_code('train.py', (self.code/'train.py').read_text().replace('guess = 0.0', '''
from pathlib import Path
import time
assert os.environ['CUDA_VISIBLE_DEVICES'] in ('', '-1')
folder = Path('''+repr(str(self.temporary))+''')
name = 'b' if settings['scale'] == 0.5 else 'a'
(folder / name).touch()
deadline = time.monotonic() + 10
while not all((folder / arm).exists() for arm in 'ab'):
    assert time.monotonic() < deadline
    time.sleep(.02)
'''+hook+'''
guess = 0.0'''))
        self.commit('Make the fits meet during training.')

    def test_overlap_isolated_outputs_and_reuse(self):
        self.prepare()
        result = run('build', self.folder, A, B, '--yes', '--recipe-jobs', '2')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Up to 2 CPU recipes', result.stdout)
        a, b = self.products(A)[0], self.products(B)[0]
        self.assertNotEqual(a['directory'], b['directory'])
        (Path(a['directory'])/'weights.json').unlink()
        done = builds.execute(self.folder, self.plan(A, B), recipe_jobs=2, confirm=lambda _: True)
        self.assertTrue(done['ok'], done)
        self.assertEqual([r['reference'] for r in done['steps']], [A])
        self.assertEqual(self.products(B)[0]['run_id'], b['run_id'])

    def test_drains_other_training_and_stops_before_evaluation(self):
        self.edit('benchmarks/score', lambda d: d['subjects'].append(
            dict(name='fit-b', recipe=B, argument='{recipe}/weights.json')))
        self.prepare("if name == 'a': raise SystemExit(2)")
        done = builds.execute(self.folder, self.plan('benchmarks/score'), confirm=lambda _: True, recipe_jobs=2)
        self.assertFalse(done['ok'])
        self.assertEqual([(r['reference'], r['state']) for r in done['steps'][-2:]], [(A, 'failed'), (B, 'succeeded')])
        self.assertFalse(self.runs('benchmarks/score'))
        self.assertTrue(self.products(B))

    def test_edit_to_one_recipe_does_not_invalidate_its_sibling(self):
        self.prepare("""
if name == 'a':
    (folder/'buildable/code/settings/fit-a.json').write_text('{}')
    (folder/'edited').touch()
while not (folder/'edited').exists():
    assert time.monotonic() < deadline
    time.sleep(.02)
""")
        done = builds.execute(self.folder, self.plan(A, B), confirm=lambda _: True, recipe_jobs=2)
        self.assertTrue((self.temporary/'edited').exists())
        self.assertEqual([(r['reference'], r['state']) for r in done['steps'][-2:]], [(A, 'failed'), (B, 'succeeded')])
        self.assertFalse(self.products(A))
        self.assertTrue(self.products(B))

    def test_cancel_one_running_recipe(self):
        self.prepare("""
if name == 'a':
    time.sleep(30)
else:
    (folder/'ready').touch()
""")

        def cancel(kind, item):
            if kind == 'start' and item['reference'] == A:
                with self.opened() as project:
                    builds.cancel(project, item['run_id'])

        # Cancellation can prevent A reaching its command. B must not wait on that command.
        (self.temporary/'a').touch()
        done = builds.execute(self.folder, self.plan(A, B), confirm=lambda _: True, recipe_jobs=2, on_event=cancel)
        self.assertFalse(done['ok'])
        self.assertEqual([(r['reference'], r['state']) for r in done['steps'][-2:]], [(A, 'cancelled'), (B, 'succeeded')])
        self.assertTrue((self.temporary/'ready').exists())

    def test_preparation_failure_releases_waiting_sibling(self):
        def reject(kind, item):
            if kind == 'start' and item['reference'] == B:
                raise OSError('observer error')

        done = builds.execute(self.folder, self.plan(A, B), confirm=lambda _: True, recipe_jobs=2, on_event=reject)
        self.assertFalse(done['ok'])
        self.assertIn('observer error', done['steps'][-1]['problem'])
        self.assertEqual([r['state'] for r in self.runs(A)], ['succeeded'])
        self.assertEqual([r['state'] for r in self.runs(B)], ['failed'])

    def test_dependency_barrier_delivers_current_weights(self):
        self.edit(B, lambda d: d['run']['inputs'].update(parent={'from': A, 'output': 'weights'}))
        self.commit('Make the second trainer depend on the first.')
        done = builds.execute(self.folder, self.plan(B), confirm=lambda _: True, recipe_jobs=2)
        self.assertTrue(done['ok'], done)
        self.assertEqual(self.runs(B)[0]['inputs']['parent']['run_id'], self.products(A)[0]['run_id'])

    def test_device_barrier_without_device_access(self):
        self.edit(A, lambda d: d['run'].update(resources=dict(gpu=True)))
        self.commit('Select a GPU for one training job.')
        with patch.object(builds._Build, 'run_one', return_value=dict(state='succeeded')) as one:
            builds.execute(self.folder, self.plan(A, B), confirm=lambda _: True, recipe_jobs=2)
        self.assertEqual([c.args[0] for c in one.call_args_list if c.args[0] in (A, B)], [A, B])
        self.assertFalse(any(c.kwargs.get('group') for c in one.call_args_list))

    def test_interrupt_waits_for_both_trainers(self):
        self.prepare('time.sleep(60)')
        with subprocess.Popen([sys.executable, '-m', 'tuldok_project', 'build', str(self.folder), A, B,
                               '--yes', '--recipe-jobs', '2'], cwd=REPOSITORY, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True) as proc:
            try:
                deadline = time.monotonic() + 30
                while proc.poll() is None and time.monotonic() < deadline:
                    if all((self.temporary / arm).exists() for arm in 'ab'):
                        break
                    time.sleep(.05)
                else:
                    self.fail('Trainers did not overlap.')
                proc.send_signal(signal.SIGTERM)
                output, _ = proc.communicate(timeout=20)
            finally:
                if proc.poll() is None:
                    proc.kill()
        self.assertEqual(proc.returncode, 1, output)
        for ref in (A, B):
            self.assertEqual([r['state'] for r in self.runs(ref)], ['cancelled'], output)
            self.assertFalse(self.products(ref))
