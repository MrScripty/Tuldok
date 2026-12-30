"""Audit trusted local study collections against a saved research map. No Tuldok installation required."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
from tempfile import TemporaryDirectory


def recipe(name, raw):
    spec = json.loads(raw)
    links = []
    if parent := spec.get('derived_from'):
        links.append((parent, 'Design'))
    for slot, value in spec.get('run', {}).get('inputs', {}).items():
        ref = value if isinstance(value, str) else value['from']
        if ref.startswith('recipes/'):
            links.append((ref, 'Input · ' + slot))
    return 'recipes/' + name, hashlib.sha256(raw).hexdigest(), tuple(sorted(links))


def saved(page):
    data = page.read_text(encoding='utf-8').split('<script id="data" type="application/json">', 1)[1]
    for study in json.loads(data.split('</script>', 1)[0]):
        rows = []
        for item in study['models']:
            if item['id'].startswith('recipes/'):
                edges = [(ref, role) for ref, roles in item['links'].items() for role in roles]
                rows.append((item['id'], item['sha256'], tuple(sorted(edges))))
        if rows:
            yield tuple(sorted(rows)), study['id']


def git(*args):
    return subprocess.check_output(['git', *args])


def bundled(path, revision, reference=None):
    with TemporaryDirectory() as scratch:
        options = ['--reference', reference] if reference else []
        git('clone', '--quiet', '--bare', *options, path, scratch)
        files = git('-C', scratch, 'ls-tree', '-rz', '--name-only', revision)
        names = [PurePosixPath(s.decode()) for s in files.split(b'\0') if s]
        projects = {p.parent for p in names if p.name == 'tuldok.json'}
        rows = defaultdict(list)
        for p in names:
            project = p.parent.parent
            if project in projects and p.parent.name == 'recipes' and p.suffix == '.json':
                raw = git('-C', scratch, 'show', f'{revision}:{p}')
                rows[project].append(recipe(p.stem, raw))
        for project, group in rows.items():
            yield tuple(sorted(group)), f'{path} at {revision} / {project}'


def inventory(roots, *, reference=None):
    sources = {}
    heads = {}
    for root in roots:
        for p in root.resolve().rglob('*'):
            if 'Map sources' in p.parts or '.git' in p.parts or not p.is_file():
                continue
            if p.name == 'tuldok.json':
                group = [recipe(f.stem, f.read_bytes()) for f in (p.parent / 'recipes').glob('*.json')]
                if group:
                    sources.setdefault(tuple(sorted(group)), str(p.parent))
            elif p.suffix == '.bundle':
                refs = git('bundle', 'list-heads', p).decode().splitlines()
                tips = {ref: sha for sha, ref in (line.split() for line in refs)}
                if not tips:
                    raise ValueError(f'No revisions found in {p}')
                # HEAD can be detached or one of several independent experiments.
                for ref, head in tips.items():
                    if 'HEAD' not in tips or ref == 'HEAD' or ref.startswith('refs/heads/'):
                        heads.setdefault(head, p)
    for head, path in heads.items():
        for key, label in bundled(path, head, reference):
            sources.setdefault(key, label)
    return sources


def check(sources, page, exclude):
    indexed = dict(saved(page))
    if not indexed or not sources:
        raise ValueError('Need a populated research map and study collection.')
    missing = ignored = 0
    for key, label in sources.items():
        if key in indexed:
            continue
        digest = hashlib.sha256(json.dumps(key).encode()).hexdigest()
        if digest in exclude:
            ignored += 1
            continue
        print('Missing or different', digest, label)
        missing += 1
    print(page.name, 'indexed', len(indexed), 'observed', len(sources), 'excluded', ignored, 'missing', missing)
    return missing


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('map', type=Path)
    parser.add_argument('roots', nargs='+', type=Path)
    parser.add_argument('--exclude', action='append', default=[], help='exact recipe set digest to omit')
    parser.add_argument('--reference', type=Path, help='trusted local Git repository supplying incremental bundle history')
    args = parser.parse_args()
    raise SystemExit(int(bool(check(inventory(args.roots, reference=args.reference), args.map, args.exclude))))
