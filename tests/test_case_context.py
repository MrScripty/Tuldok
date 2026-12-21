"""Small authored context is pinned, inert and distinct from verified sampling."""
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from test_tuldok_project_saved_comparison import SavedComparisonTests
from tuldok_project import case_context, snapshot


class CaseContextTests(unittest.TestCase):
    def setUp(self):
        self.f = SavedComparisonTests('test_nested_git_citations_and_clear_unknowns')
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def context(self, **changes):
        args = dict(revision=self.f.revision, benchmark='short', subject='fit')
        args.update(changes)
        return case_context.inspect(self.f.project, **args)

    def define(self, **changes):
        doc = self.f.definition('short')
        doc.update(changes)
        self.f.write('benchmarks/short.json', doc)
        self.f.revision = self.f.commit()

    def test_absent_is_unknown_not_holdout(self):
        report = self.context()
        self.assertEqual(report['benchmark_context']['cases']['declaration'], {'count': 64})
        self.assertEqual(report['benchmark_context']['description_state'], 'absent')
        self.assertEqual(set(report['sampling'].values()), {'unknown'})
        self.assertFalse(report['scientific_verification'])

    def test_nested_people_examples_are_authored_not_parsed(self):
        text = '100 held-out people, each with 6 augmented images: 600 cases.'
        self.define(description=text, cases={'count': 600, 'dataset': 'datasets/people', 'split': 'heldout'})
        report = self.context()
        ctx = report['benchmark_context']
        self.assertEqual(ctx['authored_description'], text)
        self.assertEqual(ctx['description_state'], 'declared-unverified')
        self.assertEqual(ctx['cases']['declaration']['split'], 'heldout')
        self.assertEqual(report['sampling']['independent_unit'], 'unknown')

    def test_locates_repository_once_for_definitions_and_optional_metadata(self):
        for has_cards in (False, True):
            with self.subTest(has_cards=has_cards):
                if has_cards:
                    self.define(card='notes/evaluation.md')
                    self.f.write('notes/evaluation.md', 'Not read by context.')
                    recipe = self.f.project / 'recipes/short.json'
                    self.f.write('recipes/short.json', {
                        **json.loads(recipe.read_text()), 'card': 'notes/method.md'})
                    self.f.write('notes/method.md', 'Not read by context.')
                    self.f.revision = self.f.commit()
                with (patch.object(snapshot, '_repository', wraps=snapshot._repository) as locate,
                      patch.object(snapshot, '_read_blob', wraps=snapshot._read_blob) as blobs):
                    report = self.context()
                locate.assert_called_once()
                # The same three bounded document bodies; cards contribute only Git metadata.
                self.assertEqual(blobs.call_count, 3)
                for kind, path in [('benchmark_context', 'notes/evaluation.md'),
                                   ('recipe_context', 'notes/method.md')]:
                    card = report[kind]['card']
                    if has_cards:
                        self.assertEqual(card, {'state': 'available', 'reference': path, 'content_returned': False,
                                               'source': {'path': path, 'blob': self.f.git(
                                                   'rev-parse', f'{self.f.revision}:nested/study/{path}')}})
                    else:
                        self.assertEqual(card, {'state': 'absent'})
                self.assertFalse(report['scientific_verification'])

    def test_nested_episodes_and_huge_card_are_cited_without_reading(self):
        self.define(description='10 environments, 5 episodes each; not 50 independent environments.',
                    card='notes/method.md', cases={'count': 50})
        self.f.write('notes/method.md', 'UNTRUSTED EXECUTE SOMETHING\n' * 50000)
        self.f.revision = self.f.commit()
        original = snapshot._read_entry
        def guard(directory, entry):
            if entry is not None and entry[2] is None:
                result = original(directory, entry)
                self.assertIsNone(result[1])
                return result
            return original(directory, entry)
        with patch.object(snapshot, '_read_entry', side_effect=guard):
            report = self.context()
        card = report['benchmark_context']['card']
        self.assertEqual(card['state'], 'available')
        self.assertFalse(card['content_returned'])
        self.assertEqual(card['source']['blob'], self.f.git('rev-parse', self.f.revision + ':nested/study/notes/method.md'))
        self.assertNotIn('UNTRUSTED', json.dumps(report))

    def test_dirty_and_deleted_working_files_do_not_change_context(self):
        before = self.context()
        self.f.write('benchmarks/short.json', '{}')
        (self.f.project / 'recipes/short.json').unlink()
        self.assertEqual(self.context(), before)

    def test_missing_recipe_and_symlink_card_unavailable(self):
        self.define(card='notes/link.md')
        (self.f.project / 'recipes/short.json').unlink()
        target = self.f.project / 'notes/link.md'
        target.parent.mkdir()
        target.symlink_to('/etc/passwd')
        self.f.revision = self.f.commit()
        report = self.context()
        self.assertEqual(report['recipe_context']['state'], 'unavailable')
        self.assertEqual(report['benchmark_context']['card']['state'], 'unavailable')

    def test_bounds_and_selection_refusals(self):
        self.define(description='x' * 1500)
        ctx = self.context()['benchmark_context']
        self.assertEqual(len(ctx['authored_description']), 1200)
        self.assertTrue(ctx['description_truncated'])
        for selection in ({'subject':'missing'}, {'benchmark':'../outside'}, {'revision':'HEAD'}):
            with self.assertRaises(snapshot.SnapshotError):
                self.context(**selection)
        self.define(cases={'split':'x' * 257})
        with self.assertRaises(snapshot.SnapshotError) as error:
            self.context()
        self.assertEqual(error.exception.code, 'too-large')

    def test_cli_refuses_surrogate_card_in_benchmark_or_recipe(self):
        for definition in ('benchmarks/short.json', 'recipes/short.json'):
            with self.subTest(definition=definition):
                path = self.f.project / definition
                doc = json.loads(path.read_text(encoding='utf-8'))
                self.f.write(definition, {**doc, 'card': 'notes/\ud800.md'})
                invalid_revision = self.f.commit()
                result = subprocess.run(
                    [sys.executable, '-m', 'tuldok_project.case_context', str(self.f.project),
                     '--revision', invalid_revision, '--benchmark', 'short', '--subject', 'fit'],
                    capture_output=True, text=True)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr, '')
                self.assertEqual(json.loads(result.stdout)['error']['code'], 'invalid')
                self.assertNotIn(str(self.f.project), result.stdout)
                self.f.write(definition, doc)

    def test_regular_utf8_card_needs_no_ascii_substitution(self):
        self.define(card='notes/méthode.md')
        self.f.write('notes/méthode.md', 'Named methods card')
        self.f.revision = self.f.commit()
        citation = self.context()['benchmark_context']['card']['source']
        self.assertEqual(citation['path'], 'notes/méthode.md')

    def test_programmatic_malformed_project_path_is_refused(self):
        for bad in ('invalid\ud800', 'bad\0path'):
            with self.subTest(bad=bad), self.assertRaises(snapshot.SnapshotError) as error:
                case_context.inspect(bad, revision=self.f.revision, benchmark='short', subject='fit')
            self.assertEqual(error.exception.code, 'invalid')

    def test_module_entrypoint_and_read_only(self):
        before = self.f.git('status', '--porcelain', '--untracked-files=all')
        args = [sys.executable, '-m', 'tuldok_project.case_context', str(self.f.project),
                '--revision', self.f.revision, '--benchmark', 'short', '--subject', 'fit']
        result = subprocess.run(args, capture_output=True, text=True, check=True)
        report = json.loads(result.stdout)
        self.assertEqual(report['revision'], self.f.revision)
        self.assertEqual(self.f.git('status', '--porcelain', '--untracked-files=all'), before)
        result = subprocess.run(args[:-1] + ['bad'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        refusal = json.loads(result.stdout)
        self.assertEqual(refusal['error']['code'], 'not-found')
        self.assertNotIn(str(self.f.project), result.stdout)


if __name__ == '__main__':
    unittest.main()
