"""The normal project CLI discovers the same inert, database-free context reader."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import test_tuldok_project_saved_comparison as fixtures


# A fresh interpreter must fail, not silently fall back, if a dispatch imports
# database support. This also covers --help, before any report is requested.
_GUARDED_MODULE = '''
import importlib.abc
import runpy
import sys
class NoDatabase(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "tuldok_project.store" or fullname == "database" or fullname.startswith("psycopg"):
            raise AssertionError("database dependency imported: " + fullname)
sys.meta_path.insert(0, NoDatabase())
module, *args = sys.argv[1:]
sys.argv = [module, *args]
runpy.run_module(module, run_name="__main__")
'''


class CaseContextCLITests(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.SavedComparisonTests('test_nested_git_citations_and_clear_unknowns')
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def call(self, args, *, module='tuldok_project'):
        return subprocess.run([sys.executable, '-c', _GUARDED_MODULE, module, *args],
                              cwd=Path(__file__).resolve().parents[1],
                              env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1',
                                   'TULDOK_DATABASE_URL': 'invalid://must-not-connect'},
                              capture_output=True, text=True)

    def selection(self):
        return [str(self.f.project), '--revision', self.f.revision,
                '--benchmark', 'short', '--subject', 'fit']

    def pair(self, args):
        normal = self.call(['case-context', *args])
        standalone = self.call(args, module='tuldok_project.case_context')
        self.assertEqual(normal.returncode, standalone.returncode)
        self.assertEqual(normal.stderr, standalone.stderr)
        self.assertEqual(normal.stdout, standalone.stdout)
        return normal

    def test_help_discovers_context_without_database_imports(self):
        top = self.call(['--help'])
        self.assertEqual(top.returncode, 0, top.stderr)
        self.assertIn('case-context', top.stdout)
        context = self.call(['case-context', '--help'])
        self.assertEqual(context.returncode, 0, context.stderr)
        for flag in ('--revision', '--benchmark', '--subject'):
            self.assertIn(flag, context.stdout)
        self.assertIn('never infer scientific sampling', context.stdout)

    def test_success_has_identical_versioned_json_and_no_project_writes(self):
        before = self.f.git('status', '--porcelain', '--untracked-files=all')
        result = self.pair(self.selection())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        report = json.loads(result.stdout)
        self.assertEqual(report['format'], 'tuldok_case_context_v1')
        self.assertEqual(report['revision'], self.f.revision)
        self.assertFalse(report['scientific_verification'])
        self.assertEqual(set(report['sampling'].values()), {'unknown'})
        self.assertEqual(self.f.git('status', '--porcelain', '--untracked-files=all'), before)

    def test_missing_revision_and_subject_return_identical_typed_refusals(self):
        for flag, value, code in (('--revision', 'f' * 40, 'unknown-commit'),
                                  ('--subject', 'missing', 'not-found')):
            with self.subTest(flag=flag):
                args = self.selection()
                args[args.index(flag) + 1] = value
                result = self.pair(args)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr, '')
                self.assertEqual(json.loads(result.stdout)['error']['code'], code)
                self.assertNotIn(str(self.f.project), result.stdout)

    def test_malformed_committed_card_has_same_typed_refusal(self):
        doc = self.f.definition('short')
        doc['card'] = 'notes/\ud800.md'
        self.f.write('benchmarks/short.json', doc)
        self.f.revision = self.f.commit()
        result = self.pair(self.selection())
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, '')
        self.assertEqual(json.loads(result.stdout)['error']['code'], 'invalid')

    def test_required_arguments_and_unknown_options_are_usage_errors(self):
        for module, prefix in (('tuldok_project', ['case-context']),
                               ('tuldok_project.case_context', [])):
            for args in ([], [*self.selection(), '--build'], [*self.selection(), '--json']):
                with self.subTest(module=module, args=args):
                    result = self.call([*prefix, *args], module=module)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, '')
                    self.assertNotIn('Traceback', result.stderr)


if __name__ == '__main__':
    unittest.main()
