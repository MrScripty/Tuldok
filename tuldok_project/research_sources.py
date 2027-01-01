"""Researcher-declared derivations between saved evaluation runs, independent of execution inputs."""
from collections import defaultdict
from graphlib import CycleError, TopologicalSorter
import hashlib
from pathlib import Path, PurePosixPath
import re

from . import documents, folder, research_inputs, saved_cases, snapshot

LIMIT = 4096


def _hex(value, length):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{%d}' % length, value)


def _sources(run, sources):
    if (not _hex(run, 32) or not isinstance(sources, list) or not 1 <= len(sources) <= LIMIT
            or not all(_hex(s, 32) for s in sources) or len(set(sources)) != len(sources) or run in sources):
        raise ValueError('Supply distinct source evaluation IDs for each consuming run.')
    return sorted(sources)


def validate(studies):
    """Require a single mapped producing study for each end of every declared link."""
    if not any('sourceLinks' in study for study in studies):
        return
    owners = defaultdict(set)
    for study in studies:
        for inventory in study.get('runGraphs', {}).values():
            for item in inventory['products']:
                if (item['commit'] == study['revision'] and item['reference'].startswith('benchmarks/')
                        and item['subject']):
                    owners[study['project'], item['run_id']].add(study['id'])
    graph = TopologicalSorter()
    count = 0
    for study in studies:
        links = study.get('sourceLinks', [])
        if not isinstance(links, list):
            raise ValueError('Expected a list of declared source files.')
        seen = set()
        for row in links:
            if (not isinstance(row, dict) or row.keys() != {'run', 'sha256', 'sources'}
                    or not _hex(row['sha256'], 64)):
                raise ValueError('Invalid declared source file.')
            sources = _sources(row['run'], row['sources'])
            key = study.get('project'), row['run']
            pair = row['run'], row['sha256']
            if (pair in seen or owners[key] != {study['id']} or
                    any(len(owners[key[0], source]) != 1 for source in sources)):
                raise ValueError('Each source and consumer needs one mapped producing study and a unique declaration.')
            seen.add(pair)
            count += len(sources)
            if count > LIMIT:
                raise ValueError('Use at most 4096 declared source links per Map.')
            graph.add(key, *((key[0], s) for s in sources))
    try:
        graph.prepare()
    except CycleError as exc:
        raise ValueError('Declared source cycle in the Map.') from exc


def attach(selection, inventories, targets, changed):
    """Bind the authors' statement to verified runs and a declared file at their Git revision."""
    if not isinstance(selection, (list, tuple)) or len(selection) != 2:
        raise ValueError('Choose a project folder and a source links JSON file.')
    project, path = selection
    path = Path(path)
    doc = documents.decode(folder.read_relative(path.parent, path.name, 1 << 20))
    if (doc.keys() != {'format', 'project', 'file', 'sha256', 'runs'}
            or doc['format'] != 'tuldok_source_links_v1' or not _hex(doc['project'], 32)
            or not _hex(doc['sha256'], 64) or documents.relative_path_problem(doc['file'])
            or not isinstance(doc['runs'], dict) or not doc['runs']):
        raise ValueError('Supply a source links declaration with one file and its SHA-256.')
    project_id = doc['project']
    links = {run: _sources(run, sources) for run, sources in doc['runs'].items()}
    count = sum(map(len, links.values()))
    if count > LIMIT:
        raise ValueError('Use at most 4096 declared source links per Map.')
    needed = set(links).union(*links.values())
    groups = defaultdict(list)
    for inventory in inventories:
        if inventory['project_id'] != project_id:
            continue
        for row in inventory['products']:
            run = row['run_id']
            if run in needed:
                if not row['reference'].startswith('benchmarks/') or not row['subject']:
                    raise ValueError('Choose benchmark evaluations with named subjects.')
                groups[row['commit'], row['reference']].append(dict(row, inputs=inventory['inputs'][run]))
                needed.remove(run)
    if needed or len(groups) > 32:
        raise ValueError('Supply all linked evaluations in verified exports from at most 32 benchmark revisions.')
    consumer = None
    for (commit, reference), rows in groups.items():
        benchmark, _, _, projects = saved_cases.benchmark_definition(project, project_id, reference, rows)
        if not any(row['run_id'] in links for row in rows):
            continue
        studies = targets[project_id, commit]
        if consumer is not None or len(studies) != 1:
            raise ValueError('Choose consumers from one mapped benchmark at a single revision.')
        consumer, = studies
        tree, manifest = projects[commit]
        code = snapshot.committed_code_root(tree.prefix, manifest.get('code_root', '.'))
        file = PurePosixPath(doc['file'])
        sources = benchmark['run'].get('sources', [])
        if code is None or not any(file == PurePosixPath(s) or PurePosixPath(s) in file.parents for s in sources):
            raise ValueError('Choose a file under the consuming benchmark’s explicit code sources.')
        raw, = tree.required_regular([str(PurePosixPath(code)/file)], research_inputs.FILE_BYTES)
        if hashlib.sha256(raw).hexdigest() != doc['sha256']:
            raise ValueError('The source digest differs from the file at the evaluation commit.')
    records = consumer.setdefault('sourceLinks', [])
    existing = {(r['run'], r['sha256']): r['sources'] for r in records}
    for run, sources in sorted(links.items()):
        current = existing.get((run, doc['sha256']))
        if current is None:
            records.append(dict(run=run, sha256=doc['sha256'], sources=sources))
            changed.add(consumer['id'])
        elif sorted(current) != sources:
            raise ValueError('Source declarations conflict for this file and run.')
    return count
