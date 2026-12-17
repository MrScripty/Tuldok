"""Audit the three registered Digits copies with real local history and snapshot bundles."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from tuldok_project import v1


def git(repo, *args):
    return subprocess.check_output(['git', '-C', repo, *args], text=True).strip()


def audit(root, out, desktop):
    out.mkdir(exist_ok=False)
    for number, tip in enumerate(('7db4057', '26f85a2', 'ecb33b2'), 1):
        repo = (root / str(number)).resolve()
        project = repo / 'project'
        revision = git(repo, 'rev-parse', 'HEAD')
        assert revision.startswith(tip) and not git(repo, 'status', '--porcelain')
        for mode in ('export', 'snapshot'):
            snapshot = mode == 'snapshot'
            review = v1.preview(project, current_only=snapshot)
            assert revision == review['revision'] and not review['incomplete']
            args = ['tu', 'preview-export', project] + (['--snapshot'] if snapshot else [])
            assert json.loads(subprocess.check_output([*args, '--json'])) == review
            assert subprocess.check_output(args, text=True).strip() == review['inventory']
            assert len(review['comparisons']) == int(number != 1)
            dest = out / (str(number) + '-' + mode)
            if number == 2 and desktop:
                bundle = desktop / (mode + '.bundle')
                assert (desktop / (mode + '.txt')).read_text().strip() == review['inventory']
            else:
                bundle = dest.with_suffix('.bundle')
                v1.export(project, bundle, reviewed=review)
            git(repo, 'bundle', 'verify', str(bundle.resolve()))
            git(repo, 'clone', '-q', str(bundle.resolve()), str(dest.resolve()))
            assert git(dest, 'rev-parse', 'HEAD^{tree}') == git(repo, 'rev-parse', 'HEAD^{tree}')
            history = git(dest, 'rev-list', 'HEAD').splitlines()
            assert (revision in history) == (not snapshot)
            if snapshot:
                assert len(history) == 1
            if number == 1:
                assert not (dest / 'study.json').exists() and 'No replay receipt found' in review['inventory']
            else:
                row, = review['comparisons']
                assert row['path'] == 'study.json'
                raw = (dest / row['path']).read_bytes()
                assert hashlib.sha256(raw).hexdigest() == row['sha256']
                receipt = json.loads(raw)
                assert row['validation'] == receipt['validation'] and row['final'] == ['steps/final']
                assert len(row['runs']) == len(receipt['runs']) == 3
                for target, run in row['runs'].items():
                    source = receipt['runs'][target]
                    assert (run['run'], run['commit']) == (source['run'], source['commit'])
                    assert (run['commit'] in history) == (not snapshot)
                    assert run['source'] == ('omitted' if snapshot else 'included')
            print(tip, mode, len(history), 'commits', bundle.stat().st_size, 'bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='directory containing the clean copies 1, 2 and 3')
    parser.add_argument('out', type=Path, help='new local directory outside those repositories')
    parser.add_argument('--desktop', type=Path, help='research_workspace_gui export output for copy 2')
    args = parser.parse_args()
    audit(args.root, args.out, args.desktop)
