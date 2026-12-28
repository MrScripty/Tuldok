"""Local parallel benchmark runs keep per-subject supervision, approval and reuse."""
from pathlib import Path
import signal
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase, DATABASE, REPOSITORY
from test_tuldok_project_cli import run
from tuldok_project import builds, cpu_evaluations, store

TARGET = 'benchmarks/score'


class Limits(unittest.TestCase):
    def test_invalid_modes_never_reach_confirmation(self):
        for change in [dict(evaluation_jobs=n) for n in (0, True, 5, 2.5, '2')] + [
                dict(evaluation_jobs=2, stop=lambda: False), dict(evaluation_jobs=2, expect={}),
                dict(evaluation_jobs=2, scratch=True)]:
            with self.assertRaises(store.ProjectError):
                builds.execute('.', {}, confirm=self.fail, **change)


@unittest.skipUnless(DATABASE, 'Use disposable PostgreSQL.')
class EvaluationJobs(BuildCase):
    def setup_panel(self, hook=''):
        self.edit(TARGET, lambda d: d['subjects'].extend(
            dict(name=name, argument='constant:1') for name in ['third', 'fourth']))
        code = (self.code / 'score.py').read_text()
        self.write_code('score.py', code.replace("common.before('score')", """
from pathlib import Path
assert os.environ['CUDA_VISIBLE_DEVICES'] in ('', '-1')
folder = Path(""" + repr(str(self.temporary)) + """)
(folder / arguments.name).touch()
""" + hook))
        self.commit('Set up four CPU comparisons.')

    def test_overlap_and_selective_reuse(self):
        # Both members must enter together. No later pair may start until both finish.
        self.setup_panel("""
if arguments.name in ('zero', 'fit-a'):
    deadline = time.monotonic() + 10
    while not all((folder / name).exists() for name in ('zero', 'fit-a')):
        assert time.monotonic() < deadline
        time.sleep(.02)
    assert not (folder / 'third').exists()
    (folder / (arguments.name + '.done')).touch()
else:
    assert all((folder / (name + '.done')).exists() for name in ('zero', 'fit-a'))
""")
        result = run('build', self.folder, TARGET, '--yes', '--evaluation-jobs', '2')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Up to 2 CPU evaluations', result.stdout)
        before = {r['subject']: r for r in self.products(TARGET)}
        self.assertEqual(len(before), 4)
        self.assertEqual(len({r['directory'] for r in before.values()}), 4)
        (Path(before['third']['directory']) / 'values.json').unlink()
        again = builds.execute(self.folder, self.plan(TARGET), confirm=lambda _: True, evaluation_jobs=2)
        self.assertTrue(again['ok'], again)
        self.assertEqual([s['subject'] for s in again['steps']], ['third'])

    def test_failed_subject_drains_sibling_then_stops(self):
        self.setup_panel("if arguments.name == 'zero': raise SystemExit(2)")
        done = builds.execute(self.folder, self.plan(TARGET), confirm=lambda _: True, evaluation_jobs=2)
        self.assertFalse(done['ok'])
        self.assertEqual([(s['subject'], s['state']) for s in done['steps'] if s['reference'] == TARGET],
                         [('fit-a', 'succeeded'), ('zero', 'failed')])
        self.assertFalse((self.temporary / 'third').exists())
        self.assertEqual([r['subject'] for r in self.products(TARGET)], ['fit-a'])

    def test_cancel_one_subject_without_cancelling_its_neighbor(self):
        self.setup_panel("if arguments.name == 'zero': time.sleep(15)")

        def cancel(kind, item):
            if kind == 'start' and item['subject'] == 'zero':
                with self.opened() as project:
                    builds.cancel(project, item['run_id'])

        done = builds.execute(self.folder, self.plan(TARGET), confirm=lambda _: True, evaluation_jobs=2,
                              on_event=cancel)
        self.assertFalse(done['ok'])
        self.assertEqual([(s['subject'], s['state']) for s in done['steps'] if s['reference'] == TARGET],
                         [('fit-a', 'succeeded'), ('zero', 'cancelled')])
        self.assertFalse((self.temporary / 'third').exists())
        self.assertEqual([r['subject'] for r in self.products(TARGET)], ['fit-a'])

    def test_edit_while_scoring_rejects_both_outputs(self):
        self.setup_panel("""
deadline = time.monotonic() + 10
while not all((folder / name).exists() for name in ('zero', 'fit-a')):
    assert time.monotonic() < deadline
    time.sleep(.02)
if arguments.name == 'fit-a':
    (folder / 'buildable/code/score.py').write_text('# revised evaluator')
    (folder / 'edited').touch()
while not (folder / 'edited').exists():
    assert time.monotonic() < deadline
    time.sleep(.02)
""")
        done = builds.execute(self.folder, self.plan(TARGET), confirm=lambda _: True, evaluation_jobs=2)
        self.assertTrue((self.temporary / 'edited').exists())
        self.assertFalse(done['ok'])
        self.assertEqual([s['state'] for s in done['steps'] if s['reference'] == TARGET], ['failed', 'failed'])
        self.assertFalse(self.products(TARGET))

    def test_interrupt_drains_only_admitted_group(self):
        self.setup_panel('time.sleep(60)')
        with subprocess.Popen([sys.executable, '-m', 'tuldok_project', 'build', str(self.folder), TARGET,
                               '--yes', '--evaluation-jobs', '2'], cwd=REPOSITORY,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as proc:
            try:
                deadline = time.monotonic() + 30
                while proc.poll() is None and time.monotonic() < deadline:
                    if all((self.temporary / name).exists() for name in ('zero', 'fit-a')):
                        break
                    time.sleep(.05)
                else:
                    self.fail('No overlap.')
                proc.send_signal(signal.SIGTERM)
                output, _ = proc.communicate(timeout=20)
            finally:
                if proc.poll() is None:
                    proc.kill()
        self.assertEqual(proc.returncode, 1, output)
        self.assertEqual([r['state'] for r in self.runs(TARGET)], ['cancelled', 'cancelled'], output)
        self.assertFalse(self.products(TARGET))

    def test_gpu_benchmark_stays_sequential(self):
        self.setup_panel()
        self.edit(TARGET, lambda d: d['run'].update(resources=dict(gpu=True)))
        self.commit('Request GPU evaluation.')
        # Stop before any launch, including the simulated device check.
        made = self.plan(TARGET)
        with patch.object(cpu_evaluations, 'run', side_effect=AssertionError), \
             patch.object(builds._Build, 'run_one', return_value=dict(state='succeeded')) as single:
            builds.execute(self.folder, made, confirm=lambda _: True, evaluation_jobs=2)
        self.assertEqual(sum(c.args[0] == TARGET for c in single.call_args_list), 4)
