"""Trial CLI outcomes distinguish unstarted, failed, and stopped work."""
from contextlib import nullcontext, redirect_stderr, redirect_stdout
import importlib.util
from io import StringIO
from pathlib import Path
import shlex
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tuldok_project import __main__ as cli, v1

ROOT = Path(__file__).resolve().parents[1]


class TrialDeclineCli(unittest.TestCase):
    def test_actual_trial_review_distinguishes_no_launch_from_recorded_failure(self):
        target, ident = 'steps/baseline', 'a' * 32
        step = dict(target=target, environment='environments/cpu',
                    definition={'run': {'outputs': {'cases': {'path': 'cases.csv', 'role': 'file'}}}})
        project = SimpleNamespace(definition_record=lambda _ref: {'document': step['definition']})
        runtime = {'interpreter': '/already-selected/python', 'python': '3.12', 'packages': {},
                   'device': 'cpu', 'found': {'packages': {}}}

        class Plan(dict):
            review = 'exact-plan'
            working_sources = {target: {'files': ['fit.py']}}

        reviewed = Plan(counts={'build': 1}, steps=[
            {'reference': target, 'action': 'build', 'limits': {'wall_seconds': 60, 'disk_bytes': 1}},
        ])
        launched = []
        decisions = []
        item = dict(reference=target, subject='', run_id=ident, state='failed', seconds=3.0,
                    problem='The synthetic run failed.')
        log = dict(text='', offset=0, size=0, skipped=0)

        def execute(_folder, plan, *, confirm, on_event, **_options):
            self.assertIs(plan, reviewed)
            ok = confirm(plan)
            decisions.append(ok)
            if not ok:
                return {'confirmed': False}
            # The existing run events are simulated; do not start an interpreter.
            launched.append(ident)
            on_event('start', item)
            on_event('end', item)
            return {'confirmed': True, 'steps': [item]}

        details = item | dict(id=ident, directory='/synthetic', product=None)
        builds = SimpleNamespace(opened=lambda *_a, **_kw: nullcontext(project), execute=execute,
                                 run_details=lambda *_a: details, read_log=lambda *_a, **_kw: log)
        environment = SimpleNamespace(ensure_connected=lambda *_a: runtime, show=lambda *_a: runtime)
        plan = SimpleNamespace(review=lambda *_a, **_kw: reviewed, require_unblocked=lambda _plan: None)

        # Load the exact trial execution module with injected local-only collaborators;
        # neither the runner nor PostgreSQL is imported or started.
        module_spec = importlib.util.spec_from_file_location('tuldok_project._trial_cli_fixture',
                                                             ROOT / 'tuldok_project/trials.py')
        execution = importlib.util.module_from_spec(module_spec)
        with patch('tuldok_project.builds', builds, create=True), \
                patch('tuldok_project.environments', environment, create=True), \
                patch('tuldok_project.plan', plan, create=True), \
                patch('tuldok_project.run_limits', SimpleNamespace(GB=10**9), create=True), \
                patch('tuldok_project.store', SimpleNamespace(), create=True):
            module_spec.loader.exec_module(execution)

        states = []

        def trial(folder, name, argv, *, confirm, on_event, **opts):
            self.assertEqual((folder, name, argv), ('--study', 'baseline', ['python', 'fit.py', '{output}']))
            answer = execution.execute(folder, step, interpreter=None, variables=opts['extra_env'],
                                       confirm=confirm, dsn=None, on_event=on_event)
            states.append((answer['state'], answer['run']))
            return answer

        args = cli._parser().parse_args(['trial', '--output', 'cases=cases.csv', '--',
                                        '--study', 'baseline', 'python', 'fit.py', '{output}'])
        with patch.object(v1, 'trial', trial), patch.object(cli, '_plan_lines', return_value=()):
            with (patch.object(cli.sys, 'stdin', StringIO('')), redirect_stdout(StringIO()) as out,
                  redirect_stderr(StringIO()) as err):
                self.assertEqual(cli._trial(args, {}), 1)
            self.assertEqual(states, [('declined', None)])
            self.assertEqual(launched, [])
            self.assertNotIn(ident, out.getvalue() + err.getvalue())
            self.assertIn('Standard input ended before confirmation.', err.getvalue())
            self.assertIn('Saved steps/baseline. No run started.', err.getvalue())
            self.assertNotIn('retrying', err.getvalue())
            commands = [line for line in err.getvalue().splitlines() if line.startswith('tu ')]
            self.assertEqual(commands, ['tu plan ./--study steps/baseline --scratch'])
            parsed = cli._parser().parse_args(shlex.split(commands[0])[1:])
            self.assertEqual((parsed.command, parsed.folder, parsed.targets, parsed.scratch),
                             ('plan', './--study', [target], True))

            with (patch.object(cli.sys, 'stdin', StringIO('y\n')), redirect_stdout(StringIO()) as out,
                  redirect_stderr(StringIO()) as err):
                self.assertEqual(cli._trial(args, {}), 1)
            self.assertEqual(states[-1], ('failed', ident))
            self.assertEqual(launched, [ident])
            self.assertIn(f'start  {target}  run {ident}', out.getvalue())
            self.assertIn(f'end    {target}  run {ident}  failed', out.getvalue())
            self.assertEqual(err.getvalue().splitlines()[-1], f'tu run ./--study {ident} --logs')
            self.assertNotIn('retry', err.getvalue())
            self.assertEqual(decisions, [False, True])

    def test_recorded_stops_offer_exact_read_only_inspection_not_retry(self):
        parser = cli._parser()
        target = 'steps/baseline'
        folder = "-study's archive"
        run = 'a1' * 16
        trial = parser.parse_args(['trial', '--output', 'cases=cases.csv', '--',
                                   folder, 'baseline', 'python', 'fit.py', '{output}'])
        variant = parser.parse_args(['vary', '--', folder, 'baseline', 'second'])

        def terminal(args, state, **data):
            outcome = dict(target=target, state=state, problem='Synthetic stopped run.', outputs={},
                           seconds=60, stdout=None, stderr=None, **data)
            with (patch.object(v1, 'trial', return_value=outcome),
                  patch.object(v1, 'vary', return_value=outcome),
                  patch.object(cli, '_ask', side_effect=AssertionError('No confirmation for a recorded result.')),
                  redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err):
                self.assertEqual(cli._trial(args, {}), 1)
            self.assertEqual(out.getvalue(), '')
            return err.getvalue()

        for state, args in [('timed-out', trial), ('cancelled', variant), ('failed', variant),
                            ('over-disk', trial), ('unknown', trial)]:
            with self.subTest(state=state):
                lines = terminal(args, state, run=run).splitlines()
                self.assertEqual(len(lines), 2, lines)
                lead, command = lines
                self.assertIn('Saved steps/baseline.', lead)
                self.assertIn('Inspect', lead)
                if state == 'unknown':
                    self.assertIn('unknown', lead)
                    self.assertNotIn('stopped', lead)
                argv = shlex.split(command)
                self.assertEqual(argv, ['tu', 'run', './' + folder, run, '--logs'])
                read = parser.parse_args(argv[1:])
                self.assertEqual((read.command, read.folder, read.run), ('run', './' + folder, run))
                self.assertTrue(read.logs)
                self.assertFalse(read.rebind)
                self.assertIsNone(read.on_conflict)

        generic = 'Saved steps/baseline. Review the project runs before starting more work.\n'
        for state, data in [
            ('timed-out', {}), ('timed-out', {'run': None}), ('timed-out', {'run': 'a1' * 8}),
            ('cancelled', {'run': run.upper()}), ('cancelled', {'run': run + '\n'}),
            ('cancelled', {'run': 42}), ('failed', {'run': run[:8]}), ('unknown', {'run': None}),
            ('over-disk', {'run': run + '; false'}), ('unexpected', {'run': run}),
        ]:
            with self.subTest(state=state, data=data):
                self.assertEqual(terminal(trial, state, **data), generic)
        trial.folder = 'unsafe\npath'
        self.assertEqual(terminal(trial, 'failed', run=run), generic)


if __name__ == '__main__':
    unittest.main()
