"""Exercise GUI authoring and independent CPU reproduction in two temporary installations.

Run with the Tuldok interpreter and supply the path to a Python 3.12 interpreter
with numpy 2.3.5. Requires Git, Node with WebSocket, Chromium and PostgreSQL tools.
Only an explicitly requested Git bundle survives the temporary installations.
"""
import argparse
import csv
import gc
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tuldok_project import desktop, desktop_git  # noqa: E402


@contextmanager
def installation(here):
    cluster = here / 'pg'
    admin = [sys.executable, 'scripts/local_postgres.py']
    subprocess.run([*admin, 'init', '--directory', cluster], cwd=ROOT, check=True)
    try:
        from scripts.local_postgres import configuration
        environment = dict(os.environ, TULDOK_DATABASE_URL=configuration(cluster),
                           TULDOK_PROJECT_HOME=str(here / 'products'), TULDOK_SETTINGS=str(here / 'settings.json'),
                           PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ['PATH'])
        yield environment
    finally:
        subprocess.run([*admin, 'stop', '--directory', cluster], cwd=ROOT, check=True)


def picker_action(env, repo, button, value):
    """Exercise the real Tk callbacks with scripted native dialog responses under Xvfb."""
    import tkinter
    with mock.patch.dict(os.environ, env):
        window = tkinter.Tk()
        picker = desktop.Picker(window)
        picker.files, picker.questions, picker.dialog = mock.Mock(), mock.Mock(), mock.Mock()
        picker.review_export = mock.Mock(return_value=True)
        picker.questions.askstring.return_value = value
        picker.files.askdirectory.return_value = str(repo)
        picker.files.askopenfilename.return_value = str(repo / 'project/tuldok.json')
        picker.files.asksaveasfilename.return_value = str(value)
        try:
            if button != 'new':
                picker.buttons['open'].invoke()
            picker.buttons[button].invoke()
            window.update()
            picker.dialog.showerror.assert_not_called()
            if button == 'export':
                revision, warnings = desktop_git.sharing_review(repo / 'project')
                picker.review_export.assert_called_once_with(
                    revision, desktop_git.preview(repo / 'project', revision, warnings), False)
                if warnings or 'project/results/routing.csv' not in picker.review_export.call_args.args[1]:
                    raise AssertionError('Review flagged incomplete Git transfer.')
        finally:
            if picker.workspace:
                picker.close()
            window.destroy()
    # No server thread is active here. Dispose callback cycles before starting another picker.
    del picker, window
    gc.collect()
    print('Picker exercised', button, flush=True)


def verify_transfer(repo, cpu, author):
    """Check both the shared tree and the objects needed to audit each measured row."""
    def git(*args):
        return subprocess.check_output(['git', '-C', repo, *args])
    files = git('ls-tree', '-r', '--name-only', 'HEAD').decode().splitlines()
    for path in files:
        if not (path in ('classify.py', 'check_model.py', 'evaluation/messages.txt', 'training/messages.txt',
                         'project/annotations/review.jsonl', 'project/results/routing.csv')
                or path.startswith('project/') and path.endswith('.json') and Path(path).name not in
                ('model.json', 'values.json', 'predictions.json', 'checks.json', 'weights.json')):
            raise AssertionError(f'Unexpected shared file {path}')
        raw = (repo / path).read_bytes()
        if any(os.fsencode(value) in raw for value in (cpu, author)):
            raise AssertionError(f'Private path in {path}')
    with (repo / 'project/results/routing.csv').open() as handle:
        citations = {r['commit'] for r in csv.DictReader(handle)}
    if len(citations) != 2:
        raise AssertionError('Expected two source revisions.')
    for commit in citations:
        if git('show', commit + ':classify.py') != (repo / 'classify.py').read_bytes():
            raise AssertionError('The cited classifier is missing or different.')
    print(f'Verified {len(files)} files and {len(citations)} producing revisions in the independent clone.', flush=True)


def exercise(here, cpu, phase, env, app=ROOT):
    repo = here / 'repository'
    subprocess.run(['node', 'tests/acceptance_project_workspace.cjs', repo / 'project', cpu,
                    '--text-study', here / phase], cwd=app, env=dict(env, TULDOK_TEST_PHASE=phase),
                   check=True, timeout=600)
    if phase in ('author', 'branch', 'publish'):
        project = repo / 'project'
        desktop.validate(project)
        if os.getenv('TULDOK_TEST_DESKTOP'):
            picker_action(env, repo, 'commit', phase)
        else:
            desktop_git.commit_project(project, desktop_git.project_changes(project), phase)
    if subprocess.check_output(['git', '-C', repo, 'status', '--porcelain']):
        raise RuntimeError('The research workflow left unexpected files behind.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cpu', type=Path)
    parser.add_argument('--peer-app', type=Path, default=ROOT, help='Separate Tuldok checkout with its own .venv')
    parser.add_argument('--peer-cpu', type=Path, help='Independent interpreter with NumPy')
    parser.add_argument('--bundle-out', type=Path, help='Keep the study history in a new local Git bundle')
    args = parser.parse_args()
    if args.peer_app != ROOT and not (args.peer_app / '.venv/bin/python').is_file():
        parser.error('The second checkout needs its own .venv.')
    for role in ('AUTHOR', 'COMMITTER'):
        os.environ['GIT_' + role + '_NAME'] = 'Study fixture'
        os.environ['GIT_' + role + '_EMAIL'] = 'test@example.invalid'
    with tempfile.TemporaryDirectory(prefix='routing-') as scratch:
        root = Path(scratch)
        first, peer = root / 'first', root / 'second'
        repo = first / 'repository'
        bundle = args.bundle_out.absolute() if args.bundle_out else root / 'routing.bundle'
        with installation(first) as environment:
            if os.getenv('TULDOK_TEST_DESKTOP'):
                picker_action(environment, repo, 'new', 'Message routing')
                project = repo / 'project'
            else:
                project = desktop.create_project(repo, 'Message routing')
            template = ROOT / 'examples' / 'text-intents'
            for script in ('classify.py', 'check_model.py'):
                shutil.copyfile(template / script, repo / script)
            # A slow check, a broken check, then the researcher's correction in their editor.
            check = repo / 'check_model.py'
            working = check.read_text()
            event = '{"format":"tuldok_progress_v1","stage":"checking","completed":1,"total":2,"metrics":{}}'
            check.write_text(f'import time\nprint({event!r}, flush=True)\ntime.sleep(120)\n' + working)
            for name in ('training', 'evaluation'):
                shutil.copytree(template / name, repo / name)
            subprocess.run(['git', 'add', '--', 'classify.py', 'check_model.py', 'training', 'evaluation', 'project/tuldok.json'],
                           cwd=repo, check=True)
            subprocess.run(['git', 'commit', '-qm', 'Add classifier and original study materials'], cwd=repo, check=True)
            exercise(first, args.cpu.absolute(), 'author', environment)
            for phase, code in [('cancel', working.replace('expected = (1 +', 'expected = (2 +')),
                                ('debug', working)]:
                exercise(first, args.cpu.absolute(), phase, environment)
                check.write_text(code)
                subprocess.run(['git', 'commit', '-qm', 'Revise focused check after ' + phase,
                                '--', 'check_model.py'], cwd=repo, check=True)
            for phase in ('branch', 'publish'):
                exercise(first, args.cpu.absolute(), phase, environment)
            revision, warnings = desktop_git.sharing_review(project)
            if warnings:
                raise AssertionError(warnings)
            if os.getenv('TULDOK_TEST_DESKTOP'):
                picker_action(environment, repo, 'export', bundle)
            else:
                desktop_git.bundle(project, bundle, reviewed_revision=revision)
        peer.mkdir()
        subprocess.run(['git', 'clone', '-q', bundle, peer / 'repository'], check=True)
        verify_transfer(peer / 'repository', args.cpu.absolute(), first)
        with installation(peer) as environment:
            exercise(peer, (args.peer_cpu or args.cpu).absolute(), 'peer', environment, args.peer_app.absolute())
        print(f'Clean independent reproduction from a {bundle.stat().st_size:,} byte Git bundle.')


if __name__ == '__main__':
    main()
