"""Attach counts of verified outputs to exact producing revisions in a private Map."""
from collections import Counter, defaultdict
import hashlib
from pathlib import Path
import re

from . import documents, folder, research_inputs, research_sources, saved_products, snapshot


def validate(study):
    research_inputs.validate(study)
    records = study.get('savedResults', [])
    if not isinstance(records, list):
        raise ValueError('Expected a list of saved result inventories.')
    seen = set()
    for row in records:
        if (not isinstance(row, dict) or row.keys() != {'project', 'revision', 'sha256', 'recipes', 'benchmarks', 'other'}
                or not all(isinstance(row[k], str) for k in ('project', 'revision', 'sha256'))
                or not re.fullmatch('[a-f0-9]{32}', row['project']) or not snapshot._COMMIT.fullmatch(row['revision'])
                or (row['project'], row['revision']) != (study.get('project'), study.get('revision'))
                or not re.fullmatch('[a-f0-9]{64}', row['sha256']) or row['sha256'] in seen
                or not all(type(row[k]) is int and 0 <= row[k] <= saved_products.LIMIT for k in ('recipes', 'benchmarks', 'other'))
                or not (row['recipes'] or row['benchmarks'] or row['other'])):
            raise ValueError('Invalid saved result counts for the recorded project and revision.')
        seen.add(row['sha256'])


def _complete(inventory):
    if not isinstance(inventory, dict) or inventory.get('format') != saved_products.WITH_INPUTS:
        raise ValueError('Use a complete --with-lineage export to include run inputs.')
    saved_products._check(inventory)
    saved_products._input_chain(inventory, list(inventory['inputs']))


def check_graphs(studies):
    """Bind each saved graph to its revision counts and keep run identities consistent across copies."""
    identities, copies = {}, {}
    for study in studies:
        graphs = study.get('runGraphs', {})
        if not isinstance(graphs, dict):
            raise ValueError('Expected run graphs keyed by inventory digest.')
        counts = {r['sha256']: r for r in study.get('savedResults', [])}
        for digest, inventory in graphs.items():
            _complete(inventory)
            if digest not in counts or inventory['project_id'] != study['project']:
                raise ValueError('Match the run graph to a saved inventory for this project.')
            if copies.setdefault(digest, inventory) != inventory:
                raise ValueError('Conflicting copies of a saved run graph.')
            local = Counter()
            for item in inventory['products']:
                key = inventory['project_id'], item['run_id']
                record = item, inventory['inputs'][item['run_id']]
                if identities.setdefault(key, record) != record:
                    raise ValueError('Conflicting output or inputs for the same saved run.')
                if item['commit'] == study['revision']:
                    local[_category(item)] += 1
            if any(counts[digest][k] != local[k] for k in ('recipes', 'benchmarks', 'other')):
                raise ValueError('Run graph counts disagree with the saved revision.')

    research_sources.validate(studies)


def _category(item):
    kind = item['reference'].split('/')[0]
    return kind if kind in ('recipes', 'benchmarks') else 'other'


def _read(number, root, expected, matching):
    if not isinstance(expected, str) or not re.fullmatch('[a-f0-9]{64}', expected):
        raise ValueError(f'Supply the separately recorded SHA-256 of products.json for directory {number}.')
    try:
        raw = folder.read_relative(root, saved_products.MANIFEST, saved_products.LIMIT)
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('Inventory digest mismatch.')
        inventory = saved_products.verify(root, on_entry=matching.observe) if matching else saved_products.verify(root)
        if inventory != documents.decode(raw) or folder.read_relative(root, saved_products.MANIFEST, saved_products.LIMIT) != raw:
            raise ValueError('Inventory changed.')
        return inventory
    except (OSError, ValueError, RecursionError, folder.Unsafe) as exc:
        raise ValueError(f'Cannot verify products in directory {number}. Check the original products.json '
                         'digest and run verify-products on that directory.') from exc


def record(destination, products, *, check=False, match_inputs=None, include_runs=False, source_links=None):
    """Verify all supplied copies before publishing a single update. Never save local paths."""
    from . import research_collection as maps

    path = Path(destination)
    if path.suffix != '.json' or not products:
        raise ValueError('Choose an existing .json library and at least one saved product directory.')
    before = folder.read_relative(path.parent, path.name, maps.MAP_LIMIT)
    data = maps._load(before)
    matching = None
    if match_inputs is not None:
        matching = research_inputs.prepare(match_inputs, data['studies'], [digest for _, digest in products])
    targets = defaultdict(list)
    for s in data['studies']:
        if isinstance(s.get('revision'), str):
            targets[s.get('project'), s['revision']].append(s)
    if source_links is not None and not include_runs:
        raise ValueError('Include runs to add source links.')
    supplied = []
    changed, inventories = set(), set()
    runs = {}
    matched = unmapped = unpinned = 0
    for number, (directory, expected) in enumerate(products, 1):
        root = Path(directory)
        if path.resolve().is_relative_to(root.resolve()):
            raise ValueError('Keep the research Map outside saved products.')
        inventory = _read(number, root, expected, matching)
        if expected in inventories:
            continue
        if include_runs:
            _complete(inventory)
            if source_links is not None:
                supplied.append(inventory)
        inventories.add(expected)
        project = inventory['project_id']
        counts = defaultdict(Counter)
        for item in inventory['products']:
            key = project, item['run_id']
            if runs.setdefault(key, item) != item:
                raise ValueError('Conflicting saved results for the same project and run ID.')
            if item['scratch'] or item['adopted']:
                unpinned += 1
                continue
            revision = item['commit']
            if (project, revision) not in targets:
                unmapped += 1
                continue
            matched += 1
            counts[revision][_category(item)] += 1
        for revision, c in counts.items():
            row = dict(project=project, revision=revision, sha256=expected,
                       recipes=c['recipes'], benchmarks=c['benchmarks'], other=c['other'])
            for s in targets[project, revision]:
                records = s.setdefault('savedResults', [])
                if row not in records:
                    records.append(row)
                    changed.add(s['id'])
                if include_runs:
                    graphs = s.setdefault('runGraphs', {})
                    if expected not in graphs:
                        graphs[expected] = inventory
                        changed.add(s['id'])
                    elif graphs[expected] != inventory:
                        raise ValueError('Conflicting saved run graph for this digest.')
    details = {}
    if supplied:
        details['source_links'] = research_sources.attach(source_links, supplied, targets, changed)
    if include_runs:
        check_graphs(data['studies'])
    if matching:
        report = matching.report()
        details['input_matches'] = report
        if matching.entry.get('inputMatches') != report:
            matching.entry['inputMatches'] = report
            changed.add(matching.entry['id'])
    updated = []
    for s in data['studies']:
        if s['id'] in changed:
            validate(s)
            s.get('savedResults', []).sort(key=lambda r: r['sha256'])
            updated.append(s['id'])
    with maps._locked(path.parent) as fd:
        if maps._read(fd, path.name) != before:
            raise ValueError('The research Map changed during verification. Check it and retry.')
        if updated:
            maps._save(path, fd, before, data, check)
    return dict(inventories=len(inventories), matched=matched, unmapped=unmapped, unpinned=unpinned,
                updated=updated, check=check, **details)
