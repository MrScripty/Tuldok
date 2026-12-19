"""Export reviewed local Git files through the CLI, without running research or publishing."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tuldok_project import replay, v1

ROOT = Path(__file__).resolve().parents[1]
GUARD = r'''
import importlib.abc, json, socket, subprocess, sys
attempts = []
class UnavailableDriver(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.partition('.')[0] == 'psycopg':
            attempts.append(fullname)
            raise ModuleNotFoundError('Driver deliberately unavailable', name=fullname)
sys.meta_path.insert(0, UnavailableDriver())
try:
    import psycopg
except ModuleNotFoundError as error:
    assert error.name == 'psycopg' and attempts == ['psycopg']
else:
    raise AssertionError('Unavailable-driver positive control failed')
attempts.clear()
def no_connection(*args, **kwargs):
    raise AssertionError('Local export must not connect to a service')
socket.socket.connect = no_connection
popen = subprocess.Popen
allowed = {'rev-parse', 'status', 'ls-tree', 'cat-file', 'rev-list', 'ls-files',
           'check-attr', 'archive', 'init', 'update-ref', 'branch', 'bundle'}
def local_git_only(command, *args, **kwargs):
    assert isinstance(command, list) and len(command) > 3 and command[:1] == ['git'], command
    assert command[1] == '-C' and not kwargs.get('shell'), command
    assert command[3] in allowed or (command[3:8] == ['-c', 'user.name=Tuldok', '-c',
            'user.email=snapshot@example.invalid', 'commit-tree']), command
    return popen(command, *args, **kwargs)
subprocess.Popen = local_git_only
from tuldok_project.__main__ import main
status = main(json.loads(sys.argv[1]))
assert not attempts
assert not any(n == 'psycopg' or n.startswith('psycopg.') for n in sys.modules)
assert not {'tuldok_project.store', 'tuldok_project.builds', 'tuldok_project.sweeps'} & sys.modules.keys()
sys.exit(status)
'''


class ExportCLI(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / 'research'
        self.repo.mkdir()
        self.project = self.repo / 'project'
        self.project.mkdir()
        (self.project / 'tuldok.json').write_text(json.dumps(dict(
            format='tuldok_project_v1', id='a' * 32, name='Synthetic local handoff', code_root='..')))
        (self.repo / 'fit.py').write_text('raise AssertionError("The project must not run")\n')
        (self.repo / 'retired.txt').write_text('Synthetic old text, not private data\n')
        self.git('init', '-q')
        self.commit('Record inert source and historical text')
        self.source = self.git('rev-parse', 'HEAD').stdout.strip()
        self.old_blob = self.git('hash-object', 'retired.txt').stdout.strip()
        (self.repo / 'retired.txt').unlink()
        saved = dict(format='tuldok_replay_v1', project='a' * 32,
                     validation=['benchmarks/validation'], final=['benchmarks/final'],
                     validation_inputs='1' * 64, all_inputs='2' * 64,
                     runs={f'benchmarks/{name}#spatial': dict(run=run * 32, commit=self.source,
                           files={'results': 'd' * 64}) for name, run in [('validation', 'e'), ('final', 'f')]},
                     counts=[dict(benchmark='final', subject='spatial', metric='error', above=0.01,
                                  count=29, cases=32)])
        (self.repo / 'HANDOFF.md').write_text('\n'.join([
            '# Synthetic authored finding, not measured', *replay._count_table(saved),
            '', replay.block(replay.FENCE, saved)]))
        self.commit('Remove old text and retain a synthetic two-panel handoff')
        self.revision = self.git('rev-parse', 'HEAD').stdout.strip()
        self.review = self.root / 'review.json'
        self.destination = self.root / 'finding.bundle'

    def git(self, *args, directory=None, check=True):
        return subprocess.run(['git', '-C', str(directory or self.repo), '-c', 'user.name=Tuldok Tests',
                               '-c', 'user.email=tuldok-tests@example.invalid', *args],
                              capture_output=True, text=True, check=check)

    def commit(self, message):
        self.git('add', '.')
        self.git('commit', '-qm', message)

    def inventory(self):
        return {str(p.relative_to(self.repo)): p.read_bytes() for p in self.repo.rglob('*')
                if p.is_file() and '.git' not in p.relative_to(self.repo).parts}

    def cli(self, *arguments):
        env = {k: v for k, v in os.environ.items() if not k.startswith(('TULDOK_', 'PG'))}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        return subprocess.run([sys.executable, '-B', '-c', GUARD, json.dumps(list(map(str, arguments)))],
                              cwd=self.root, env=env, text=True, capture_output=True)

    def preview(self, *, snapshot=False):
        result = self.cli('preview-export', self.project, '--json', *(['--snapshot'] if snapshot else []))
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.review.write_text(result.stdout)
        self.assertEqual(report, v1.preview(self.project, current_only=snapshot))
        return report

    def export(self, *, destination=None, review=None, json_output=True):
        return self.cli('export', self.project, destination or self.destination, '--review', review or self.review,
                        *(['--json'] if json_output else []))

    def refused(self, **arguments):
        before = self.inventory()
        result = self.export(**arguments)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, '')
        self.assertNotIn('Traceback', result.stderr)
        self.assertEqual(before, self.inventory())
        self.assertFalse(self.destination.exists())
        return result.stderr

    def test_actual_history_and_snapshot_bundles_clone_with_the_reviewed_tree_and_scope(self):
        before = self.inventory()
        for snapshot in (False, True):
            with self.subTest(snapshot=snapshot):
                report = self.preview(snapshot=snapshot)
                sources = {run['source'] for row in report['comparisons'] for run in row['runs'].values()}
                self.assertEqual(sources, {'omitted'} if snapshot else {'included'})
                self.assertIn('older commits may include deleted files' if not snapshot else 'choose git history',
                              report['inventory'].lower())
                destination = self.root / f'finding-{snapshot}.bundle'
                result = self.export(destination=destination)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), dict(destination=str(destination), revision=self.revision,
                    current_only=snapshot, exported=True, published=False))
                peer = self.root / f'peer-{snapshot}'
                self.git('clone', '-q', str(destination), str(peer))
                self.assertEqual(self.git('rev-parse', 'HEAD^{tree}', directory=peer).stdout,
                                 self.git('rev-parse', 'HEAD^{tree}').stdout)
                self.assertEqual(self.git('rev-list', '--count', 'HEAD', directory=peer).stdout,
                                 '1\n' if snapshot else '2\n')
                available = self.git('cat-file', '-e', self.old_blob, directory=peer, check=False).returncode == 0
                self.assertEqual(available, not snapshot)
                self.assertFalse((peer / 'retired.txt').exists())
                self.assertEqual((peer / 'fit.py').read_bytes(), (self.repo / 'fit.py').read_bytes())
        self.assertEqual(before, self.inventory())
        self.assertEqual(self.git('status', '--porcelain').stdout, '')

    def test_review_is_required_and_full_report_mutations_are_not_approval(self):
        missing = self.cli('export', self.project, self.destination)
        self.assertEqual(missing.returncode, 2)
        self.assertFalse(self.destination.exists())
        original = self.preview()
        changes = [lambda r: r.update(current_only=True), lambda r: r.update(current_only=0),
                   lambda r: r.update(revision='b' * 40), lambda r: r.update(warnings=[]),
                   lambda r: r.update(inventory='not the reviewed tree'),
                   lambda r: r['comparisons'][0]['counts'][0].update(count=28),
                   lambda r: r.update(incomplete=0)]
        # Force a genuine changed warning list even if this fixture has no warnings.
        changes[3] = lambda r: r.update(warnings=['Invented warning'])
        for change in changes:
            with self.subTest(change=change):
                report = copy.deepcopy(original)
                change(report)
                self.review.write_text(json.dumps(report))
                self.refused()
        self.review.write_text(json.dumps(dict(revision=original['revision'], current_only=False)))
        self.refused()

    def test_malformed_unsafe_and_oversized_reviews_never_create_a_bundle(self):
        for value in (b'\xff', b'{}', b'not-json', b'{"current_only":false,"current_only":true}',
                      b'{"number":NaN}', b'{"a":' + b'[' * 2000 + b'0' + b']' * 2000 + b'}',
                      b'x' * (1024 * 1024 + 1)):
            with self.subTest(value=value[:20]):
                self.review.write_bytes(value)
                self.refused()
        self.preview()
        link = self.root / 'link.json'
        link.symlink_to(self.review)
        self.refused(review=link)
        fifo = self.root / 'review.fifo'
        os.mkfifo(fifo)
        self.refused(review=fifo)

    def test_stale_or_dirty_source_refuses_and_does_not_echo_uncommitted_content(self):
        self.preview()
        self.git('commit', '--allow-empty', '-qm', 'Advance after review')
        self.assertIn('preview changed', self.refused())
        self.preview()
        secret = 'Uncommitted synthetic text must not appear in errors'
        (self.repo / 'local.txt').write_text(secret)
        error = self.refused()
        self.assertIn('Commit or set aside', error)
        self.assertNotIn(secret, error)

    def test_existing_and_in_repository_destinations_are_not_overwritten(self):
        self.preview()
        destination = self.root / 'existing.bundle'
        destination.write_bytes(b'keep existing bytes')
        self.refused(destination=destination)
        self.assertEqual(destination.read_bytes(), b'keep existing bytes')
        protected = self.root / 'protected'
        protected.write_bytes(b'keep protected bytes')
        link = self.root / 'alias.bundle'
        link.symlink_to(protected)
        self.refused(destination=link)
        self.assertEqual(protected.read_bytes(), b'keep protected bytes')
        self.assertIn('outside the repository', self.refused(destination=self.repo / 'inside.bundle'))

    def test_existing_incomplete_warning_remains_visible_without_becoming_scientific_acceptance(self):
        path = self.repo / 'HANDOFF.md'
        (self.repo / 'disputed.md').write_text(path.read_text().replace('| 29/32 |', '| 28/32 |'))
        self.commit('Keep a disclosed disputed synthetic count')
        review = self.preview()
        self.assertTrue(review['incomplete'])
        self.assertIn('disputed.md', ' '.join(review['warnings']))
        self.assertEqual([r['path'] for r in review['comparisons']], ['HANDOFF.md'])
        result = self.export()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)['published'])
        self.assertTrue(self.destination.is_file())

    def test_full_history_refuses_shallow_source_while_snapshot_stays_available(self):
        shallow = self.root / 'shallow'
        self.git('clone', '-q', '--depth=1', self.repo.as_uri(), str(shallow))
        project = shallow / 'project'
        result = self.cli('preview-export', project, '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.review.write_text(result.stdout)
        result = self.cli('export', project, self.destination, '--review', self.review, '--json')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('incomplete history', result.stderr)
        self.assertFalse(self.destination.exists())
        result = self.cli('preview-export', project, '--snapshot', '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.review.write_text(result.stdout)
        result = self.cli('export', project, self.destination, '--review', self.review, '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.destination.is_file())
        self.assertEqual(self.git('status', '--porcelain', directory=shallow).stdout, '')

    def test_shared_exporter_rechecks_head_after_complete_preview_match(self):
        from tuldok_project.__main__ import main
        self.preview()
        original = v1.export
        def advance_then_export(directory, destination, *, reviewed):
            self.git('commit', '--allow-empty', '-qm', 'Advance between preview and bundle')
            return original(directory, destination, reviewed=reviewed)
        output, errors = io.StringIO(), io.StringIO()
        with patch.object(v1, 'export', side_effect=advance_then_export), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            status = main(['export', str(self.project), str(self.destination), '--review', str(self.review), '--json'])
        self.assertEqual(status, 1)
        self.assertEqual(output.getvalue(), '')
        self.assertIn('revision changed', errors.getvalue())
        self.assertFalse(self.destination.exists())

    def test_text_confirmation_is_local_only_and_review_formatting_does_not_matter(self):
        report = self.preview(snapshot=True)
        self.review.write_text(json.dumps(report, sort_keys=True, separators=(',', ':')))
        result = self.export(json_output=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Saved local snapshot bundle:', result.stdout)
        self.assertIn('Nothing was pushed or published.', result.stdout)
        self.assertEqual(self.git('status', '--porcelain').stdout, '')


if __name__ == '__main__':
    unittest.main()
