"""B99. Run against disposable Git clones and a restored decoder child in private storage."""
import argparse
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
from statistics import median
import subprocess
import time

from tuldok_project import builds, documents, v1
from tuldok_project.errors import ProjectError


def git(root, *args):
    return subprocess.check_output(['git', '-C', root, *args])


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def launches(plan):
    pending = [step for step in plan['steps'] if step['action'] == 'build']
    return dict(fits=sum(step['kind'] == 'recipe' for step in pending),
                evaluations=sum(len(step['subjects']['run']) for step in pending if step['kind'] == 'benchmark'))


def measure(root, prior, label, key, bad=None):
    folder = root / 'project'
    raw = (root / 'design.json').read_bytes()
    design = documents.decode(raw, preserve_numbers=True)
    target = 'benchmarks/' + design['name'] + '-validation'
    with builds.opened(folder) as project:
        history = builds.runs(project)
        # Build the direct check's trusted reference once with the earlier reader.
        study = prior.matrix_design.expand(project, design, validation_report=True)
        # A modified legacy panel cannot tell us which recipe format was saved.
        panel = git(root, 'show', f'master:project/{target}.json').decode() if label != 'retained' else None
        expected = study.additions(saved_panel=panel)
    assert list(expected)[-1] == target and len(expected) == 5
    pins = {ref: digest(text.encode()) for ref, text in expected.items()}
    prior_commit = 'master' if label != 'retained' else 'study/decoder-byte-traces'
    for ref, pin in pins.items():
        original = git(root, 'show', f'{prior_commit}:project/{ref}.json')
        if label == 'retained' and key == 'mismatch' and ref == target:
            # The expected description binds the new templates while the installed one cites the old matrix.
            assert original != expected[ref].encode()
            installed = (folder / (ref + '.json')).read_bytes()
            previous = json.loads(original)['description']
            assert previous == json.loads(installed)['description']
            current = json.loads(expected[ref])['description']
            assert installed.replace(previous.encode(), current.encode()) == expected[ref].encode()
        else:
            assert digest(original) == pin
    with v1.Project(folder) as client:
        ordinary = client.plan(target)
    counts = launches(ordinary)
    before = git(root, 'rev-parse', 'HEAD').decode().strip()
    assert not git(root, 'status', '--porcelain')

    def encode(first):
        return json.dumps([target, first is None, first], separators=(',', ':'))

    def direct():
        for ref, pin in pins.items():
            if digest((folder / (ref + '.json')).read_bytes()) != pin:
                return encode(ref)
        return encode(None)

    def earlier():
        try:
            with builds.opened(folder) as project:
                prior.run(project, design, report=True)
        except ProjectError as exc:
            # Only on these fixtures, not-ready is the first missing build.
            if exc.code == 'conflict' and ' differs from the matrix.' in str(exc):
                return encode(str(exc).split(' ', 1)[0])
            if exc.code != 'not-ready' or not exc.references:
                raise
        return encode(None)

    def checked():
        try:
            made = v1.matrix(folder, design, plan=True)
        except ProjectError as exc:
            if exc.code != 'conflict' or not exc.references:
                raise
            return encode(exc.references[0])
        assert made['targets'] == [target] and made['review'] == ordinary['review']
        assert made['steps'] == ordinary['steps']
        return encode(None)

    routes = dict(pinned=direct, report=earlier, plan=checked)
    order = [tuple(routes), *itertools.permutations(routes)]
    durations = {name: [] for name in routes}
    for n, names in enumerate(order):
        for name in names:
            start = time.perf_counter_ns()
            answer = routes[name]()
            elapsed = time.perf_counter_ns() - start
            if name != 'report':
                assert answer == encode(bad), (label, key, name, answer, bad)
            print(json.dumps(dict(study=label, condition=key, order=n, route=name, ns=elapsed,
                                  correct=answer == encode(bad), decision=json.loads(answer)), separators=(',', ':')), flush=True)
            if n:
                durations[name].append(elapsed)
    with builds.opened(folder) as project:
        assert history == builds.runs(project)
    assert git(root, 'rev-parse', 'HEAD').decode().strip() == before and not git(root, 'status', '--porcelain')
    return dict(study=label, condition=key, commit=before, design=digest(raw), pins=pins, ordinary=counts,
                runs=len(history), median_ns={k: median(v) for k, v in durations.items()})


def cases(folder, prior):
    for label in ['byte-decoder', 'character-flow', 'plume-world']:
        root = folder / label
        assert not git(root, 'status', '--porcelain')
        assert git(root, 'rev-parse', 'HEAD') == git(root, 'rev-parse', 'master')
        clean = measure(root, prior, label, 'original')
        yield clean
        for group in ['recipes', 'benchmarks']:
            bad = next(ref for ref in clean['pins'] if ref.startswith(group + '/'))
            git(root, 'switch', '-q', '--detach', 'master')
            path = root / 'project' / (bad + '.json')
            doc = json.loads(path.read_bytes())
            doc['title'] = 'Edited in a disposable checkout'
            path.write_text(documents.render_copy(doc))
            git(root, 'add', '--', str(path))
            git(root, '-c', 'user.name=Local test', '-c', 'user.email=test@example.invalid',
                'commit', '-qm', 'Change one generated title')
            yield measure(root, prior, label, group, bad)
            git(root, 'switch', '-q', 'master')
    root = folder / 'study/workspace'
    assert not git(root, 'status', '--porcelain')
    for branch, key, bad in [('study/decoder-matrix-mismatch', 'mismatch', 'benchmarks/span-validation'),
                             ('study/decoder-byte-traces', 'accepted', None)]:
        git(root, 'switch', '-q', branch)
        yield measure(root, prior, 'retained', key, bad)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('previous', type=Path)
    parser.add_argument('summary', type=Path)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('tuldok_project.prior_matrix', args.previous)
    original = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    args.summary.write_text(json.dumps(list(cases(args.folder.resolve(), original)), indent=2) + '\n')
