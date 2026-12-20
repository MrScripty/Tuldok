"""Existing note reading and unchecked decision discovery without a database driver."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

from tuldok_project import case_notes, folder, operations, replay, v1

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
def forbidden(*args, **kwargs):
    raise AssertionError('Reading a note must not connect or execute project code')
socket.socket.connect = forbidden
popen = subprocess.Popen
allowed_git = {'rev-parse', 'ls-tree', 'cat-file'}
def process(command, *args, **kwargs):
    assert sys.argv[4] == 'git', 'This read must not start a process'
    assert isinstance(command, list) and len(command) > 3 and command[:1] == ['git']
    assert command[1] == '-C' and command[3] in allowed_git and not kwargs.get('shell'), command
    return popen(command, *args, **kwargs)
subprocess.Popen = process
from tuldok_project import folder, v1
from tuldok_project.__main__ import main
mode, directory, name = sys.argv[1:4]
name = None if name == '-' else name
status = 0
try:
    if mode == 'note-api':
        result = folder.read_note(directory, name)
    elif mode == 'decision-api':
        result = v1.read_decision(directory, note=name, include_handoff=sys.argv[4] == 'git')
    else:
        if mode == 'argv-cli':
            argv = json.loads(sys.argv[5])
        elif mode == 'note-cli':
            argv = ['note', directory, name, *sys.argv[5:]]
        else:
            argv = ['saved-case', directory] + (['--note', name] if name is not None else [])
            if mode == 'summary-cli':
                argv.append('--summary')
            argv.extend(sys.argv[5:])
        try:
            status = main(argv)
        except SystemExit as error:
            status = error.code
except v1.Error as error:
    if mode.endswith('-api'):
        print(json.dumps(dict(code=error.code, message=str(error), references=error.references)))
    else:
        raise
    status = 1
else:
    if mode.endswith('-api'):
        print(json.dumps(result, sort_keys=True))
assert not attempts
assert not any(n == 'psycopg' or n.startswith('psycopg.') for n in sys.modules)
assert not {'tuldok_project.store', 'tuldok_project.builds', 'tuldok_project.workspace'} & sys.modules.keys()
sys.exit(status)
'''


def study():
    saved = dict(format='tuldok_replay_v1', project='a' * 32,
                 validation=['steps/score'], final=[], validation_inputs='1' * 64,
                 all_inputs='1' * 64, runs={'steps/score': dict(run='b' * 32, commit='c' * 40,
                                                           files={'result': 'd' * 64})})
    interpretation = dict(question='Synthetic question?', outcome='Authored outcome.',
                          evidence='Only a declaration.', limitation='Nothing was run.',
                          next_experiment='Review an appropriate control.')
    return '\n'.join([*case_notes.study_intro(saved, interpretation, 'project', {}, 'finding.md'),
                      replay.block(replay.FENCE, saved)])


class OfflineNotes(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = self.root / 'project'
        self.notes = self.project / 'notes'
        self.notes.mkdir(parents=True)
        (self.project / 'tuldok.json').write_text(json.dumps(dict(format='tuldok_project_v1', id='a' * 32,
                                                               name='Synthetic offline notes', code_root='..')))
        (self.root / 'fit.py').write_text('raise AssertionError("Project code must not run")\n')
        self.note = self.notes / 'finding.md'
        self.note.write_text(study())

    def invoke(self, mode, name='-', *, git=False, extra=(), project=None, text=True, cwd=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith('TULDOK_')}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        r = subprocess.run([sys.executable, '-B', '-c', GUARD, mode, str(project or self.project),
                            name, 'git' if git else 'no-process', *extra], cwd=cwd or self.root,
                           env=env, text=text, capture_output=True)
        self.assertNotIn('Traceback' if text else b'Traceback', r.stderr)
        return r

    def inventory(self):
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob('*')
                if p.is_file() and not p.is_symlink() and '.git' not in p.relative_to(self.root).parts}

    def decision(self, name='-'):
        a, b = self.invoke('decision-api', name), self.invoke('decision-cli', name)
        self.assertEqual(a.returncode, b.returncode, a.stderr + b.stderr)
        if a.returncode:
            error = json.loads(a.stdout)
            self.assertIn(error['message'], b.stderr)
            self.assertEqual(b.stdout, '')
            return None, error
        self.assertEqual(json.loads(a.stdout), json.loads(b.stdout))
        return json.loads(a.stdout), None

    def test_nested_note_cli_reads_exact_text_without_requiring_a_manifest(self):
        (self.notes / 'nested').mkdir()
        path = self.notes / 'nested' / 'plain.md'
        path.write_text('Unicode café, no newline')
        (self.project / 'tuldok.json').unlink()
        before = self.inventory()
        api = self.invoke('note-api', 'nested/plain.md')
        cli = self.invoke('note-cli', 'nested/plain.md')
        self.assertEqual((api.returncode, cli.returncode), (0, 0), api.stderr + cli.stderr)
        self.assertEqual(json.loads(api.stdout), dict(path='nested/plain.md', text=path.read_text()))
        self.assertEqual(cli.stdout, path.read_text() + '\n')
        self.assertEqual(self.inventory(), before)

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Tuldok Tests',
                               '-c', 'user.email=tuldok-tests@example.invalid', *args], check=True,
                              text=True, capture_output=True).stdout.strip()

    def pin_notes(self):
        self.git('init', '--quiet')
        self.git('config', 'core.autocrlf', 'false')
        self.git('add', '.')
        self.git('commit', '--quiet', '-m', 'Commit methods')
        return self.git('rev-parse', 'HEAD')

    def test_pinned_note_reads_exact_nested_utf8_not_dirty_working_copy(self):
        (self.project / 'tuldok.json').unlink()
        nested = self.notes / 'nested'
        nested.mkdir()
        note = nested / 'methods.md'
        pinned = 'Locally authored method: café\r\nNo final newline'.encode('utf-8')
        note.write_bytes(pinned)
        revision = self.pin_notes()
        note.write_text('Contradictory working methods')
        before = self.inventory()

        working = self.invoke('note-cli', 'nested/methods.md')
        actual = self.invoke('note-cli', 'nested/methods.md', git=True, extra=('--revision', revision), text=False)
        self.assertEqual(working.stdout, 'Contradictory working methods\n')
        self.assertEqual((actual.returncode, actual.stdout, actual.stderr), (0, pinned, b''))
        self.assertEqual(self.inventory(), before)

        self.git('add', '.')
        self.git('commit', '--quiet', '-m', 'Replace methods in later revision')
        note.unlink()
        absent = self.invoke('note-cli', 'nested/methods.md', git=True, extra=('--revision', revision), text=False)
        self.assertEqual((absent.returncode, absent.stdout, absent.stderr), (0, pinned, b''))

    def test_pinned_note_refuses_unsafe_objects_paths_and_revision_selectors(self):
        (self.notes / 'link.md').symlink_to(self.note.name)
        (self.notes / 'linked-dir').symlink_to('.')
        (self.notes / 'directory').mkdir()
        (self.notes / 'directory' / 'file.md').write_text('A file in a directory')
        (self.notes / 'bad.md').write_bytes(b'\xff')
        (self.notes / 'big.md').write_bytes(b'x' * (folder.NOTE_LIMIT + 1))
        (self.notes / 'full.md').write_bytes(b'x' * folder.NOTE_LIMIT)
        revision = self.pin_notes()
        self.git('tag', '-a', 'named', '-m', 'Tag is not a pinned commit object')
        wrong_revisions = ('HEAD', revision[:12], '0' * len(revision), self.git('rev-parse', 'named'))
        wrong_paths = ('../fit.py', 'directory/../finding.md', '/fit.py', 'directory//file.md',
                       'missing.md', 'link.md', 'linked-dir/finding.md', 'directory', 'bad.md', 'big.md')
        failures = [(name, revision) for name in wrong_paths]
        failures.extend((self.note.name, selection) for selection in wrong_revisions)
        for name, selected in failures:
            with self.subTest(name=name, selected=selected):
                actual = self.invoke('note-cli', name, git=True, extra=('--revision', selected))
                self.assertEqual(actual.returncode, 1, actual.stderr + actual.stdout[:120])
                self.assertEqual(actual.stdout, '')
                self.assertTrue(actual.stderr)
        full = self.invoke('note-cli', 'full.md', git=True, extra=('--revision', revision), text=False)
        self.assertEqual((full.returncode, len(full.stdout), full.stderr), (0, folder.NOTE_LIMIT, b''))

    def test_named_and_default_studies_are_unchecked_and_share_the_existing_parser(self):
        before = self.inventory()
        named, _ = self.decision('finding.md')
        self.assertEqual(named['study']['state'], 'unchecked')
        self.assertEqual(named['study']['outcome'], 'Authored outcome.')
        self.assertNotIn('comparison', named['study'])
        summary = self.invoke('summary-cli', 'finding.md')
        self.assertEqual(summary.returncode, 0, summary.stderr)
        self.assertIn('author interpretation unchecked', summary.stdout)
        self.assertIn('Preview validation only', summary.stdout)
        self.assertEqual(before, self.inventory())
        self.note.rename(self.notes / case_notes.SAVED_PATH)
        default, _ = self.decision()
        self.assertEqual(default['study'], named['study'])

    def test_summary_preserves_study_history_but_does_not_suggest_an_unreplayable_receipt(self):
        from test_tuldok_project_offline_receipt import GUARD as receipt_guard

        project_id = 'a' * 32
        saved, blocks = replay.read_handoff(project_id, self.note.read_text())
        selection = {key: blocks[case_notes.STUDY_FENCE][key] for key in (
            'question', 'outcome', 'evidence', 'limitation', 'next_experiment')}
        source = saved['runs']['steps/score']
        validation = ['steps/score', 'steps/control']
        runs = {**saved['runs'], 'steps/control': dict(source, run='e' * 32)}
        default = self.notes / case_notes.SAVED_PATH
        for label, chosen, problem in (
                ('complete', runs, None),
                ('missing', saved['runs'], 'Missing target citations.'),
                ('unselected', {**runs, 'steps/other': source}, 'Check the receipt targets and output names.')):
            bound = dict(saved, validation=validation, runs=chosen)
            text = '\n'.join([*case_notes.study_intro(bound, selection, 'project', {}, self.note.name),
                              replay.block(replay.FENCE, bound)])
            for selector, note in ((self.note.name, self.note), ('-', default)):
                with self.subTest(case=label, note=selector):
                    note.write_text(text)
                    before = self.inventory()
                    raw, _ = self.decision(selector)
                    self.assertEqual(raw['study']['state'], 'unchecked')
                    self.assertEqual(raw['study']['validation'], validation)
                    self.assertNotIn('study_citation_problem', raw)
                    # The reader still has the exact source and forensic-history selector.
                    self.assertEqual(note.read_text(), text)
                    summary = self.invoke('summary-cli', selector)
                    self.assertEqual((summary.returncode, summary.stderr), (0, ''))
                    self.assertIn('author interpretation unchecked', summary.stdout)
                    self.assertIn('Review an appropriate control.', summary.stdout)
                    env = {k: v for k, v in os.environ.items() if not k.startswith('TULDOK_')}
                    env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
                    named = subprocess.run([sys.executable, '-B', '-c', receipt_guard, 'cli',
                                            str(self.project), str(note), '--json'],
                                           cwd=self.root, env=env, capture_output=True, text=True, timeout=30)
                    commands = [shlex.split(line) for line in summary.stdout.splitlines() if line.startswith('tu ')]
                    if problem:
                        self.assertEqual((named.returncode, named.stdout, named.stderr.strip()), (1, '', problem))
                        self.assertIn('Validation citation problem: ' + problem, summary.stdout)
                        self.assertIn('metadata only', summary.stdout)
                        self.assertNotIn('Preview validation only', summary.stdout)
                        self.assertEqual(commands, [['tu', 'saved-case', str(self.project), '--note', note.name,
                                                     '--check', raw['study']['checksum'], '--history', '--text']])
                    else:
                        self.assertEqual((named.returncode, named.stderr), (0, ''))
                        self.assertIn('Preview validation only', summary.stdout)
                        self.assertTrue(any(command[:2] == ['tu', 'resume'] for command in commands))
                        self.assertNotIn('Validation citation problem:', summary.stdout)
                    self.assertEqual(self.inventory(), before)

    def test_note_refusals_preserve_paths_limits_and_utf8_rules(self):
        (self.notes / 'linked.md').symlink_to(self.note)
        (self.notes / 'linked-dir').symlink_to(self.notes)
        (self.notes / 'bad.md').write_bytes(b'\xff')
        (self.notes / 'big.md').write_bytes(b'x' * (folder.NOTE_LIMIT + 1))
        (self.notes / 'directory.md').mkdir()
        os.mkfifo(self.notes / 'fifo.md')
        for name in ('../fit.py', 'missing.md', 'linked.md', 'linked-dir/finding.md', 'bad.md', 'big.md',
                     'directory.md', 'fifo.md'):
            with self.subTest(name=name):
                a, b = self.invoke('note-api', name), self.invoke('note-cli', name)
                self.assertEqual((a.returncode, b.returncode), (1, 1), a.stderr + b.stderr)
                error = json.loads(a.stdout)
                self.assertEqual(error['code'], 'not-found')
                self.assertEqual(error['references'], [name])
                self.assertIn(error['message'], b.stderr)
                self.assertEqual(b.stdout, '')
        (self.notes / 'full.md').write_bytes(b'x' * folder.NOTE_LIMIT)
        accepted = self.invoke('note-api', 'full.md')
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertEqual(len(json.loads(accepted.stdout)['text']), folder.NOTE_LIMIT)

    def test_missing_default_is_optional_but_named_and_invalid_defaults_are_not(self):
        self.assertIsNone(self.decision()[0]['decision'])
        for name in ('missing.md', '../finding.md'):
            _, error = self.decision(name)
            self.assertIn(error['code'], ('not-found', 'invalid'))
        default = self.notes / case_notes.SAVED_PATH
        default.symlink_to(self.note)
        self.assertEqual(self.decision()[1]['code'], 'not-found')
        default.unlink()
        default.write_text('A corrupt decision is not an absent decision')
        self.assertEqual(self.decision()[1]['code'], 'invalid')
        default.unlink()
        self.notes.rename(self.project / 'real-notes')
        self.notes.symlink_to(self.project / 'real-notes')
        self.assertEqual(self.decision()[1]['code'], 'not-found')

    def test_summary_does_not_admit_execution_selectors(self):
        for extra in (['--check', 'a' * 64], ['--view'], ['--followup', '1'], ['--history']):
            r = self.invoke('summary-cli', 'finding.md', extra=extra)
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertEqual(r.stdout, '')

    def test_only_missing_default_can_fall_back_to_the_committed_handoff(self):
        def git(*args):
            return subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Tuldok Tests',
                                   '-c', 'user.email=tuldok-tests@example.invalid', *args], check=True,
                                  text=True, capture_output=True)
        handoff = self.root / 'HANDOFF.md'
        handoff.write_text('Committed synthetic context; no result checked.\n')
        git('init', '-q'); git('add', '.'); git('commit', '-qm', 'Record synthetic context')
        commit = git('rev-parse', 'HEAD').stdout.strip()
        handoff.write_text('Uncommitted replacement must not be read\n')
        result = self.invoke('decision-api', git=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data['handoff']['commit'], commit)
        self.assertEqual(data['handoff']['state'], 'unchecked')
        self.assertIn('Committed synthetic', data['handoff']['text'])
        self.assertNotIn('Uncommitted', data['handoff']['text'])
        summary = self.invoke('summary-cli', git=True)
        self.assertEqual(summary.returncode, 0, summary.stderr)
        self.assertIn('author report unchecked', summary.stdout)
        self.assertIn('Committed synthetic', summary.stdout)
        self.assertNotIn('Read the exact committed handoff from the repository root:', summary.stdout)
        (self.notes / case_notes.SAVED_PATH).symlink_to(self.note)
        refused = self.invoke('summary-cli', git=True)
        self.assertEqual(refused.returncode, 1)
        self.assertNotIn('Committed synthetic', refused.stdout)

    def test_cold_split_project_discovers_only_its_bound_committed_root_handoff(self):
        from test_tuldok_project_offline_receipt import markdown, receipt

        def git(*args):
            return subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Tuldok Tests',
                                   '-c', 'user.email=tuldok-tests@example.invalid', '-c', 'commit.gpgsign=false',
                                   *args], check=True, text=True, capture_output=True).stdout.strip()

        git('init', '-q')
        code = self.root / 'code'
        code.mkdir()
        (code / 'fit.py').write_text('raise AssertionError("Do not execute")\n')
        handoff = self.root / 'HANDOFF.md'
        other = self.root / 'other'
        other.mkdir()
        manifest = self.project / 'tuldok.json'
        initial = json.loads(manifest.read_bytes())
        manifest.write_text(json.dumps(dict(initial, code_root='../code')))
        (other / 'tuldok.json').write_text(json.dumps(dict(initial, id='b' * 32, code_root='../code')))
        captured = markdown(receipt())
        # A committed separate code-root document is not the repository-root handoff.
        (code / 'HANDOFF.md').write_text(captured + '\nAlternate code-root note')
        handoff.write_text(captured)
        git('add', '.'); git('commit', '-qm', 'Commit the bound root receipt')
        pinned = git('rev-parse', 'HEAD')
        clone = self.root.parent / (self.root.name + '-recipient')
        subprocess.run(['git', 'clone', '-q', '--no-local', str(self.root), str(clone)], check=True,
                       capture_output=True)
        from shutil import rmtree
        self.addCleanup(rmtree, clone)
        # A different, internally consistent working-copy receipt is not the discovered Git record.
        revised = receipt()
        revised['counts'][0]['count'] = 28
        dirty = '<!-- Working edit does not replace the committed receipt. -->\n' + markdown(revised)
        (clone / 'HANDOFF.md').write_text(dirty)
        clean_git_env = {name: value for name, value in os.environ.items()
                         if name not in {'GIT_NO_REPLACE_OBJECTS', 'GIT_NO_LAZY_FETCH'}}
        def cold_git(*args, data=None):
            return subprocess.check_output(['git', *args], cwd=clone, env=clean_git_env, input=data, text=True)
        subject = pinned + ':HANDOFF.md'
        old_blob = cold_git('rev-parse', subject).strip()
        new_blob = cold_git('hash-object', '-w', '--stdin', data='Synthetic replacement, not the committed receipt.\n')
        self.assertNotEqual(old_blob, new_blob.strip())
        cold_git('replace', old_blob, new_blob.strip())
        self.addCleanup(cold_git, 'replace', '-d', old_blob)
        self.assertNotEqual(cold_git('--no-pager', 'show', subject), captured)
        found = self.invoke('decision-api', git=True, project=clone / 'project')
        self.assertEqual((found.returncode, found.stderr), (0, ''))
        self.assertEqual(json.loads(found.stdout)['handoff'], dict(commit=pinned, text=captured, state='unchecked',
                         validation=receipt()['validation'], final=receipt()['final']))
        shown = self.invoke('summary-cli', git=True, project=clone / 'project')
        self.assertEqual((shown.returncode, shown.stderr), (0, ''))
        self.assertIn('author report unchecked', shown.stdout)
        self.assertNotIn('Alternate code-root note', shown.stdout)
        self.assertNotIn('Working edit', shown.stdout)
        self.assertIn('Use tu resume PROJECT HANDOFF.md --summary only to read a working-copy receipt.', shown.stdout)
        [command] = [line for line in shown.stdout.splitlines() if line.endswith(f' show {subject}')]
        # Execute the developer-authored test's fixed grammar only after exact token comparison.
        expected = ['GIT_NO_REPLACE_OBJECTS=1', 'GIT_NO_LAZY_FETCH=1', 'git', '--no-pager', 'show', subject]
        self.assertEqual(shlex.split(command), expected)
        self.assertIn('Read the exact committed handoff in a shell from the repository root:', shown.stdout)
        self.assertEqual(subprocess.check_output(['/bin/sh', '-c', command], cwd=clone, env=clean_git_env,
                                                 text=True), captured)
        from tuldok_project import v1
        working = v1.read_receipt(clone / 'project', clone / 'HANDOFF.md')
        self.assertEqual((working['state'], working['counts'][0]['count']), ('unchecked', 28))
        self.assertIn('29/32', captured)
        foreign = self.invoke('decision-api', git=True, project=clone / 'other')
        self.assertEqual((foreign.returncode, foreign.stderr), (0, ''))
        self.assertNotIn('handoff', json.loads(foreign.stdout))

        for label, text in (('wrong project', markdown(dict(receipt(), project='b' * 32))),
                            ('prose only', 'Unbound repository prose\n'),
                            ('malformed receipt', captured.replace('| 29/32 |', '| 28/32 |')),
                            ('no root handoff', None), ('root symlink', None)):
            with self.subTest(label=label):
                handoff.unlink(missing_ok=True)
                if label == 'root symlink':
                    handoff.symlink_to('code/HANDOFF.md')
                elif text is not None:
                    handoff.write_text(text)
                git('add', '.'); git('commit', '-qm', label)
                result = self.invoke('decision-api', git=True)
                self.assertEqual((result.returncode, result.stderr), (0, ''))
                self.assertNotIn('handoff', json.loads(result.stdout))
                self.assertEqual(git('status', '--porcelain'), '')

    def test_sibling_projects_find_only_their_bound_handoff_at_the_same_git_revision(self):
        from test_tuldok_project_offline_receipt import markdown, receipt

        root_handoff = self.root / 'HANDOFF.md'
        root_handoff.write_text('# Control report\\n\\n' + markdown(receipt()))
        nested = self.root / "variant's study"
        nested.mkdir()
        (self.root / 'code').mkdir()
        (self.root / 'code' / 'check.py').write_text('raise AssertionError("Do not execute")\\n')
        manifest = dict(format='tuldok_project_v1', id='b' * 32, name='Variant experiment', code_root='../code')
        (nested / folder.PROJECT_FILE).write_text(json.dumps(manifest))
        handoff = nested / 'HANDOFF.md'
        nested_receipt = {**receipt(), 'project': manifest['id']}
        captured = '# Variant report\\n\\n' + markdown(nested_receipt)
        handoff.write_text(captured)
        # A matching root receipt has priority over any nested file for that same project.
        (self.project / 'HANDOFF.md').write_text('# Lower priority control note\\n\\n' + markdown(receipt()))
        revision = self.pin_notes()
        before = self.inventory()
        control = self.invoke('decision-api', git=True)
        self.assertEqual((control.returncode, control.stderr), (0, ''))
        self.assertEqual(json.loads(control.stdout)['handoff']['text'], root_handoff.read_text())
        self.assertNotIn('path', json.loads(control.stdout)['handoff'])
        other = self.invoke('decision-api', git=True, project=nested)
        self.assertEqual((other.returncode, other.stderr), (0, ''))
        path = nested.name + '/HANDOFF.md'
        self.assertEqual(json.loads(other.stdout)['handoff'],
                         {'path': path, 'commit': revision, 'state': 'unchecked', 'text': captured,
                          'validation': nested_receipt['validation'], 'final': nested_receipt['final']})
        shown = self.invoke('summary-cli', git=True, project=nested)
        self.assertEqual((shown.returncode, shown.stderr), (0, ''))
        self.assertIn('Variant report', shown.stdout)
        self.assertNotIn('Control report', shown.stdout)
        [command] = [line for line in shown.stdout.splitlines() if line.startswith('GIT_NO_REPLACE_OBJECTS=')]
        expected = ['GIT_NO_REPLACE_OBJECTS=1', 'GIT_NO_LAZY_FETCH=1', 'git', '--no-pager', 'show', f'{revision}:{path}']
        self.assertEqual(shlex.split(command), expected)
        env = {**os.environ, **dict(option.split('=', 1) for option in expected[:2])}
        self.assertEqual(subprocess.check_output(expected[2:], cwd=nested, env=env, text=True), captured)
        self.assertEqual(self.inventory(), before)

        handoff.write_text('Working copy must not be used')
        dirty = self.invoke('decision-api', git=True, project=nested)
        self.assertEqual((dirty.returncode, dirty.stdout, dirty.stderr), (other.returncode, other.stdout, other.stderr))

        for kind, invalid in (
                ('missing', None), ('link', None), ('foreign ID', root_handoff.read_bytes()),
                ('unbound prose', b'No receipt'), ('corrupt block', captured.replace('| 29/32 |', '| 28/32 |').encode()),
                ('invalid UTF-8', b'\\xff'), ('oversize', b'x' * (1024 * 1024 + 1))):
            with self.subTest(kind=kind):
                handoff.unlink(missing_ok=True)
                if kind == 'link':
                    handoff.symlink_to('../HANDOFF.md')
                elif invalid is not None:
                    handoff.write_bytes(invalid)
                self.git('add', '.')
                self.git('commit', '-qm', 'Candidate: ' + kind)
                found = self.invoke('decision-api', git=True, project=nested)
                self.assertEqual((found.returncode, found.stderr), (0, ''))
                self.assertNotIn('handoff', json.loads(found.stdout))
                self.assertNotIn('Variant report', found.stdout)
                self.assertNotIn('Control report', found.stdout)

        # A worktree manifest with a new identity cannot authorize another commit's receipt.
        self.git('checkout', '--detach', revision)
        (nested / folder.PROJECT_FILE).write_text(json.dumps({**manifest, 'id': 'c' * 32}))
        failed = self.invoke('decision-api', git=True, project=nested)
        self.assertEqual((failed.returncode, failed.stderr), (0, ''))
        self.assertNotIn('handoff', json.loads(failed.stdout))

    def test_summary_resume_hints_round_trip_option_like_project_paths(self):
        receipt_name = "reader's receipt.md"
        (self.root / receipt_name).write_text(study())

        def cli(*argv, git=False):
            return self.invoke('argv-cli', git=git, extra=(json.dumps(argv),))

        def resume_lines(result):
            self.assertEqual((result.returncode, result.stderr), (0, ''))
            return [line for line in result.stdout.splitlines() if line.startswith('tu resume ')]

        previous = self.project
        for name, prefix in (("reader's project", ''), ("-study's-case", './')):
            with self.subTest(name=name):
                selected = self.root / name
                previous.rename(selected)
                previous = selected
                before = self.inventory()
                project = prefix + name
                commands = resume_lines(cli('saved-case', '--summary', '--', name, git=True))
                self.assertEqual(commands, [shlex.join(argv) for argv in (
                    ['tu', 'resume', project, 'RECEIPT', '--summary'], ['tu', 'resume', project, 'RECEIPT'],
                )])
                summary, ordinary = [shlex.split(line)[1:] for line in commands]
                summary[2] = ordinary[2] = receipt_name
                unchecked = cli(*summary)
                self.assertEqual((unchecked.returncode, unchecked.stderr), (0, ''))
                self.assertIn('No plan or comparison was run.', unchecked.stdout)
                preview = cli(*ordinary)
                self.assertEqual((preview.returncode, preview.stdout), (2, ''))
                self.assertIn('No plan or comparison was run.', preview.stderr)
                self.assertIn('No database is set', preview.stderr)

                named, = resume_lines(cli('saved-case', '--summary', '--note', self.note.name, '--', name))
                self.assertEqual(named, shlex.join(['tu', 'resume', project, project + '/notes/' + self.note.name]))
                preview = cli(*shlex.split(named)[1:])
                self.assertEqual((preview.returncode, preview.stdout), (2, ''))
                self.assertIn('No plan or comparison was run.', preview.stderr)
                self.assertIn('No database is set', preview.stderr)
                self.assertEqual(self.inventory(), before)

    def test_named_study_followup_hint_pastes_from_an_option_like_checkout(self):
        manifest = self.project / folder.PROJECT_FILE
        fields = json.loads(manifest.read_text())
        fields.pop('code_root')
        manifest.write_text(json.dumps(fields))
        project_id = fields['id']
        study_bytes = self.note.read_bytes()
        saved, blocks = replay.read_handoff(project_id, study_bytes)
        study_check = blocks[case_notes.STUDY_FENCE]['checksum']
        incomplete = dict(saved, runs={})
        interpretation = {key: blocks[case_notes.STUDY_FENCE][key] for key in operations.STUDY_NOTE['required']}
        history_name = 'incomplete.md'
        history_text = '\n'.join([*case_notes.study_intro(incomplete, interpretation, 'PROJECT', {}, history_name),
                                  replay.block(replay.FENCE, incomplete)])
        (self.notes / history_name).write_text(history_text)
        _, history_blocks = replay.read_handoff(project_id, history_text)
        history_check = history_blocks[case_notes.STUDY_FENCE]['checksum']
        selection = dict(output='result', control='result', case='01', key='id', truth='truth',
                         prediction='prediction', baseline='baseline', reasoning='Inert example.',
                         limitation='Not measured.', next_experiment='Review the named study.',
                         studies=[dict(note=self.note.name, check=study_check)])
        observation = dict(outcome='both_correct', paired=1, unpaired=0, baseline_errors=0, selected_errors=0)
        case = case_notes._entry(saved, dict(selection=selection, observation=observation))
        initial = '\n'.join([replay.block(case_notes._FENCE, case), replay.block(replay.FENCE, saved)])
        (self.notes / case_notes.SAVED_PATH).write_text(initial)
        self.pin_notes()

        previous = self.project
        with tempfile.TemporaryDirectory() as recipients:
            for i, (name, prefix) in enumerate((("reader's project", ''), ("-study's-case", './'))):
                with self.subTest(name=name):
                    selected = self.root / name
                    previous.rename(selected)
                    previous = selected
                    self.git('add', '-A')
                    self.git('commit', '-qm', 'Keep the same notes at the selected folder')
                    clone = Path(recipients) / str(i)
                    subprocess.run(['git', 'clone', '-q', '--no-local', str(self.root), str(clone)], check=True)
                    subprocess.run(['git', '-C', str(clone), 'remote', 'remove', 'origin'], check=True)

                    def cli(*args, git=True):
                        return self.invoke('argv-cli', git=git, extra=(json.dumps(args),), cwd=clone)

                    shown = cli('saved-case', '--summary', '--note', self.note.name, '--', name)
                    self.assertEqual((shown.returncode, shown.stderr), (0, ''))
                    line, = [line for line in shown.stdout.splitlines() if line.startswith('tu case-followup ')]
                    case_path = f'{name}/notes/{case_notes.SAVED_PATH}'
                    self.assertEqual(line, shlex.join(['tu', 'case-followup', prefix + name, prefix + case_path,
                                                       '--from-study', self.note.name, '--check', study_check]))

                    def check(note, checksum, *flags):
                        return ['tu', 'saved-case', prefix + name, '--note', note, '--check', checksum, *flags]

                    default = cli('saved-case', '--summary', '--', name)
                    history = cli('saved-case', '--summary', '--note', history_name, '--', name)
                    for rendered, expected in (
                            (shown, [check(self.note.name, study_check)]),
                            (default, [check(case_notes.SAVED_PATH, case['checksum']),
                                       check(self.note.name, study_check)]),
                            (history, [check(history_name, history_check, '--history', '--text')])):
                        self.assertEqual((rendered.returncode, rendered.stderr), (0, ''))
                        checks = [shlex.split(line) for line in rendered.stdout.splitlines()
                                  if line.startswith('tu saved-case ')]
                        self.assertEqual(checks, expected)
                        for words in checks:
                            no_profile = cli(*words[1:], git=False)
                            self.assertEqual((no_profile.returncode, no_profile.stdout, no_profile.stderr), (
                                2, '', 'No database is set: pass --database-url or set TULDOK_DATABASE_URL.\n'))

                    working_study = clone / name / 'notes' / self.note.name
                    working_study.write_text('Working edit; the draft must cite the committed study.')
                    draft = cli(*shlex.split(line)[1:])
                    self.assertEqual((draft.returncode, draft.stderr), (0, ''))
                    record, _ = case_notes.recorded(project_id, draft.stdout)
                    [linked] = record['followups']
                    self.assertEqual(linked['comparison'], dict(path=f'notes/{self.note.name}',
                                                               sha256=hashlib.sha256(study_bytes).hexdigest()))
                    self.assertEqual((clone / case_path).read_text(), initial)
                    self.assertEqual(working_study.read_text(), 'Working edit; the draft must cite the committed study.')

    def test_summary_points_to_committed_proposals_without_replacing_a_saved_study(self):
        from test_decision_proposal import DecisionProposalTests

        fixture = DecisionProposalTests('test_preview_and_reopen_are_exact_scoped_and_never_write')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        revision = fixture.saved()
        clone = self.root / "cold recipient's clone"
        subprocess.run(['git', 'clone', '-q', '--no-local', str(fixture.repo), str(clone)], check=True)
        subprocess.run(['git', '-C', str(clone), 'remote', 'remove', 'origin'], check=True)
        selected = clone / fixture.project.name
        inventory = self.inventory()
        shown = self.invoke('summary-cli', git=True, project=selected)
        self.assertEqual((shown.returncode, shown.stderr), (0, ''))
        self.assertIn('No saved validation decision.', shown.stdout)
        self.assertNotIn(fixture.selection['question'], shown.stdout)
        [proposal_command] = [line for line in shown.stdout.splitlines() if line.startswith('tu decision-proposal ')]
        expected = ['tu', 'decision-proposal', 'list', '--revision', 'FULL_COMMIT', '--', str(selected)]
        self.assertEqual(shlex.split(proposal_command), expected)
        historical = self.invoke('decision-cli', project=selected)
        self.assertEqual((historical.returncode, historical.stderr, json.loads(historical.stdout)),
                         (0, '', {'path': case_notes.SAVED_PATH, 'decision': None}))
        env = {name: value for name, value in os.environ.items() if not name.startswith('TULDOK_')}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        def call_in_clone(words):
            return subprocess.run([sys.executable, '-B', '-m', 'tuldok_project', *words],
                                  cwd=clone, env=env, capture_output=True, text=True)

        read = call_in_clone([revision if word == 'FULL_COMMIT' else word for word in expected[1:]])
        self.assertEqual((read.returncode, read.stderr), (0, ''))
        index = json.loads(read.stdout)
        self.assertEqual(index['revision'], revision)
        self.assertEqual(index['state'], 'authored-unchecked')
        self.assertEqual([item['note'] for item in index['proposals']], ['proposal.json'])
        self.assertEqual(self.inventory(), inventory)

        # A leading hyphen stays a positional folder after copying the command,
        # even when the project was originally opened after an option delimiter.
        selected.rename(clone / '-study')
        dashed = call_in_clone(['saved-case', '--summary', '--', '-study'])
        self.assertEqual((dashed.returncode, dashed.stderr), (0, ''))
        [command] = [line for line in dashed.stdout.splitlines() if line.startswith('tu decision-proposal ')]
        self.assertEqual(shlex.split(command), ['tu', 'decision-proposal', 'list', '--revision', 'FULL_COMMIT', '--', '-study'])
        replayed = call_in_clone([revision if word == 'FULL_COMMIT' else word for word in shlex.split(command)[1:]])
        # The renamed folder is not part of that historical tree. This is a
        # semantic Git refusal, not an argparse failure on the accepted folder.
        self.assertEqual((replayed.returncode, replayed.stderr), (1, ''))
        self.assertEqual(json.loads(replayed.stdout)['error']['code'], 'missing-project')

        # A project genuinely committed with a leading-dash folder also works
        # when the displayed command is copied unmodified except for the SHA.
        fixture.project = fixture.repo / '-study'
        original = fixture.repo / selected.name
        original.rename(fixture.project)
        moved_revision = fixture.commit('Move the proposal project in the source fixture')
        fixture.selection.update(directory=fixture.project, revision=moved_revision)
        dash_revision = fixture.saved()
        dash_clone = self.root / 'dash recipient'
        subprocess.run(['git', 'clone', '-q', '--no-local', str(fixture.repo), str(dash_clone)], check=True)
        subprocess.run(['git', '-C', str(dash_clone), 'remote', 'remove', 'origin'], check=True)
        read = subprocess.run([sys.executable, '-B', '-m', 'tuldok_project',
                               *[dash_revision if word == 'FULL_COMMIT' else word for word in shlex.split(command)[1:]]],
                              cwd=dash_clone, env=env, capture_output=True, text=True)
        self.assertEqual((read.returncode, read.stderr), (0, ''))
        self.assertEqual([item['note'] for item in json.loads(read.stdout)['proposals']], ['proposal.json'])

        named = self.invoke('summary-cli', self.note.name)
        self.assertEqual((named.returncode, named.stderr), (0, ''))
        self.assertIn('Validation study · author interpretation unchecked', named.stdout)
        self.assertIn('Preview validation only', named.stdout)
        self.assertNotIn('tu decision-proposal', named.stdout)
        unsafe = self.invoke('summary-cli', '../finding.md')
        self.assertEqual((unsafe.returncode, unsafe.stdout), (1, ''))
        self.assertNotIn('tu decision-proposal', unsafe.stderr)

    @unittest.skipUnless(importlib.util.find_spec('psycopg'), 'configured database client unavailable')
    def test_workspace_reexports_the_same_reader_and_size_limit(self):
        from tuldok_project import workspace
        self.assertIs(workspace.read_note, folder.read_note)
        self.assertEqual(workspace.NOTE_LIMIT, folder.NOTE_LIMIT)


if __name__ == '__main__':
    unittest.main()
