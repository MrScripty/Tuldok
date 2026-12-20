"""Wiring of the local proposal interface; no managed profile or project writes."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import types
import unittest
from unittest.mock import patch

import tuldok_project
from tuldok_project import __main__ as cli, v1


REV = 'a' * 40
NEW = 'b' * 40
PREVIEW = ('decision-proposal', 'preview', 'project', '--revision', REV,
           '--question', 'Which test café?', '--rationale', 'The baseline is retained.',
           '--next-test', 'Review an independent sample.', '--rule', 'notes/rule.json',
           '--evidence', 'project', 'notes/result.json', '--input', 'code', 'data/cal.csv',
           '--input', 'code', 'data/eval.csv')
OPEN = ('decision-proposal', 'open', 'project', 'decision.json',
        '--revision', REV, '--compare-to', NEW)


class DecisionProposalSurface(unittest.TestCase):
    def invoke(self, args):
        # An ASCII-only destination is sufficient to represent every returned JSON.
        raw = io.BytesIO()
        out = io.TextIOWrapper(raw, encoding='ascii', errors='strict')
        stderr = io.StringIO()
        with redirect_stdout(out), redirect_stderr(stderr), patch.object(
                cli, '_database_command', side_effect=AssertionError('opened managed surface')):
            status = cli.main(args)
        out.flush()
        return status, json.loads(raw.getvalue()), stderr.getvalue()

    def test_preview_passes_only_declared_selectors_and_keeps_utf8_json(self):
        with patch.object(v1, 'preview_decision_proposal', return_value={'question': 'café'}) as preview:
            self.assertEqual(self.invoke(PREVIEW), (0, {'question': 'café'}, ''))
        preview.assert_called_once_with(
            'project', revision=REV, question='Which test café?', rationale='The baseline is retained.',
            next_test='Review an independent sample.', rule='notes/rule.json',
            evidence=[{'scope': 'project', 'path': 'notes/result.json'}],
            inputs=[{'scope': 'code', 'path': 'data/cal.csv'}, {'scope': 'code', 'path': 'data/eval.csv'}])

    def test_open_forwards_exact_note_and_revision_without_rewriting_changed_result(self):
        report = {'state': 'changed', 'scientific_verification': False}
        with patch.object(v1, 'open_decision_proposal', return_value=report) as reopen:
            self.assertEqual(self.invoke(OPEN), (0, report, ''))
        reopen.assert_called_once_with('project', 'decision.json', revision=REV, compare_to=NEW)

    def test_invalid_or_missing_selections_are_usage_errors(self):
        for args in (PREVIEW[:-6], OPEN + ('--build',), OPEN + ('--approve',),
                     OPEN + ('--database-url', 'no-db'), OPEN + ('--output', 'do-not-write')):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as found:
                cli.main(args)
            self.assertEqual(found.exception.code, 2)

    def test_cli_refusal_does_not_echo_foreign_text_paths_or_traces(self):
        with patch.object(v1, 'open_decision_proposal',
                          side_effect=v1.Error('/private/profile/secret.txt', 'unknown-commit')):
            self.assertEqual(self.invoke(OPEN), (1, {'error': {'code': 'unknown-commit'}}, ''))

    def test_v1_callers_share_core_and_map_typed_errors(self):
        core = types.SimpleNamespace()

        class Refused(ValueError):
            code = 'stale'

        core.Refused = Refused
        forwarded = []

        def preview(directory, **selection):
            forwarded.append((directory, selection))
            return {'scientific_verification': False}

        def reopen(directory, note, **selection):
            forwarded.append((directory, note, selection))
            raise Refused('/private/profile/secret.txt')

        core.preview, core.reopen = preview, reopen
        chosen = dict(revision=REV, question='Research question', rationale='Why now',
                      next_test='Investigate', rule='notes/rule.json',
                      evidence=[{'scope': 'project', 'path': 'evidence.json'}],
                      inputs=[{'scope': 'code', 'path': 'data.csv'}])
        with patch.object(tuldok_project, 'decision_proposal', core, create=True):
            self.assertEqual(v1.preview_decision_proposal('project', **chosen), {'scientific_verification': False})
            with self.assertRaises(v1.Error) as found:
                v1.open_decision_proposal('project', 'decision.json', revision=REV)
        self.assertEqual(forwarded, [('project', chosen), ('project', 'decision.json',
                                                          {'revision': REV, 'compare_to': None})])
        self.assertEqual(found.exception.code, 'stale')
        self.assertNotIn('secret', str(found.exception))


if __name__ == '__main__':
    unittest.main()
