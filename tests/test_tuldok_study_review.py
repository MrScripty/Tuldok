"""Research judgments belong to the exact archived study, independently of run success."""
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_tuldok_project_cli import FIXTURE, run
from test_tuldok_refresh_map import commit
from tuldok_project import desktop, research_collection as maps, v1


PROJECT, REV = 'a'*32, 'b'*40


def entry(name, project, revision, *sources):
    return dict(id=name, title=name, project=project, revision=revision, models=[], links={},
                inventorySources=[dict(project=p, revisions=[r], sha256='f'*64) for p, r in sources])


class Review(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name)/'studies.json'
        self.original = [
            entry('bad', PROJECT, REV),
            entry('another name', PROJECT, REV),
            dict(entry('fixed', PROJECT, 'c'*40), gitParents=[REV], comparedWith=['bad']),
            entry('same commit', 'b'*32, REV),
            entry('analysis', 'c'*32, 'd'*64, (PROJECT, REV), ('d'*32, 'e'*40)),
            entry('follow-up', 'd'*32, 'e'*40, ('c'*32, 'd'*64))]
        self.write(self.original)

    def write(self, studies):
        self.path.write_text(json.dumps(dict(format=maps.FORMAT, studies=studies)))

    def review(self, **kwargs):
        return v1.review_study(self.path, PROJECT, REV, **kwargs)

    def test_aliases_refresh_snapshot_and_scientific_scope(self):
        before = self.path.read_bytes()
        self.assertEqual(self.review()['status'], 'no-exclusion')
        self.assertEqual(self.path.read_bytes(), before)
        mark = self.review(exclude='Mass labels reversed')
        self.assertEqual((mark['status'], mark['distance'], mark['updated']), ('excluded', 0, True))
        after = self.path.read_bytes()
        self.assertFalse(self.review(exclude='Mass labels reversed')['updated'])
        with self.assertRaisesRegex(v1.Error, 'already'):
            self.review(exclude='Different text')
        self.assertEqual(self.path.read_bytes(), after)
        repo = self.path.parent/'added'
        shutil.copytree(FIXTURE/'project', repo/'project')
        commit(repo)
        maps.refresh(self.path, [self.path.parent])
        raw, count = desktop._library_snapshot(self.path)
        self.assertEqual(count, 7)
        studies = json.loads(raw)['studies'][:6]
        for row in studies[:2]:
            self.assertEqual(row.pop('exclusion'), mark['exclusion'])
        self.assertEqual(studies, self.original)
        for row, distance in zip(studies[2:], (None, None, 1, 2), strict=True):
            result = v1.review_study(self.path, row['project'], row['revision'])
            self.assertEqual(result['distance'], distance)
            self.assertEqual(result['status'], 'review-source' if distance else 'no-exclusion')
            if distance:
                self.assertEqual(result['exclusion'], mark['exclusion'])

    def test_refuse_unknown_revision_invalid_reason_and_moved_record(self):
        before = self.path.read_bytes()
        for reason in ('', ' ', 'x\ny', 3, False, 'x'*501):
            with self.subTest(reason=reason), self.assertRaises(v1.Error):
                self.review(exclude=reason)
        for rev in (REV[:8], 'd'*40, None):
            with self.assertRaises(v1.Error):
                v1.review_study(self.path, PROJECT, rev, exclude='Invalid')
        self.assertEqual(self.path.read_bytes(), before)
        self.original[2]['exclusion'] = self.review(exclude='Invalid')['exclusion']
        self.write(self.original)
        with self.assertRaisesRegex(v1.Error, 'exclusion'):
            self.review()
        self.assertEqual(desktop._library_snapshot(self.path), (b'', 0))

    def test_cli_refuses_known_problem_and_preserves_other_sources(self):
        args = ('review-study', self.path, PROJECT, REV)
        applied = run(*args, '--exclude', 'Controls swapped', '--json', database=False)
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertTrue(json.loads(applied.stdout)['updated'])
        for p, rev, expected in ((PROJECT, REV, 3), ('d'*32, 'e'*40, 3), (PROJECT, 'c'*40, 0)):
            result = run('review-study', self.path, p, rev, database=False)
            self.assertEqual(result.returncode, expected, result.stderr)
            self.assertEqual('Controls swapped' in result.stdout, bool(expected))
        missing = run('review-study', self.path, PROJECT, 'd'*40, '--json', database=False)
        self.assertEqual((missing.returncode, missing.stdout), (1, ''))
