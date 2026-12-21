"""Verify exact committed publication reuse without a DB or execution."""
import ast
from contextlib import contextmanager
import math
import os
from pathlib import Path
import re
from shutil import copytree
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_tuldok_project_saved_comparison as fixture
import tuldok_project
from tuldok_project import documents, folder, results, snapshot, replay


def assessment_source():
    """Execute the production immutable parser/custody methods without the PG import."""
    path = Path(tuldok_project.__file__).parent / 'assessment.py'
    selected = {'_cited_producers', '_published', '_HistoricalPublications'}
    source = [n for n in ast.parse(path.read_text()).body if getattr(n, 'name', None) in selected]
    context = dict(documents=documents, folder=folder, results=results, snapshot=snapshot, os=os, math=math, re=re)
    exec(compile(ast.Module(body=source, type_ignores=[]), str(path), 'exec'), context)
    return context['_published'], context['_HistoricalPublications']


class HistoricalPublicationTests(unittest.TestCase):
    def setUp(self):
        self.f = fixture.SavedComparisonTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.normal, self.session = assessment_source()
        self.document = self.f.definition('short')

    def commit(self, revision, identity='', number=2.0):
        row = results.SummaryRow('fit', 'cost', '', 64, 0, *[number] * 6, revision,
                                 '2026-10-26', 'recipes/short', identity)
        self.f.write('results/short.csv', results.write_results([row]))
        decoy = self.f.repository / 'results' / 'short.csv'
        decoy.parent.mkdir(exist_ok=True)
        decoy.write_text('Not the nested project publication.')
        return self.f.commit()

    def test_modern_and_legacy_nested_exact_parity_and_positive_read_reduction(self):
        modern = documents.execution_digest(self.document, 'fit')
        for identity, expected in ((modern, 7), ('', 10)):
            with self.subTest(identity=bool(identity)):
                committed = self.commit(self.f.revision, identity)
                self.f.write('results/short.csv', 'Ignore uncommitted content.')
                args = (self.f.project, 'short', self.document, committed)
                found = []
                for read in (self.normal, self.session().published):
                    with patch.object(snapshot, '_git', wraps=snapshot._git) as git:
                        found.append(([read(*args), read(*args)], git.call_count))
                (old, old_commands), (new, new_commands) = found
                self.assertEqual(new, old)
                self.assertEqual(new[0][1][0].median, 2.0)
                self.assertLessEqual(new_commands, expected)
                self.assertLess(new_commands, old_commands)

    def test_nonexact_or_missing_legacy_and_distinct_project_never_reuse_rows(self):
        repo, base = self.f.repository, self.f.revision
        self.f.git('tag', '-a', 'archived', '-m', 'Not the commit object', base)
        tag = self.f.git('rev-parse', 'archived')
        for prior in (tag, base[:12], 'f' * len(base)):
            with self.subTest(prior=prior):
                args = (self.f.project, 'short', self.document, self.commit(prior))
                original = self.normal(*args)
                cache = self.session()
                self.assertEqual([cache.published(*args), cache.published(*args)], [original, original])
                self.assertFalse(cache.rows)
        args = (self.f.project, 'short', self.document, self.commit(base))
        cache = self.session()
        self.assertEqual(cache.published(*args), self.normal(*args))
        self.assertTrue(cache.rows)
        other = (repo, *args[1:])
        self.assertEqual(cache.published(*other), self.normal(*other))
        self.assertIsNone(cache.published(*other)[1])
        changed = {**self.document, 'subjects': [{'name': 'fit', 'recipe': 'recipes/foreign'}]}
        incompatible = (args[0], args[1], changed, args[3])
        self.assertEqual(cache.published(*incompatible), self.normal(*incompatible))
        self.assertIsNone(cache.published(*incompatible)[1])

    def test_two_production_replay_sides_share_only_the_publication_session(self):
        path = Path(tuldok_project.__file__).parent / 'replay.py'
        tree = ast.parse(path.read_text())
        selected = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'compare_selections')
        # Leave the production control flow and receipt checks wired. The
        # provider fixture supplies processed plans instead of starting a DB.
        selected.body = [n for n in selected.body if not isinstance(n, ast.ImportFrom)]
        opened = []
        active = []
        observed = []
        committed = self.commit(self.f.revision)
        source = (self.f.project, 'short', self.document, committed)

        @contextmanager
        def rollback(project, *plans):
            opened.append(plans)
            active.append(True)
            try:
                yield
            finally:
                active.pop()

        class Inspection:
            def __init__(self, project, *, files, from_plans):
                self.from_plans = from_plans

            def next_history(self, plans):
                self.from_plans = plans

        def review(inspection, *_):
            self.assertEqual(active, [True])
            return list(inspection.from_plans)

        def check(plans, receipt, include_final, study, *, publications):
            self.assertFalse(include_final)
            self.assertEqual(active, [True])
            observed.append(publications)
            return {'plans': plans, 'publication': publications.published(*source)}

        context = dict(assessment=SimpleNamespace(_HistoricalPublications=self.session),
                       builds=SimpleNamespace(Inspection=Inspection),
                       run_lineage=SimpleNamespace(Lineage=lambda _: SimpleNamespace(include=lambda _: None)),
                       validate_citations=replay.validate_citations, _history_read=rollback,
                       _review_selection=review, _check_receipt=check,
                       FileCapture=replay.FileCapture, ProjectError=replay.ProjectError,
                       _pair=lambda first, second, left, right, history: (left, right))
        exec(compile(ast.Module(body=[selected], type_ignores=[]), str(path), 'exec'), context)
        target = 'benchmarks/short'
        saved = dict(validation=[target], final=[], runs={target+'#fit': {
            'run': 'a'*32, 'commit': committed, 'files': {'result': 'a'*64}}})
        with patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            pair, _ = context['compare_selections'](object(), saved, {}, ['1'*32], ['2'*32])
        self.assertEqual(opened, [(['1'*32], ['2'*32])])
        self.assertCountEqual([row['plans'] for row in pair], [['1'*32], ['2'*32]])
        self.assertIs(observed[0], observed[1])
        self.assertEqual([v['publication'] for v in pair], [self.normal(*source)] * 2)
        self.assertLessEqual(git.call_count, 10)

    def test_sha256_full_revision_is_exact_and_its_prefix_is_not_cached(self):
        source = self.f.repository
        new = source / 'sha256'
        new.mkdir()
        init = subprocess.run(['git', '-C', str(new), 'init', '-q', '--object-format=sha256'], capture_output=True)
        if init.returncode:
            self.skipTest('Installed Git has no SHA-256 repositories')
        project = new / 'nested/study'
        copytree(self.f.project, project)
        self.f.repository, self.f.project = new, project
        self.f.revision = self.f.commit()
        self.assertEqual(len(self.f.revision), 64)
        # This CSV schema still permits only SHA-1-length row commits; a
        # bound modern row can carry its identity without a row commit.
        full = self.commit('', documents.execution_digest(self.document, 'fit'))
        full_args = (project, 'short', self.document, full)
        cache = self.session()
        self.assertEqual(cache.published(*full_args), self.normal(*full_args))
        self.assertTrue(cache.rows)
        prefix_args = (project, 'short', self.document, full[:40])
        cache = self.session()
        self.assertEqual(cache.published(*prefix_args), self.normal(*prefix_args))
        self.assertFalse(cache.rows)


if __name__ == '__main__':
    unittest.main()
