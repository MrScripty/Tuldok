"""Warn about saved-report history without certifying declarations or changing export scope."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_offline_export import GUARD
from tuldok_project import export_evidence, results, saved_comparison, snapshot, v1

ROOT = Path(__file__).resolve().parents[1]


class SavedReportExport(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / 'research'
        self.project = self.repo / 'nested' / 'project'
        self.project.mkdir(parents=True)
        self.put('tuldok.json', dict(format='tuldok_project_v1', id='a' * 32, name='Synthetic report'))
        for name, value in (('baseline', 12.0), ('candidate', 9.0)):
            self.put(f'recipes/{name}.json', dict(format='tuldok_definition_v1', kind='recipe', title=name,
                     earlier_work=dict(rebuild='no', reason='Synthetic declaration, not a trained model.')))
            self.put(f'benchmarks/{name}.json', dict(format='tuldok_definition_v1', kind='benchmark', title=name,
                subjects=[dict(name='fit', recipe=f'recipes/{name}')],
                metrics=[dict(id='cost', title='Cost', units='ms', better='lower')],
                cases=dict(count=20), earlier_work=dict(rebuild='no', reason='Synthetic summary only.')))
            row = results.SummaryRow('fit', 'cost', '', 20, 0, *[value] * 6, '', '2026-12-19')
            self.put(f'results/{name}.csv', results.write_results([row]))
        self.git('init', '-q')
        self.a = self.commit()
        self.report = saved_comparison.compare(self.project, revision=self.a,
            baseline_benchmark='baseline', baseline_subject='fit',
            candidate_benchmark='candidate', candidate_subject='fit', metric='cost')
        self.report_path = self.repo / 'evidence.json'
        self.write_report(self.report)
        self.b = self.commit()

    def put(self, name, value):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value if isinstance(value, str) else json.dumps(value))

    def write_report(self, value):
        self.report_path.write_text(json.dumps(value))

    def git(self, *args, directory=None, check=True):
        r = subprocess.run(['git', '-C', str(directory or self.repo), '-c', 'user.name=Tuldok Tests',
                            '-c', 'user.email=tuldok-tests@example.invalid', *map(str, args)],
                           capture_output=True, text=True, check=check)
        return r.stdout.strip()

    def commit(self):
        self.git('add', '.')
        self.git('commit', '-qm', 'Record synthetic declarations')
        return self.git('rev-parse', 'HEAD')

    def notices(self, report):
        return [w for w in report['warnings'] if 'Saved comparison evidence.json' in w]

    def guarded_preview(self, project, snapshot_only=False):
        env = {k: v for k, v in os.environ.items() if not k.startswith(('TULDOK_', 'PG'))}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        replies = []
        for mode in ('api', 'cli'):
            r = subprocess.run([sys.executable, '-B', '-c', GUARD, mode, str(project),
                                'snapshot' if snapshot_only else 'history'],
                               cwd=self.root, env=env, capture_output=True, text=True, check=True)
            self.assertEqual(r.stderr, '')
            replies.append(json.loads(r.stdout))
        self.assertEqual(*replies)
        return replies[0]

    def test_actual_export_recipients_explain_why_snapshot_report_cannot_recheck(self):
        tree = self.git('rev-parse', 'HEAD^{tree}')
        for current_only in (False, True):
            with self.subTest(snapshot=current_only):
                reviewed = self.guarded_preview(self.project, current_only)
                self.assertEqual(reviewed['comparisons'], [])
                self.assertFalse(reviewed['incomplete'])
                notice, = self.notices(reviewed)
                self.assertIn(self.a, notice)
                self.assertIn('revision omitted' if current_only else 'revision included', notice)
                self.assertIn('report and values unchecked', notice)
                self.assertIn('snapshot omits the pinned revision' if current_only
                              else 'history carries the pinned revision', notice.lower())
                self.assertIn(notice, reviewed['inventory'])
                dest = self.root / f'{current_only}.bundle'
                v1.export(self.project, dest, reviewed=reviewed)
                recipient = self.root / f'recipient-{current_only}'
                self.git('clone', '-q', dest, recipient)
                self.assertEqual(self.git('rev-parse', 'HEAD^{tree}', directory=recipient), tree)
                if current_only:
                    with self.assertRaises(snapshot.SnapshotError) as error:
                        saved_comparison.check_review(recipient / 'nested/project', recipient / 'evidence.json')
                    self.assertEqual(error.exception.code, 'unknown-commit')
                else:
                    self.assertEqual(saved_comparison.check_review(
                        recipient / 'nested/project', recipient / 'evidence.json'), self.report)
                self.assertEqual(self.git('status', '--porcelain', directory=recipient), '')
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_missing_and_shallow_history_are_explicit_without_fetching(self):
        changed = copy.deepcopy(self.report)
        changed['revision'] = 'f' * 40
        self.write_report(changed); self.commit()
        notice, = self.notices(self.guarded_preview(self.project))
        self.assertIn('revision unavailable', notice)
        self.assertIn('Supply the missing source history', notice)
        self.write_report(self.report); self.commit()
        shallow = self.root / 'shallow'
        self.git('clone', '-q', '--depth=1', self.repo.as_uri(), shallow)
        notice, = self.notices(self.guarded_preview(shallow / 'nested/project'))
        self.assertIn('revision unavailable', notice)
        self.assertEqual(self.git('status', '--porcelain', directory=shallow), '')

    def test_only_matching_project_strict_metadata_warns_and_values_are_unchecked(self):
        for field in ('revision', 'metric', 'baseline', 'candidate'):
            with self.subTest(field=field):
                bad = copy.deepcopy(self.report)
                bad[field] = dict(secret='Never print arbitrary report content')
                self.write_report(bad); self.commit()
                result = self.guarded_preview(self.project)
                self.assertTrue(result['incomplete'])
                self.assertIn('Could not read saved comparison citation metadata', '\n'.join(result['warnings']))
                self.assertNotIn('Never print', result['inventory'])
                self.assertEqual(self.notices(result), [])
        foreign = copy.deepcopy(self.report)
        foreign.update(project_path='other/project', revision='not a commit')
        self.write_report(foreign); self.commit()
        result = self.guarded_preview(self.project)
        self.assertFalse(result['incomplete'])
        self.assertEqual(self.notices(result), [])
        self.assertNotIn('Saved comparison', result['inventory'])
        altered = copy.deepcopy(self.report)
        altered['candidate']['summary']['statistics']['mean'] = 999
        self.write_report(altered); self.commit()
        notice, = self.notices(self.guarded_preview(self.project))
        self.assertIn('report and values unchecked', notice)
        with self.assertRaises(snapshot.SnapshotError):
            saved_comparison.check_review(self.project, self.report_path)

    def test_large_saved_metadata_is_seen_and_large_legacy_or_unrelated_json_stays_unclaimed(self):
        large = copy.deepcopy(self.report)
        large['authored_padding'] = 'x' * (300 * 1024)
        self.write_report(large); self.commit()
        self.assertGreater(self.report_path.stat().st_size, 256 * 1024)
        self.assertEqual(len(self.notices(self.guarded_preview(self.project, True))), 1)
        for raw in ('{"format":"unrelated","padding":"' + 'x' * (300 * 1024) + '"}',
                    '{"format":"tuldok_replay_v1","padding":"' + 'x' * (300 * 1024) + '"}',
                    '{"format":"tuldok_saved_comparison_v1", broken'):
            with self.subTest(raw=raw[:40]):
                self.report_path.write_text(raw); self.commit()
                result = self.guarded_preview(self.project)
                self.assertFalse(result['incomplete'])
                self.assertEqual(self.notices(result), [])

    def test_scan_is_committed_bounded_and_default_shape_is_retained(self):
        inventory = {}
        snapshot.CommitFiles(self.repo, self.b, None, inventory=inventory)
        self.write_report(dict(self.report, revision='f' * 40))
        warnings, found = [], []
        with patch.object(snapshot, '_read_blob', side_effect=AssertionError('Use the bounded batch')):
            comparisons, incomplete = export_evidence.review(str(self.repo), 'a' * 32, inventory,
                'nested/project', 'nested/project', warnings, saved_reports=found)
        self.assertEqual(found, [dict(path='evidence.json', revision=self.a)])
        self.assertEqual(comparisons, [])
        self.assertFalse(incomplete)
        self.write_report(self.report)
        self.report_path.unlink(); self.commit()
        baseline = self.guarded_preview(self.project)
        self.assertEqual(set(baseline), {'revision', 'current_only', 'warnings', 'inventory',
                                        'comparisons', 'incomplete'})
        self.assertFalse(baseline['incomplete'])
        self.assertEqual(self.notices(baseline), [])
        with patch.object(export_evidence, 'MAX_BYTES', 2), patch.object(export_evidence, 'MAX_FILES', 1):
            candidates, skipped = export_evidence._candidates(
                {'one.json': (b'100644', 'a' * 40, 3), 'two.md': (b'100644', 'b' * 40, 1)}, '')
        self.assertEqual(candidates, {'two.md': ('b' * 40, 1)})
        self.assertEqual(skipped, {'one.json'})


if __name__ == '__main__':
    unittest.main()
