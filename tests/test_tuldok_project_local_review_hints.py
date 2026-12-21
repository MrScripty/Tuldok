"""Generated local review commands preserve exact operands and do not confer approval."""
from contextlib import nullcontext, redirect_stdout
from io import StringIO
import shlex
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tuldok_project import __main__ as cli, operations, v1


class LocalReviewHints(unittest.TestCase):
    run_id = 'c' * 32
    project_id = 'a' * 32

    def test_review_hints_reparse_same_project_and_operand_without_authorizing_work(self):
        parser = cli._parser()
        project = SimpleNamespace(project_id=self.project_id)
        made = {'targets': ['steps/baseline'], 'every': False, 'review': 'd' * 64}
        review = dict(format='tuldok_trial_review_v1', project=self.project_id,
                      run=self.run_id, plan='e' * 64, checksum='f' * 64)
        comparison = dict(plan=made, review=review, notes=[], trials=[], assessments=[],
                          coverage={'final': 'omitted'}, state='needs-build')
        finished = dict(stdout=None, stderr=None, outputs={}, state='succeeded', run=self.run_id)
        builds = SimpleNamespace(opened=Mock(side_effect=lambda *_a, **_kw: nullcontext(project)),
                                 execute=Mock(side_effect=AssertionError('no execution during a preview')))
        plan = SimpleNamespace(review=Mock(return_value=made))
        replay = SimpleNamespace(check_trials=Mock(return_value=comparison))
        profiles = (
            ('--study', '--review', './--study', './--review'),
            ('--study', 'review file.json', './--study', 'review file.json'),
            ('project', '--review', 'project', './--review'),
            ('project', 'review.json', 'project', 'review.json'),
            ('/local/project dir', '/local/review file.json', '/local/project dir', '/local/review file.json'),
        )

        def observe(action, args):
            with redirect_stdout(StringIO()) as captured:
                self.assertEqual(action(args), 0)
            commands = [line for line in captured.getvalue().splitlines() if line.startswith('tu ')]
            self.assertEqual(len(commands), 1)
            return commands[0]

        with patch('tuldok_project.builds', builds, create=True), patch('tuldok_project.plan', plan, create=True), \
                patch('tuldok_project.replay', replay, create=True), \
                patch.object(v1, 'trial', return_value=finished) as trial, patch.object(cli, '_plan_lines', return_value=()), \
                patch.object(cli, '_print_comparison'), patch.object(cli, '_write_comparison') as save:
            for folder, receipt, rendered_folder, rendered_receipt in profiles:
                with self.subTest(folder=folder, receipt=receipt):
                    with patch('os.path.lexists', return_value=False):
                        args = parser.parse_args(['plan', '--save-review=' + receipt, '--', folder, 'steps/baseline'])
                        build = observe(lambda a: cli._plan(project, a), args)
                        self.assertEqual(build, shlex.join(['tu', 'build', rendered_folder, '--review', rendered_receipt]))
                        selected = parser.parse_args(shlex.split(build)[1:])
                        self.assertEqual((selected.folder, selected.review, selected.targets, selected.yes),
                                         (rendered_folder, rendered_receipt, [], False))
                        save.assert_called_with(receipt, dict(format=operations.BUILD_REVIEW_FORMAT,
                                                project=self.project_id, targets=made['targets'], every=False,
                                                recover=False, review=made['review']), label='build review')

                        args = parser.parse_args(['check-trials', '--save-review=' + receipt, '--', folder, self.run_id])
                        follow = observe(lambda a: cli._comparison(a, 'fake-profile'), args)
                        self.assertEqual(follow, shlex.join(['tu', 'check-trials', rendered_folder,
                                                             '--review', rendered_receipt, '--build']))
                        selected = parser.parse_args(shlex.split(follow)[1:])
                        self.assertEqual((selected.folder, selected.review, selected.run, selected.build, selected.yes),
                                         (rendered_folder, rendered_receipt, None, True, False))
                        save.assert_called_with(receipt, review, label='trial review')

                    argv = ['python', 'fit.py', '{output}']
                    args = parser.parse_args(['trial', '--output', 'cases=cases.csv', '--', folder, 'baseline', *argv])
                    inspect = observe(lambda a: cli._trial(a, {}), args)
                    self.assertEqual(inspect, shlex.join(['tu', 'check-trials', rendered_folder, self.run_id]))
                    selected = parser.parse_args(shlex.split(inspect)[1:])
                    self.assertEqual((selected.folder, selected.run, selected.build, selected.yes),
                                     (rendered_folder, self.run_id, False, False))
                    self.assertEqual(trial.call_args.args, (folder, 'baseline', argv))
            builds.execute.assert_not_called()
            self.assertEqual(save.call_count, len(profiles) * 2)
            self.assertEqual(trial.call_count, len(profiles))


if __name__ == '__main__':
    unittest.main()
