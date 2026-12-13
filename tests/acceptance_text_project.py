"""Exercise GUI authoring and independent CPU reproduction in two temporary installations.

Run with the Tuldok interpreter and supply the path to a Python 3.12 interpreter
with numpy 2.3.5. Requires Git, Node with WebSocket, Chromium and PostgreSQL tools.
All edits, commits, local products, credentials and catalogs stay in temporary directories.
"""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tuldok_project import desktop, desktop_git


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


def exercise(here, cpu, phase, env):
    repo = here / 'repository'
    subprocess.run(['node', 'tests/acceptance_project_workspace.cjs', repo / 'project', cpu,
                    '--text-study', here / phase], cwd=ROOT, env=dict(env, TULDOK_TEST_PHASE=phase),
                   check=True, timeout=600)
    if phase in ('author', 'branch', 'publish'):
        project = repo / 'project'
        desktop.validate(project)
        desktop_git.commit_project(project, desktop_git.project_changes(project), phase)
    if subprocess.check_output(['git', '-C', repo, 'status', '--porcelain']):
        raise RuntimeError('The research workflow left unexpected files behind.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cpu', type=Path)
    args = parser.parse_args()
    for role in ('AUTHOR', 'COMMITTER'):
        os.environ['GIT_' + role + '_NAME'] = 'Study fixture'
        os.environ['GIT_' + role + '_EMAIL'] = 'test@example.invalid'
    with tempfile.TemporaryDirectory(prefix='routing-') as scratch:
        root = Path(scratch)
        first, peer = root / 'first', root / 'second'
        repo = first / 'repository'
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
        with installation(first) as environment:
            exercise(first, args.cpu.absolute(), 'author', environment)
            for phase, code in [('cancel', working.replace('expected = (1 +', 'expected = (2 +')),
                                ('debug', working)]:
                exercise(first, args.cpu.absolute(), phase, environment)
                check.write_text(code)
                subprocess.run(['git', 'commit', '-qm', 'Revise focused check after ' + phase,
                                '--', 'check_model.py'], cwd=repo, check=True)
            for phase in ('branch', 'publish'):
                exercise(first, args.cpu.absolute(), phase, environment)
        bundle = root / 'routing.bundle'
        desktop_git.bundle(project, bundle)
        peer.mkdir()
        subprocess.run(['git', 'clone', '-q', bundle, peer / 'repository'], check=True)
        with installation(peer) as environment:
            exercise(peer, args.cpu.absolute(), 'peer', environment)
        print(f'Clean independent reproduction from a {bundle.stat().st_size:,} byte Git bundle.')


if __name__ == '__main__':
    main()
