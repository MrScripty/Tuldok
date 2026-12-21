"""Preview an existing Git handoff without PostgreSQL, publication or project execution."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tuldok_project import case_notes, replay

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
    raise AssertionError('Export preview must not connect to a service')
socket.socket.connect = no_connection
original_popen = subprocess.Popen
allowed = {'rev-parse', 'status', 'ls-tree', 'cat-file', 'rev-list', 'ls-files', 'check-attr', 'archive'}
def read_git_only(command, *args, **kwargs):
    assert isinstance(command, list) and len(command) > 3
    assert command[0] == 'git' and command[1] == '-C' and command[3] in allowed, command
    assert not kwargs.get('shell'), 'No shell or project command is permitted'
    return original_popen(command, *args, **kwargs)
subprocess.Popen = read_git_only
from tuldok_project import v1, snapshot
from tuldok_project.__main__ import main
status = 0
if sys.argv[1] == 'api':
    try:
        result = v1.preview(sys.argv[2], current_only=sys.argv[3] == 'snapshot')
    except (ValueError, OSError, snapshot.SnapshotError) as error:
        print(str(error), file=sys.stderr)
        status = 1
    else:
        print(json.dumps(result, sort_keys=True))
else:
    flags = ['--snapshot'] if sys.argv[3] == 'snapshot' else []
    status = main(['preview-export', sys.argv[2], '--json', *flags])
assert not attempts
assert not any(n == 'psycopg' or n.startswith('psycopg.') for n in sys.modules)
assert not {'tuldok_project.store', 'tuldok_project.builds', 'tuldok_project.sweeps'} & sys.modules.keys()
sys.exit(status)
'''


class OfflineExport(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = self.root / 'project'
        self.project.mkdir()
        (self.project / 'tuldok.json').write_text(json.dumps(dict(
            format='tuldok_project_v1', id='a' * 32, name='Synthetic offline export', code_root='..')))
        (self.root / 'fit.py').write_text('raise AssertionError("Project code must not execute")\n')
        self.git('init', '-q')
        self.commit('Record an inert source and project manifest')
        self.source = self.git('rev-parse', 'HEAD').stdout.strip()
        # Authored existing-format receipt. No empirical result or product exists.
        self.receipt = dict(format='tuldok_replay_v1', project='a' * 32,
                            validation=['benchmarks/validation'], final=['benchmarks/final'],
                            validation_inputs='1' * 64, all_inputs='2' * 64,
                            runs={f'benchmarks/{name}#spatial': dict(
                                run=run * 32, commit=self.source, files={'results': 'd' * 64})
                                  for name, run in [('validation', 'e'), ('final', 'f')]},
                            counts=[dict(benchmark='final', subject='spatial', metric='error',
                                         above=0.01, count=29, cases=32)])
        self.note = self.root / 'HANDOFF.md'
        self.note.write_text('\n'.join(['# Synthetic finding; not measured',
            *replay._count_table(self.receipt), '', replay.block(replay.FENCE, self.receipt)]))
        self.commit('Record a synthetic two-panel handoff')

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Tuldok Tests',
                               '-c', 'user.email=tuldok-tests@example.invalid', *args],
                              capture_output=True, text=True, check=True)

    def commit(self, message):
        self.git('add', '.')
        self.git('commit', '-qm', message)

    def inventory(self):
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob('*')
                if p.is_file() and '.git' not in p.relative_to(self.root).parts and not p.is_symlink()}

    def preview(self, scope='history'):
        before = self.inventory()
        env = {key: value for key, value in os.environ.items() if not key.startswith('TULDOK_')}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        replies = []
        for mode in ('api', 'cli'):
            response = subprocess.run([sys.executable, '-B', '-c', GUARD, mode, str(self.project), scope],
                                      cwd=self.root, env=env, text=True, capture_output=True, timeout=30)
            self.assertNotIn('Traceback', response.stderr)
            replies.append(response)
        self.assertEqual(replies[0].returncode, replies[1].returncode)
        self.assertEqual(self.inventory(), before)
        if replies[0].returncode:
            self.assertEqual(replies[0].stdout, '')
            self.assertEqual(replies[1].stdout, '')
            self.assertEqual(replies[0].stderr, replies[1].stderr)
            return None, replies[0].stderr
        self.assertEqual(replies[0].stderr, '')
        self.assertEqual(replies[1].stderr, '')
        a, b = (json.loads(r.stdout) for r in replies)
        self.assertEqual(a, b)
        return a, ''

    def test_history_and_snapshot_preview_match_without_driver_or_execution(self):
        revision = self.git('rev-parse', 'HEAD').stdout.strip()
        for scope in ('history', 'snapshot'):
            with self.subTest(scope=scope):
                result, _ = self.preview(scope)
                self.assertEqual(result['revision'], revision)
                self.assertEqual(result['current_only'], scope == 'snapshot')
                self.assertFalse(result['incomplete'])
                row, = result['comparisons']
                self.assertEqual(row['path'], 'HANDOFF.md')
                self.assertEqual(row['validation'], ['benchmarks/validation'])
                self.assertEqual(row['final'], ['benchmarks/final'])
                self.assertEqual(row['counts'], self.receipt['counts'])
                for run in row['runs'].values():
                    self.assertEqual(run['commit'], self.source)
                    self.assertEqual(run['source'], 'omitted' if scope == 'snapshot' else 'included')
                self.assertIn('outputs unchecked', result['inventory'])
                self.assertIn('Unchecked count', result['inventory'])
                self.assertNotIn(str(self.root), result['inventory'])
                self.assertEqual(self.git('status', '--porcelain').stdout, '')

    def test_recorded_historical_file_prerequisites_are_disclosed_without_names_or_checks(self):
        guidance = ('Committed replay receipts record local file or directory prerequisites. This preview did not '
                    'check those historical requirements; review the receipts before replay.')
        study = dict(question='What changed?', outcome='Unchecked', evidence='Read the receipt',
                     limitation='Recorded only', next_experiment='Review the original sources')

        def note(filename, prerequisites, project=None):
            receipt = dict(self.receipt, final=[], runs={
                'benchmarks/validation#spatial': self.receipt['runs']['benchmarks/validation#spatial']})
            receipt.pop('counts')
            if project:
                receipt['project'] = project
            text = '\n'.join([*case_notes.study_intro(receipt, study, 'project', prerequisites, filename),
                              '', replay.block(replay.FENCE, receipt)])
            (self.root / filename).write_text(text)

        note('no-input.md', {})
        note('author.md', {'AUTHOR_SUPPLIED': 'author'})
        note('foreign.md', {'PRIVATE_NAME': 'file'}, 'b' * 32)
        note('invalid.md', {'PRIVATE_NAME': 'file'})
        invalid = self.root / 'invalid.md'
        invalid.write_text(invalid.read_text().replace('"file"', '"damaged"'))
        self.commit('Keep no-input, author-only, and invalid historical receipts')
        before, _ = self.preview()
        self.assertNotIn(guidance, before['warnings'])
        self.assertIn('AUTHOR_SUPPLIED', '\n'.join(before['warnings']))
        self.assertNotIn('PRIVATE_NAME', json.dumps(before))

        note('bound-file.md', {'ORIGINAL_FILE': 'file'})
        self.commit('Record a local file requirement in one historical receipt')
        file_only, _ = self.preview()
        self.assertEqual(file_only['warnings'].count(guidance), 1)
        self.assertNotIn('ORIGINAL_FILE', json.dumps(file_only))

        (self.root / 'bound-file.md').unlink()
        note('multiple.md', {'MIXED_INPUT': 'multiple'})
        self.commit('Record a mixed historical requirement instead')
        mixed_only, _ = self.preview()
        self.assertEqual(mixed_only['warnings'].count(guidance), 1)

        (self.root / 'multiple.md').unlink()
        note('bound-tree.md', {'ORIGINAL_TREE': 'tree'})
        self.commit('Record one historical directory requirement instead')
        tree_only, _ = self.preview()
        self.assertEqual(tree_only['warnings'].count(guidance), 1)

        note('bound-file.md', {'ORIGINAL_FILE': 'file'})
        note('multiple.md', {'MIXED_INPUT': 'multiple'})
        self.commit('Retain all recorded historical requirement kinds')
        for scope in ('history', 'snapshot'):
            with self.subTest(scope=scope):
                result, _ = self.preview(scope)
                self.assertEqual(result['warnings'].count(guidance), 1)
                self.assertEqual(result['inventory'].count(guidance), 1)
                self.assertEqual(set(result), set(before))
                self.assertEqual(result['incomplete'], before['incomplete'])
                self.assertEqual({row['path'] for row in result['comparisons']},
                                 {'HANDOFF.md', 'no-input.md', 'author.md', 'bound-file.md',
                                  'bound-tree.md', 'multiple.md'})
                self.assertIn('AUTHOR_SUPPLIED', '\n'.join(result['warnings']))
                for name in ('PRIVATE_NAME', 'ORIGINAL_FILE', 'ORIGINAL_TREE', 'MIXED_INPUT'):
                    self.assertNotIn(name, json.dumps(result))

    def test_disputed_table_and_link_are_not_promoted_to_accepted_receipts(self):
        (self.root / 'disputed.md').write_text(self.note.read_text().replace('| 29/32 |', '| 28/32 |'))
        (self.root / 'alias.md').symlink_to('HANDOFF.md')
        self.commit('Retain a synthetic disputed table and a link')
        result, _ = self.preview()
        self.assertTrue(result['incomplete'])
        self.assertEqual([row['path'] for row in result['comparisons']], ['HANDOFF.md'])
        self.assertIn('disputed.md', ' '.join(result['warnings']))
        self.assertEqual(self.git('status', '--porcelain').stdout, '')

    def test_dirty_checkout_still_refuses_before_producing_a_delivery(self):
        secret = 'Private local work must not travel'
        (self.root / 'uncommitted.txt').write_text(secret)
        result, error = self.preview()
        self.assertIsNone(result)
        self.assertIn('Commit or set aside outstanding changes', error)
        self.assertNotIn(secret, error)
        self.assertEqual({p.name for p in self.root.iterdir()},
                         {'.git', 'project', 'fit.py', 'HANDOFF.md', 'uncommitted.txt'})


if __name__ == '__main__':
    unittest.main()
