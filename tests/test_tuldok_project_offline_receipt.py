"""Read a synthetic existing-format handoff without a PostgreSQL driver or product store."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tuldok_project import folder, replay, v1

ROOT = Path(__file__).resolve().parents[1]

# This is an authored fixture, not a retained scientific observation. The declared
# final count is deliberately separate from validation, and has not been measured.
def receipt():
    return dict(format='tuldok_replay_v1', project='a' * 32,
                validation=['benchmarks/validation'], final=['benchmarks/final'],
                validation_inputs='1' * 64, all_inputs='2' * 64,
                runs={f'benchmarks/{name}#spatial': dict(run=run * 32, commit='c' * 40,
                      files={'results': 'd' * 64}) for name, run in [('validation', 'e'), ('final', 'f')]},
                counts=[dict(benchmark='final', subject='spatial', metric='error', above=0.01,
                             count=29, cases=32)])


def markdown(saved):
    return '\n'.join(['# Synthetic finding', 'Prose claims 29/32; review this prose separately.', '',
                      *replay._count_table(saved), '', replay.block(replay.FENCE, saved)])


# Fail on attempted driver import even where psycopg is installed. This is not a
# fake driver: the positive control proves the dependency is genuinely unavailable.
GUARD = r'''
import importlib.abc, json, socket, subprocess, sys
attempted_drivers = []
class UnavailableDriver(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] == 'psycopg':
            attempted_drivers.append(fullname)
            raise ModuleNotFoundError('Driver deliberately unavailable', name=fullname)
sys.meta_path.insert(0, UnavailableDriver())
try:
    import psycopg
except ModuleNotFoundError as error:
    assert error.name == 'psycopg'
else:
    raise AssertionError('The unavailable-driver positive control did not run')
assert attempted_drivers == ['psycopg']
attempted_drivers.clear()
def refused(*args, **kwargs):
    raise AssertionError('A receipt summary must not run a process or connect to a service')
socket.socket.connect = refused
subprocess.Popen = refused
from tuldok_project import v1
if sys.argv[1] == 'api':
    try:
        result = v1.read_receipt(sys.argv[2], sys.argv[3])
    except v1.Error as error:
        print(json.dumps(dict(code=error.code, message=str(error))))
        status = 1
    else:
        print(json.dumps(result, sort_keys=True))
        status = 0
else:
    from tuldok_project.__main__ import main
    status = main(['resume', sys.argv[2], sys.argv[3], '--summary', *sys.argv[4:]])
assert not any(name == 'psycopg' or name.startswith('psycopg.') for name in sys.modules)
assert not attempted_drivers
assert 'tuldok_project.store' not in sys.modules
assert 'tuldok_project.builds' not in sys.modules
sys.exit(status)
'''


class OfflineReceipt(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.project = self.root / 'project'
        self.project.mkdir()
        self.manifest = self.project / 'tuldok.json'
        self.manifest.write_text(json.dumps(dict(format='tuldok_project_v1', id='a' * 32,
                                                  name='Synthetic offline handoff')))
        self.note = self.root / 'HANDOFF.md'
        self.note.write_text(markdown(receipt()))

    def invoke(self, mode, *extra, project=None, note=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith('TULDOK_')}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        return subprocess.run([sys.executable, '-B', '-c', GUARD, mode,
                               str(project or self.project), str(note or self.note), *extra],
                              env=env, cwd=self.root, text=True, capture_output=True)

    def accepted(self):
        api = self.invoke('api')
        cli = self.invoke('cli', '--json')
        self.assertEqual(api.returncode, 0, api.stderr)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(api.stdout), json.loads(cli.stdout))
        return json.loads(api.stdout)

    def refused(self):
        api = self.invoke('api')
        cli = self.invoke('cli', '--json')
        self.assertEqual((api.returncode, cli.returncode), (1, 1), api.stderr + cli.stderr)
        error = json.loads(api.stdout)
        self.assertEqual(error['code'], 'invalid')
        self.assertIn(error['message'], cli.stderr)
        self.assertEqual(cli.stdout, '')
        self.assertNotIn('Traceback', api.stderr + cli.stderr)
        return error

    def test_driver_free_python_and_cli_agree_without_verifying_final_counts(self):
        before = {p: p.read_bytes() for p in (self.manifest, self.note)}
        result = self.accepted()
        self.assertEqual(result['state'], 'unchecked')
        self.assertEqual(result['counts'], receipt()['counts'])
        self.assertEqual(result['final'], ['benchmarks/final'])
        self.assertEqual(result['sha256'], hashlib.sha256(self.note.read_bytes()).hexdigest())
        self.assertNotIn('count_checks', result)
        text = self.invoke('cli')
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn('Unchecked count', text.stdout)
        self.assertIn('recorded 29/32', text.stdout)
        self.assertIn('A validation match leaves final unchecked', text.stdout)
        self.assertIn('No plan or comparison was run', text.stdout)
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        self.assertEqual(set(self.root.iterdir()), {self.project, self.note})
        self.assertEqual(set(self.project.iterdir()), {self.manifest})

    def test_marked_table_tampering_is_refused_for_each_selected_field(self):
        original = self.note.read_text()
        for before, after in [('| 29/32 |', '| 28/32 |'), ('| 29/32 |', '| 29/33 |'),
                              ('| 0.01 |', '| 0.02 |'), ('| Final |', '| Validation |'),
                              ('`spatial`', '`temporal`'), ('`error`', '`cost`'),
                              ('`final`', '`validation`')]:
            with self.subTest(field=before):
                # Only change the marked projection; the original receipt remains intact.
                self.note.write_text(original.replace(before, after))
                self.assertIn('count table', self.refused()['message'])

    def test_duplicate_and_unclosed_tables_refuse_but_legacy_json_still_reads(self):
        original = self.note.read_text()
        table = '\n'.join(replay._count_table(receipt()))
        for damaged in (original + '\n' + table,
                        original.replace(replay.COUNT_END, ''),
                        original.replace(replay.COUNT_START, '')):
            self.note.write_text(damaged)
            self.assertIn('count table', self.refused()['message'])
        saved = receipt()
        saved.pop('counts')
        self.note.write_text(json.dumps(saved))
        self.assertNotIn('counts', self.accepted())
        self.note.write_text(replay.block(replay.FENCE, saved))
        self.assertEqual(self.accepted()['state'], 'unchecked')

    def test_prose_is_not_certified_and_consistent_edits_are_still_unchecked(self):
        original = self.accepted()
        self.note.write_text(self.note.read_text().replace('Prose claims 29/32', 'Prose claims 28/32'))
        updated = self.accepted()
        self.assertEqual(updated['counts'], original['counts'])
        self.assertNotEqual(updated['sha256'], original['sha256'])
        # Consistently changing receipt and projection is a new unverified claim,
        # not tampering that this syntax/consistency-only inspection can detect.
        saved = receipt()
        saved['counts'][0]['count'] = 28
        self.note.write_text(markdown(saved))
        self.assertEqual(self.accepted()['counts'][0]['count'], 28)
        self.assertEqual(self.accepted()['state'], 'unchecked')

    def test_invalid_and_unsafe_inputs_share_existing_refusals(self):
        for value in ('broken', '{}', json.dumps(dict(receipt(), project='foreign')), 'x' * 262145):
            with self.subTest(value=value[:20]):
                self.note.write_text(value)
                self.refused()
        self.note.write_text(markdown(receipt()))
        alias = self.root / 'alias.md'
        alias.symlink_to(self.note)
        for mode in ('api', 'cli'):
            result = self.invoke(mode, note=alias)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn('Traceback', result.stderr)
        self.manifest.write_text('{}')
        self.assertIn('valid tuldok.json', self.refused()['message'])

    def test_summary_cannot_be_combined_with_execution_or_final_verification(self):
        for flags in (['--build'], ['--include-final'], ['--env', 'DATA=secret']):
            result = self.invoke('cli', *flags)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn('Use --summary alone', result.stderr)
            self.assertEqual(result.stdout, '')

    def test_fresh_clone_keeps_the_same_recorded_evidence_without_runtime(self):
        def git(*args):
            return subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Tuldok Tests',
                                   '-c', 'user.email=tuldok-tests@example.invalid', *args],
                                  check=True, capture_output=True, text=True)
        git('init', '-q')
        git('add', 'project/tuldok.json', 'HANDOFF.md')
        git('commit', '-qm', 'Record synthetic existing-format handoff')
        clone = self.root / 'recipient'
        git('clone', '--quiet', '--no-local', str(self.root), str(clone))
        result = self.invoke('api', project=clone / 'project', note=clone / 'HANDOFF.md')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), v1.read_receipt(self.project, self.note))

    @unittest.skipUnless(importlib.util.find_spec('psycopg'), 'configured driver not installed')
    def test_configured_store_reexports_the_same_error_and_manifest_reader(self):
        from tuldok_project import store
        self.assertIs(store.ProjectError, v1.Error)
        self.assertIs(store._read_project_file, folder.read_project_file)
        self.assertEqual(store._read_project_file(self.project), folder.read_project_file(self.project))
        error = v1.Error('Kept error', 'invalid', problems=['p'], references=['r'], files=['f'])
        self.assertIsInstance(error, store.ProjectError)
        self.assertEqual((error.code, error.problems, error.references, error.files),
                         ('invalid', ['p'], ['r'], ['f']))
