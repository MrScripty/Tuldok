"""Refreshing a saved collection reads committed recipe graphs without opening any project."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import FIXTURE, run
from tuldok_project import folder, research_collection as maps, snapshot


def commit(repo, message='study'):
    subprocess.run(['git', 'init', '-q', repo], check=True)
    subprocess.run(['git', '-C', repo, 'add', '.'], check=True)
    subprocess.run(['git', '-C', repo, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                    'commit', '-qm', message], check=True)


class Refresh(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / 'research.map.json'
        self.repo = self.root / 'first'
        shutil.copytree(FIXTURE / 'project', self.repo / 'project')
        self.recipe = self.repo / 'project/recipes/stepper-k2.json'
        commit(self.repo)

    def update(self):
        return maps.refresh(self.path, [self.root])

    def git(self, *args):
        return subprocess.check_output(['git', '-C', self.repo, *args], text=True).strip()

    def external(self):
        recipe = json.loads(self.recipe.read_bytes())
        path = self.repo/'code'/'fit settings.json'
        path.parent.mkdir()
        path.write_text(json.dumps(recipe['run'].pop('settings')))
        recipe['run']['settings_file'] = path.name
        self.recipe.write_text(json.dumps(recipe))
        commit(self.repo)
        return path

    def test_settings_file_changes_create_snapshots_from_committed_bytes_only(self):
        path = self.external()
        raw = path.read_bytes()
        path.write_text('dirty')
        self.update()
        first, = json.loads(self.path.read_bytes())['studies']
        old = first['models'][-1]
        self.assertEqual(old['seed'], 2)
        self.assertEqual(old['settingsSha256'], hashlib.sha256(raw).hexdigest())
        self.assertNotIn(path.name, self.path.read_text())
        path.write_text('{"seed": 17, "notes": "do not export"}')
        commit(self.repo)
        self.assertEqual(self.update()['studies'], 2)
        second = json.loads(self.path.read_bytes())['studies'][1]
        model = second['models'][-1]
        self.assertEqual(model['sha256'], old['sha256'])
        self.assertEqual(model['seed'], 17)
        self.assertNotEqual(model['settingsSha256'], old['settingsSha256'])
        self.assertNotIn('do not export', self.path.read_text())
        self.assertEqual(self.update()['added'], [])

    def test_same_recipe_can_have_different_seed_on_an_inactive_branch(self):
        path = self.external()
        self.git('switch', '-qc', 'other')
        path.write_text('{"seed": 29}')
        commit(self.repo)
        self.git('switch', '-q', '-')
        path.unlink()
        maps.refresh(self.path, [self.repo], branches=True)
        studies = json.loads(self.path.read_bytes())['studies']
        self.assertEqual([s['models'][-1]['seed'] for s in studies], [2, 29])
        self.assertFalse(path.exists())

    def test_repair_a_matching_settings_snapshot_retains_curation(self):
        self.external()
        self.update()
        data = json.loads(self.path.read_bytes())
        study, = data['studies']
        study.update(title='My study', report='results.html')
        for row in study['models']:
            row.pop('settingsSha256', None)
            row.pop('seed', None)
        self.path.write_text(json.dumps(data))
        before = self.path.read_bytes()
        args = ('refresh-map', self.path, self.repo)
        self.assertEqual(run(*args, '--check', database=False).returncode, 3)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.update()['updated'], ['My study'])
        restored, = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(restored['models'][-1]['seed'], 2)
        for key in ('id', 'title', 'report', 'links', 'revision'):
            self.assertEqual(restored[key], study[key])
        self.assertEqual(run(*args, '--check', database=False).returncode, 0)
        study['models'][-1]['sha256'] = '1'*64
        self.path.write_text(json.dumps(data))
        maps.refresh(self.path, [self.repo], branches=True)
        self.assertNotIn('seed', json.loads(self.path.read_bytes())['studies'][0]['models'][-1])

    def test_conflicting_saved_seed_does_not_acquire_a_settings_digest(self):
        self.external()
        self.update()
        data = json.loads(self.path.read_bytes())
        model = data['studies'][0]['models'][-1]
        del model['settingsSha256']
        model['seed'] = 97
        self.path.write_text(json.dumps(data))
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'stepper-k2'):
            self.update()
        self.assertEqual(self.path.read_bytes(), before)

    def test_file_settings_can_be_non_json_or_unavailable(self):
        path = self.external()
        for raw in (b'seed: 71', b'{"seed": true}', b'{"seed": 1,"seed": 2}', b'\xff',
                    b'{"seed": 11}' + b' '*folder.DEFINITION_LIMIT, None):
            if raw:
                path.write_bytes(raw)
            else:
                path.unlink()
            commit(self.repo)
            _, _, models, _, _ = next(maps._projects(self.repo))
            self.assertNotIn('seed', models[-1])
            self.assertEqual('settingsSha256' in models[-1], bool(raw and len(raw) <= folder.DEFINITION_LIMIT))
        target = path.with_name('target.json')
        target.write_text('{"seed": 39}')
        path.symlink_to(target.name)
        commit(self.repo)
        _, _, models, _, _ = next(maps._projects(self.repo))
        self.assertNotIn('seed', models[-1])
        self.assertNotIn('settingsSha256', models[-1])

    def test_shared_settings_and_code_root_outside_the_repository(self):
        path = self.external()
        another = self.recipe.with_name('stepper-k1.json')
        other = json.loads(another.read_bytes())
        other['run'].pop('settings', None)
        other['run']['settings_file'] = path.name
        another.write_text(json.dumps(other))
        commit(self.repo)
        _, _, models, _, _ = next(maps._projects(self.repo))
        matching = [m for m in models if 'settingsSha256' in m]
        self.assertEqual([m['seed'] for m in matching], [2, 2])
        manifest = self.repo/'project/tuldok.json'
        project = json.loads(manifest.read_bytes())
        project['code_root'] = '../../code'
        manifest.write_text(json.dumps(project))
        (self.root/'code').mkdir()
        (self.root/'code'/path.name).write_text('{"seed": 95}')
        commit(self.repo)
        _, _, models, _, _ = next(maps._projects(self.repo))
        self.assertFalse(any('settingsSha256' in m for m in models))

    def test_scan_branches_without_switching_or_inventing_model_links(self):
        self.git('branch', '-M', 'base')
        initial = self.git('rev-parse', 'HEAD')
        self.git('switch', '-qc', 'trial/三')
        (self.repo / 'fit.py').write_text('lr = 0.1')
        commit(self.repo, 'change code only')
        child = self.git('rev-parse', 'HEAD')
        self.git('branch', 'alias')
        self.git('switch', '-q', 'base')
        self.recipe.write_text('dirty')
        self.update()
        original = self.path.read_bytes()
        args = 'refresh-map', self.path, self.repo, '--branches', '--json'
        preview = run(*args, '--check', database=False)
        self.assertEqual(preview.returncode, 3, preview.stderr)
        self.assertEqual(self.path.read_bytes(), original)
        result = run(*args, database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        first, second = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(first['gitBranches'], ['base'])
        self.assertEqual(second['gitBranches'], ['alias', 'trial/三'])
        self.assertEqual(second['gitParents'], [initial])
        self.assertEqual(second['revision'], child)
        self.assertEqual(first['models'], second['models'])
        self.assertEqual(second['links'], {})
        self.assertEqual(self.git('branch', '--show-current'), 'base')
        self.assertEqual(self.recipe.read_text(), 'dirty')
        self.git('branch', 'third')
        self.assertEqual(run(*args, '--check', database=False).returncode, 3)
        self.assertEqual(run(*args, database=False).returncode, 0)
        self.assertEqual(run(*args, '--check', database=False).returncode, 0)
        saved = self.path.read_bytes()
        self.assertEqual(self.update()['studies'], 2)
        self.assertEqual(self.path.read_bytes(), saved)

    def test_broken_inactive_tip_leaves_saved_map_intact(self):
        self.git('branch', '-M', 'good')
        self.update()
        before = self.path.read_bytes()
        self.git('switch', '-qc', 'broken')
        self.recipe.write_text('invalid')
        commit(self.repo)
        self.git('switch', '-q', 'good')
        self.update()
        with self.assertRaises(ValueError):
            maps.refresh(self.path, [self.repo], branches=True)
        self.assertEqual(self.path.read_bytes(), before)

    def test_merge_keeps_both_parents_and_first_parent_path_over_unindexed_commit(self):
        self.git('branch', '-M', 'base')
        initial = self.git('rev-parse', 'HEAD')
        self.git('switch', '-qc', 'other')
        (self.repo / 'other').write_text('other branch')
        commit(self.repo)
        other = self.git('rev-parse', 'HEAD')
        self.git('switch', '-qc', 'experiment', 'base')
        (self.repo / 'note').write_text('unindexed')
        commit(self.repo)
        intermediate = self.git('rev-parse', 'HEAD')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'merge', '-q', '--no-edit', 'other')
        maps.refresh(self.path, [self.repo], branches=True)
        rows = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(len(rows), 3)
        merge = next(row for row in rows if row['gitBranches'] == ['experiment'])
        self.assertEqual(merge['gitParents'], [intermediate, other])
        self.assertEqual(merge['gitFirstParentPath'], [intermediate, initial])

    def test_detached_head_with_unrelated_remote_and_tag(self):
        self.git('branch', '-M', 'base')
        self.git('switch', '--detach', '-q')
        (self.repo / 'other').write_text('test')
        commit(self.repo)
        self.git('tag', 'tagged')
        self.git('update-ref', 'refs/remotes/origin/elsewhere', 'HEAD')
        (self.repo / 'other').write_text('test 2')
        commit(self.repo)
        maps.refresh(self.path, [self.repo], branches=True)
        rows = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(len(rows), 2)
        by_revision = {r['revision']: r for r in rows}
        detached = by_revision[self.git('rev-parse', 'HEAD')]
        self.assertEqual(detached['gitBranches'], [])
        self.assertEqual(detached['gitParents'], [self.git('rev-parse', 'tagged')])
        self.assertEqual(by_revision[self.git('rev-parse', 'base')]['gitBranches'], ['base'])

    def test_branch_tip_is_pinned_when_another_writer_moves_it(self):
        initial = self.git('rev-parse', 'HEAD')
        self.git('branch', 'inactive')
        (self.repo / 'current').write_text('another revision')
        commit(self.repo)
        required = snapshot.ProjectDocuments.required

        def advance(tree, *args):
            self.git('branch', '-f', 'inactive', 'HEAD')
            return required(tree, *args)

        with patch.object(snapshot.ProjectDocuments, 'required', advance):
            maps.refresh(self.path, [self.repo], branches=True)
        first = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(len(first), 2)
        self.assertEqual(first[1]['revision'], initial)
        self.assertEqual(first[1]['gitBranches'], ['inactive'])
        maps.refresh(self.path, [self.repo], branches=True)
        second = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(second[1], first[1])
        self.assertIn('inactive', second[0]['gitBranches'])

    def test_scan_limit_never_publishes_a_partial_list(self):
        updates = ''.join(f'create refs/heads/trial-{i} HEAD\n' for i in range(64))
        subprocess.run(['git', '-C', self.repo, 'update-ref', '--stdin'], input=updates, text=True, check=True)
        with self.assertRaisesRegex(ValueError, '64 local branches'):
            maps.refresh(self.path, [self.repo], branches=True)
        self.assertFalse(self.path.exists())

        with self.assertRaisesRegex(ValueError, '64 local branches'):
            maps.refresh(self.path, [self.repo], revisions=[self.git('rev-parse', 'HEAD')], with_branch_names=True)
        self.assertFalse(self.path.exists())

    def test_selected_aliases_without_scanning_an_unrelated_broken_tip(self):
        first = self.git('rev-parse', 'HEAD')
        self.git('branch', '-M', 'draft')
        self.git('branch', 'study/gate')
        self.git('branch', 'copy')
        self.recipe.write_text('invalid')
        commit(self.repo)
        self.recipe.write_text('dirty')
        args = ['refresh-map', self.path, self.repo, '--revision', first, '--json']
        plain = run(*args, database=False)
        self.assertEqual(plain.returncode, 0, plain.stderr)
        before = self.path.read_bytes()
        self.assertEqual(json.loads(before)['studies'][0]['gitBranches'], [])
        args.append('--with-branch-names')
        preview = run(*args, '--check', database=False)
        self.assertEqual(preview.returncode, 3, preview.stderr)
        self.assertTrue(json.loads(preview.stdout)['updated'])
        self.assertEqual(self.path.read_bytes(), before)
        applied = run(*args, database=False)
        self.assertEqual(applied.returncode, 0, applied.stderr)
        row, = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(row['revision'], first)
        self.assertEqual(row['gitBranches'], ['copy', 'study/gate'])
        self.git('branch', '-D', 'copy')
        self.assertEqual(run(*args, '--check', database=False).returncode, 0)
        self.assertEqual(self.recipe.read_text(), 'dirty')
        self.assertEqual(self.git('branch', '--show-current'), 'draft')

    def test_selected_names_match_only_local_heads_at_each_commit(self):
        first = self.git('rev-parse', 'HEAD')
        self.git('tag', 'unpublished')
        self.git('update-ref', 'refs/remotes/local/unrelated', first)
        self.git('branch', '-M', 'current')
        (self.repo/'note').touch()
        commit(self.repo)
        second = self.git('rev-parse', 'HEAD')
        maps.refresh(self.path, [self.repo], revisions=[first, second, first], with_branch_names=True)
        old, new = json.loads(self.path.read_bytes())['studies']
        self.assertEqual((old['revision'], old['gitBranches']), (first, []))
        self.assertEqual((new['revision'], new['gitBranches']), (second, ['current']))
        self.assertEqual(new['gitParents'], [first])

    def test_names_are_observations_and_never_redirect_a_pinned_revision(self):
        first = self.git('rev-parse', 'HEAD')
        self.git('branch', 'experiment')
        (self.repo/'note').touch()
        commit(self.repo)
        second = self.git('rev-parse', 'HEAD')
        history = maps._history

        def move(repo, revision, names):
            self.git('branch', '-f', 'experiment', second)
            return history(repo, revision, names)

        with patch.object(maps, '_history', move):
            maps.refresh(self.path, [self.repo], revisions=[first], with_branch_names=True)
        row, = json.loads(self.path.read_bytes())['studies']
        self.assertEqual((row['revision'], row['gitBranches']), (first, ['experiment']))
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'revision'):
            maps.refresh(self.path, [self.repo], with_branch_names=True)
        with self.assertRaises(snapshot.SnapshotError):
            maps.refresh(self.path, [self.repo], revisions=[second, 'f'*40], with_branch_names=True)
        self.assertEqual(self.path.read_bytes(), before)

    def test_index_exact_earlier_producers_without_moving_the_checkout(self):
        first = self.git('rev-parse', 'HEAD')
        (self.repo / 'fit.py').write_text('lr=1')
        commit(self.repo)
        second = self.git('rev-parse', 'HEAD')
        (self.repo / 'fit.py').write_text('lr=2')
        commit(self.repo)
        last = self.git('rev-parse', 'HEAD')
        self.recipe.write_text('invalid edit')
        initial = self.git('status', '--porcelain')
        args = ['refresh-map', self.path, self.repo, '--revision', first, '--revision', second, '--json']
        preview = run(*args, '--check', database=False)
        self.assertEqual(preview.returncode, 3, preview.stderr)
        self.assertFalse(self.path.exists())
        applied = run(*args, database=False)
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertEqual(json.loads(preview.stdout), dict(json.loads(applied.stdout), check=True))
        before = self.path.read_bytes()
        self.assertEqual(run(*args, '--check', database=False).returncode, 0)
        self.assertEqual(before, self.path.read_bytes())
        rows = json.loads(before)['studies']
        self.assertEqual([row['revision'] for row in rows], [first, second])
        self.assertEqual(rows[1]['gitParents'], [first])
        self.assertEqual(rows[1]['gitFirstParentPath'], [first])
        self.assertTrue(all(row['gitBranches'] == [] for row in rows))
        self.assertEqual(self.git('rev-parse', 'HEAD'), last)
        self.assertEqual(self.git('status', '--porcelain'), initial)
        self.assertEqual(maps.refresh(self.path, [self.repo], branches=True)['studies'], 3)

    def test_invalid_revision_selection_never_publishes_a_partial_library(self):
        self.update()
        before = self.path.read_bytes()
        first = self.git('rev-parse', 'HEAD')
        self.git('rm', '-qr', 'project')
        (self.repo / 'notes').touch()
        commit(self.repo)
        current = self.git('rev-parse', 'HEAD')
        for bad in (first[:10], 'HEAD', '--all', 'f'*40, current, self.git('rev-parse', 'HEAD^{tree}')):
            answer = run('refresh-map', self.path, self.repo, '--revision', first, '--revision', bad, database=False)
            self.assertNotEqual(answer.returncode, 0, bad)
            self.assertEqual(self.path.read_bytes(), before)
        for roots in ([self.root], [self.repo, self.repo]):
            with self.assertRaises(ValueError):
                maps.refresh(self.path, roots, revisions=[first])
        with self.assertRaises(ValueError):
            maps.refresh(self.path, [self.repo], branches=True, revisions=[first])
        self.assertEqual(self.path.read_bytes(), before)

    def test_analysis_branches_keep_inventory_evidence_separate(self):
        other, _ = self.analysis()
        subprocess.run(['git', '-C', other, 'branch', 'original'], check=True)
        (other / 'code/analysis.py').write_text('print(12)')
        commit(other)
        maps.refresh(self.path, [self.repo, other], branches=True)
        source, edited, original = json.loads(self.path.read_bytes())['studies']
        self.assertNotEqual(edited['id'], original['id'])
        self.assertEqual(edited['analysisDigest'], original['analysisDigest'])
        self.assertEqual(edited['gitParents'], [original['revision']])
        self.assertEqual(edited['links'], {source['id']: ['Inventory revision']})
        self.assertEqual(original['links'], edited['links'])
        self.assertEqual(edited['models'], [])

    def test_benchmark_only_project_with_script_subjects_and_no_training(self):
        root = self.repo/'project'
        shutil.rmtree(root/'recipes')
        shutil.rmtree(root/'steps')
        file = root/'benchmarks/rollout.json'
        benchmark = json.loads(file.read_bytes())
        benchmark['subjects'] = [dict(name=key, title=key, argument=key) for key in ('control', 'trial')]
        file.write_text(json.dumps(benchmark))
        commit(self.repo)
        self.assertEqual(self.update()['studies'], 1)
        first = json.loads(self.path.read_bytes())['studies'][0]
        self.assertEqual(first['models'], [])
        self.assertEqual(first['links'], {})
        self.assertEqual(first['inventorySources'], [])
        self.assertIn('analysisDigest', first)
        self.assertEqual(maps.refresh(self.path, [self.repo], branches=True)['studies'], 1)
        benchmark['subjects'][1]['argument'] = 'alternative'
        file.write_text(json.dumps(benchmark))
        commit(self.repo)
        self.assertEqual(self.update()['studies'], 2)
        saved = self.path.read_bytes()
        benchmark['kind'] = 'step'
        file.write_text(json.dumps(benchmark))
        commit(self.repo)
        with self.assertRaisesRegex(ValueError, 'Invalid benchmark'):
            self.update()
        self.assertEqual(self.path.read_bytes(), saved)

    def test_cli_check_then_publish_once_without_database(self):
        args = 'refresh-map', self.path, self.root, self.repo, '--json'
        check = run(*args, '--check', database=False)
        self.assertEqual(check.returncode, 3, check.stderr)
        self.assertEqual(json.loads(check.stdout)['projects'], 1)
        self.assertFalse(self.path.exists())
        result = run(*args, database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = self.path.read_bytes()
        self.assertNotIn(b'learning_rate', saved)
        self.assertNotIn(bytes(self.root), saved)
        row = json.loads(saved)['studies'][0]['models'][-1]
        self.assertEqual(row['links'], {'recipes/stepper-k1': ['Design', 'Input · start']})
        self.assertEqual(row['comparedWith'], ['recipes/stepper-k1'])
        self.assertEqual(row['seed'], 2)
        self.recipe.write_text('dirty')
        result = run(*args, '--check', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['added'], [])
        self.assertEqual(self.path.read_bytes(), saved)

    def test_scan_overlaps_git_without_reordering_or_missing_a_linked_worktree(self):
        from threading import Event
        other = self.root/'linked'
        self.git('worktree', 'add', '-q', '--detach', str(other))
        (other/'note').write_text('a later commit')
        commit(other, 'new worktree revision')
        entered, found = Event(), Event()
        original = maps._observations
        walk = maps.os.walk
        seen = []

        def watching(*args, **kwargs):
            for row in walk(*args, **kwargs):
                if Path(row[0]) == other:
                    self.assertTrue(entered.wait(3))
                    found.set()
                yield row

        def inspect(repo, *args):
            seen.append(repo)
            entered.set()
            self.assertTrue(found.wait(3), 'the next checkout must be discoverable during the first Git read')
            yield from original(repo, *args)

        with patch.object(maps.os, 'walk', watching), patch.object(maps, '_observations', inspect):
            report = maps.refresh(self.path, [self.root, other], branches=True)
        self.assertEqual(seen, [self.repo, other])
        self.assertEqual(report['repositories'], 2)
        rows = json.loads(self.path.read_bytes())['studies']
        self.assertEqual([r['revision'] for r in rows], [self.git('rev-parse', 'HEAD'),
                         subprocess.check_output(['git', '-C', other, 'rev-parse', 'HEAD'], text=True).strip()])

    def test_late_discovery_failure_discards_already_read_projects(self):
        def broken(root, onerror):
            yield str(self.repo), ['.git'], []
            onerror(PermissionError('unreadable collection'))

        self.update()
        before = self.path.read_bytes()
        self.git('branch', 'second-name')
        with patch.object(maps.os, 'walk', broken), self.assertRaisesRegex(PermissionError, 'unreadable'):
            maps.refresh(self.path, [self.root], branches=True)
        self.assertEqual(self.path.read_bytes(), before)

    def test_failed_git_read_stops_a_full_path_queue_and_joins_before_unlocking(self):
        from threading import Event
        filled, stopped = Event(), Event()

        def many(root, onerror):
            try:
                yield str(self.repo), ['.git'], []
                for i in range(1000):
                    if i == 128:
                        filled.set()
                    yield str(self.root/str(i)), ['.git'], []
                self.fail('continued walking after the reader stopped')
            finally:
                stopped.set()

        def refuse(*args):
            self.assertTrue(filled.wait(3))
            raise ValueError('unreadable checkout')

        with patch.object(maps.os, 'walk', many), patch.object(maps, '_observations', refuse):
            with self.assertRaisesRegex(ValueError, 'unreadable checkout'):
                self.update()
        self.assertTrue(stopped.is_set())
        self.assertFalse(self.path.exists())
        self.assertEqual(self.update()['studies'], 1)

    def test_recheck_queued_path_for_redirection_or_disappearance_before_git(self):
        queued = self.root/'later'
        queued.mkdir()
        original = maps._observations

        def iter_paths():
            yield self.repo
            yield queued

        def move(repo, *args):
            self.assertEqual(repo, self.repo)
            if redirect:
                (queued/'.git').symlink_to(repo/'.git')
            yield from original(repo, *args)

        for redirect in (False, True):
            with self.subTest(redirect=redirect), patch.object(maps, '_checkouts', return_value=iter_paths()), \
                    patch.object(maps, '_observations', move):
                with self.assertRaisesRegex(ValueError, 'linked|disappeared'):
                    self.update()
                self.assertFalse(self.path.exists())

    def test_one_commit_even_when_a_branch_arrives_during_the_read(self):
        required = snapshot.ProjectDocuments.required

        def change(tree, *args):
            child = json.loads(self.recipe.read_text())
            child.update(title='Branch', derived_from='recipes/stepper-k2')
            self.recipe.with_name('stepper-k3.json').write_text(json.dumps(child))
            commit(self.repo, 'add branch')
            return required(tree, *args)

        with patch.object(snapshot.ProjectDocuments, 'required', change):
            self.update()
        first = json.loads(self.path.read_bytes())['studies'][0]
        self.assertEqual(len(first['models']), 3)
        self.assertEqual(self.update()['studies'], 2)
        old, new = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(old, first)
        self.assertNotEqual(old['revision'], new['revision'])
        self.assertIn('recipes/stepper-k2', new['models'][-1]['links'])
        (self.repo / 'note').write_text('new note')
        commit(self.repo)
        with patch.object(maps, '_publish', side_effect=AssertionError):
            self.assertEqual(self.update()['added'], [])

    def test_keep_distinct_project_ids_and_opaque_prior_fields(self):
        self.update()
        self.path.write_bytes(self.path.read_bytes().replace(b'"seed": 2', b'"seed": 2, "score": 2.0000'))
        other = self.root / 'second'
        shutil.copytree(self.repo / 'project', other / 'project')
        manifest = other / 'project/tuldok.json'
        manifest.write_text(json.dumps(dict(json.loads(manifest.read_text()), id='a' * 32)))
        commit(other)
        self.assertEqual(self.update()['studies'], 2)
        self.assertIn(b'2.0000', self.path.read_bytes())
        self.assertEqual(self.update()['added'], [])

    def test_refuse_missing_comparison_cycle_and_link(self):
        self.update()
        saved = self.path.read_bytes()
        recipe = json.loads(self.recipe.read_text())
        recipe['compared_with'][0]['recipe'] = 'recipes/absent'
        self.recipe.write_text(json.dumps(recipe))
        commit(self.repo)
        with self.assertRaisesRegex(ValueError, 'comparisons'):
            self.update()
        recipe.pop('compared_with')
        recipe['derived_from'] = 'recipes/stepper-k2'
        self.recipe.write_text(json.dumps(recipe))
        commit(self.repo)
        with self.assertRaises(ValueError):
            self.update()
        self.recipe.unlink()
        self.recipe.symlink_to('stepper-k1.json')
        commit(self.repo)
        with self.assertRaisesRegex(ValueError, 'regular'):
            self.update()
        self.assertEqual(self.path.read_bytes(), saved)

    def test_damaged_or_linked_destination(self):
        self.path.write_text('{')
        result = run('refresh-map', self.path, self.repo, database=False)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn('Traceback', result.stderr)
        self.assertEqual(self.path.read_text(), '{')
        self.path.unlink()
        self.update()
        data = json.loads(self.path.read_bytes())
        data['studies'][0]['models'][0]['origin'] = {'study': 'gone'}
        self.path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'import'):
            self.update()
        self.path.unlink()
        self.path.symlink_to(self.recipe)
        with self.assertRaises(folder.Unsafe):
            self.update()

    def test_failure_and_concurrent_change_leave_no_partial_output(self):
        with maps._locked(self.root), self.assertRaisesRegex(ValueError, 'Another refresh'):
            self.update()
        with patch.object(maps, 'MAP_LIMIT', 100), self.assertRaisesRegex(ValueError, '8 MiB'):
            self.update()
        with patch.object(maps.os, 'replace', side_effect=OSError), self.assertRaises(OSError):
            self.update()
        self.assertEqual(list(self.root.iterdir()), [self.repo])
        publish = maps._publish

        def intervene(*args):
            self.path.write_bytes(b'other edits')
            publish(*args)

        with patch.object(maps, '_publish', intervene), self.assertRaisesRegex(ValueError, 'changed'):
            self.update()
        self.assertEqual(self.path.read_bytes(), b'other edits')

    def analysis(self):
        source = json.loads((self.repo/'project/tuldok.json').read_bytes())
        revision = subprocess.check_output(['git', '-C', self.repo, 'rev-parse', 'HEAD'], text=True).strip()
        other = self.root/'analysis'
        project = other/'project'
        shutil.copytree(FIXTURE/'project/steps', project/'steps')
        (project/'tuldok.json').write_text(json.dumps(dict(source, id='e'*32)))
        step = project/'steps/solver.json'
        body = json.loads(step.read_bytes())
        body['run']['sources'].append('evidence')
        step.write_text(json.dumps(body))
        file = other/'code/evidence/first-products.json'
        file.parent.mkdir(parents=True)
        item = dict(reference='recipes/early-fit', subject='', run_id='b'*32, content_sha256='d'*64,
                    commit=revision, scratch=False, adopted=False)
        inventory = dict(format='tuldok_saved_products_v1', project_id=source['id'], products=[item])
        file.write_text(json.dumps(inventory))
        (other/'code/products.json').write_text('outside the declared sources')
        commit(other)
        return other, file

    def test_recorded_inputs_link_to_source_and_reject_broken_history(self):
        other, file = self.analysis()
        item = json.loads(file.read_bytes())
        run = item['products'][0]['run_id']
        item.update(format='tuldok_saved_products_v2', inputs={run: {}})
        file.write_text(json.dumps(item))
        commit(other)
        maps.refresh(self.path, [self.repo, other])
        source, analysis = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(analysis['links'], {source['id']: ['Inventory revision']})
        self.assertEqual(analysis['inventorySources'][0]['sha256'], hashlib.sha256(file.read_bytes()).hexdigest())
        self.assertNotIn(run, self.path.read_text())
        # The recorded run history is part of the source, even with identical product rows.
        edge = dict(run_id='f'*32, reference='recipes/base', output='weights')
        item['inputs'][run]['base'] = edge
        file.write_text(json.dumps(item))
        commit(other)
        self.assertEqual(self.update()['studies'], 3)
        previous = self.path.read_bytes()
        edge.update(run_id=run, reference=item['products'][0]['reference'])
        file.write_text(json.dumps(item))
        commit(other)
        with self.assertRaisesRegex(ValueError, 'cycle'):
            self.update()
        self.assertEqual(self.path.read_bytes(), previous)

    def test_restore_missed_inventory_in_place_even_when_the_source_is_offline(self):
        other, file = self.analysis()
        second = file.with_name('second-products.json')
        item = json.loads(file.read_bytes())
        item.update(format='tuldok_saved_products_v2', inputs={item['products'][0]['run_id']: {}})
        second.write_text(json.dumps(item))
        commit(other)
        # Reconstruct the previous scanner's metadata for this exact commit.
        maps.refresh(self.path, [other])
        data = json.loads(self.path.read_bytes())
        study, = data['studies']
        hashes = [(step.name, hashlib.sha256(step.read_bytes()).hexdigest())
                  for step in sorted((other/'project/steps').glob('*.json'))]
        prior = study['inventorySources'][:1]
        digest = hashlib.sha256(json.dumps([hashes, prior]).encode()).hexdigest()
        study.update(analysisDigest=digest, inventorySources=prior, title='Curated', report='paper.html')
        self.path.write_text(json.dumps(data))
        previous = self.path.read_bytes()
        preview = maps.refresh(self.path, [other], check=True)
        self.assertEqual((preview['added'], preview['linked']), ([], ['Curated']))
        self.assertEqual(self.path.read_bytes(), previous)
        maps.refresh(self.path, [other])
        updated, = json.loads(self.path.read_bytes())['studies']
        for field in ('title', 'id', 'report'):
            self.assertEqual(study[field], updated[field])
        self.assertEqual(len(updated['inventorySources']), 2)
        self.assertNotEqual(updated['analysisDigest'], digest)
        self.assertEqual(self.update()['linked'], ['Curated'])
        stable = self.path.read_bytes()
        self.assertFalse(self.update()['linked'])
        self.assertEqual(self.path.read_bytes(), stable)

    def test_repaired_id_stays_stable_if_a_later_commit_drops_the_new_inventory(self):
        other, file = self.analysis()
        item = json.loads(file.read_bytes())
        file.unlink()
        commit(other)
        maps.refresh(self.path, [other])
        old = json.loads(self.path.read_bytes())
        item.update(format='tuldok_saved_products_v2', inputs={item['products'][0]['run_id']: {}})
        file.write_text(json.dumps(item))
        commit(other)
        # Older readers ignored the new format and keyed the entry as if the file were absent.
        prior, = old['studies']
        prior['revision'] = subprocess.check_output(['git', '-C', other, 'rev-parse', 'HEAD'], text=True).strip()
        self.path.write_text(json.dumps(old))
        self.assertEqual(maps.refresh(self.path, [other])['linked'], [prior['title']])
        file.unlink()
        commit(other)
        maps.refresh(self.path, [other])
        restored, independent = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(restored['id'], prior['id'])
        self.assertNotEqual(independent['id'], prior['id'])
        self.assertTrue(restored['inventorySources'])
        self.assertEqual(independent['inventorySources'], [])
        self.assertFalse(maps.refresh(self.path, [other])['added'])

    def test_analysis_before_source_and_exact_revision_after_new_fit(self):
        other, file = self.analysis()
        maps.refresh(self.path, [other])
        first = json.loads(self.path.read_bytes())['studies'][0]
        self.assertEqual(first['links'], {})
        self.assertEqual(first['models'], [])
        self.assertEqual(len(first['inventorySources']), 1)
        self.assertNotIn('b'*32, self.path.read_text())
        file.write_text('dirty')
        self.assertFalse(maps.refresh(self.path, [other])['added'])
        self.assertEqual(self.update()['linked'], [first['title']])
        analysis, original = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(analysis['links'], {original['id']: ['Inventory revision']})
        self.recipe.write_text(self.recipe.read_text()+'\n')
        commit(self.repo)
        self.assertEqual(self.update()['studies'], 3)
        self.assertEqual(json.loads(self.path.read_bytes())['studies'][0], analysis)
        self.assertFalse(self.update()['linked'])

    def test_analysis_project_match_becomes_ambiguous_and_inventory_change_is_new(self):
        other, file = self.analysis()
        item = json.loads(file.read_bytes())
        item['products'][0]['scratch'] = True
        file.write_text(json.dumps(item))
        commit(other)
        maps.refresh(self.path, [self.repo, other])
        source, study = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(study['links'], {source['id']: ['Inventory project only']})
        self.recipe.write_text(self.recipe.read_text()+'\n')
        commit(self.repo)
        self.assertEqual(self.update()['linked'], [study['title']])
        self.assertFalse(json.loads(self.path.read_bytes())['studies'][1]['links'])
        item['products'][0]['scratch'] = False
        file.write_text(json.dumps(item))
        commit(other)
        self.assertEqual(self.update()['studies'], 4)
        self.assertEqual(json.loads(self.path.read_bytes())['studies'][-1]['links'],
                         {source['id']: ['Inventory revision']})
        saved = self.path.read_bytes()
        item['products'][0]['run_id'] = 'broken'
        file.write_text(json.dumps(item))
        commit(other)
        with self.assertRaisesRegex(ValueError, 'run metadata'):
            self.update()
        self.assertEqual(self.path.read_bytes(), saved)
