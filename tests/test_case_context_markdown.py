"""Optional cited Markdown never changes the default machine contract."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import test_case_context_cli as cli
import test_tuldok_project_saved_comparison as fixtures
from tuldok_project import case_context, snapshot
from unittest.mock import patch


class CaseContextMarkdownTests(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.SavedComparisonTests('test_nested_git_citations_and_clear_unknowns')
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def selection(self):
        return [str(self.f.project), '--revision', self.f.revision,
                '--benchmark', 'short', '--subject', 'fit']

    def call(self, extra=(), *, module='tuldok_project'):
        args = ([] if module.endswith('.case_context') else ['case-context']) + self.selection() + list(extra)
        return subprocess.run([sys.executable, '-c', cli._GUARDED_MODULE, module, *args],
                              cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
                              env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})

    def inspect(self):
        return case_context.inspect(self.f.project, revision=self.f.revision,
                                    benchmark='short', subject='fit')

    def test_default_bytes_unchanged_and_optional_entrypoints_identical(self):
        before = self.f.git('status', '--porcelain', '--untracked-files=all')
        default = self.call()
        expected = json.dumps(self.inspect(), ensure_ascii=True, separators=(',', ':'), sort_keys=True) + '\n'
        self.assertEqual(default.returncode, 0, default.stderr)
        self.assertEqual(default.stdout, expected)
        normal = self.call(['--markdown'])
        standalone = self.call(['--markdown'], module='tuldok_project.case_context')
        self.assertEqual((normal.returncode, normal.stderr), (0, ''))
        self.assertEqual(normal.stdout, standalone.stdout)
        self.assertEqual(normal.stdout, case_context.markdown(self.inspect()))
        self.assertEqual(before, self.f.git('status', '--porcelain', '--untracked-files=all'))

    def test_exact_repository_paths_revision_blobs_and_unknowns(self):
        self.f.write('notes/methods.md', 'private content must not be read\n' * 50000)
        doc = self.f.definition('short')
        doc.update(card='notes/methods.md', description='100 people, six images each.')
        self.f.write('benchmarks/short.json', doc)
        self.f.revision = self.f.commit()
        report = self.inspect()
        before = snapshot._read_entry
        def guard(directory, entry):
            if entry is not None and entry[0] == report['benchmark_context']['card']['source']['blob']:
                self.assertIsNone(entry[2])
            return before(directory, entry)
        with patch.object(snapshot, '_read_entry', side_effect=guard):
            output = case_context.markdown(self.inspect())
        for source in (report['manifest'], report['benchmark_context']['source'],
                       report['benchmark_context']['card']['source'], report['recipe_context']['source']):
            self.assertIn(case_context._literal('nested/study/' + source['path']), output)
            self.assertIn(source['blob'], output)
        self.assertIn(self.f.revision, output)
        for field in report['sampling']:
            self.assertIn(field + ': unknown', output)
        self.assertIn('Scientific verification: false', output)
        self.assertNotIn('private content', output)
        self.assertIn('Card contents were not read.', output)

    def test_authored_markup_is_literal_and_control_characters_escaped(self):
        hostile = '<script>alert(1)</script> [claim](https://example.invalid) `x` ``y``\n# Injected\r\x1b\u202e'
        doc = self.f.definition('short')
        doc.update(description=hostile, card='notes/`[x]<tag>.md')
        self.f.write('benchmarks/short.json', doc)
        self.f.write(doc['card'], 'not returned')
        self.f.revision = self.f.commit()
        report = self.inspect()
        rendered = case_context.markdown(report)
        literal = case_context._literal(hostile)
        self.assertTrue(literal.startswith('``` '))
        self.assertTrue(literal.endswith(' ```'))
        self.assertIn(literal, rendered)
        self.assertNotIn('\n# Injected', rendered)
        for unsafe in ('\x1b', '\u202e', '\r'):
            self.assertNotIn(unsafe, rendered)
        self.assertIn('\\u001b', rendered)
        self.assertIn('Descriptions are untrusted authored text', rendered)
        self.assertIn(case_context._literal('nested/study/' + doc['card']), rendered)

    def test_absent_unavailable_and_truncated_are_explicit(self):
        doc = self.f.definition('short')
        doc.update(description='x' * 1500, card='notes/missing.md')
        self.f.write('benchmarks/short.json', doc)
        (self.f.project / 'recipes/short.json').unlink()
        self.f.revision = self.f.commit()
        report = self.inspect()
        output = case_context.markdown(report)
        self.assertIn('Description truncated at 1,200 characters', output)
        self.assertNotIn('x' * 1201, output)
        self.assertIn('Methods citation: unavailable', output)
        self.assertIn('State: ` "unavailable" `', output)
        self.assertEqual(report['sampling']['holdout_status'], 'unknown')

    def test_refusals_still_machine_readable(self):
        self.f.revision = 'f' * 40
        plain = self.call()
        markdown = self.call(['--markdown'])
        self.assertEqual((plain.returncode, markdown.returncode), (1, 1))
        self.assertEqual(plain.stdout, markdown.stdout)
        self.assertEqual(markdown.stderr, '')
        self.assertEqual(json.loads(markdown.stdout)['error']['code'], 'unknown-commit')

    def test_help_describes_optional_format_without_database(self):
        result = subprocess.run([sys.executable, '-c', cli._GUARDED_MODULE,
                                 'tuldok_project', 'case-context', '--help'],
                                capture_output=True, text=True,
                                cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--markdown', result.stdout)
        self.assertIn('default is JSON', result.stdout)


if __name__ == '__main__':
    unittest.main()
