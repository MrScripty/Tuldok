"""Compare committed analysis sources with complete verified output trees, without retaining paths."""
from collections import Counter, defaultdict
import hashlib
import os
from pathlib import Path, PurePosixPath
import re

from . import documents, snapshot

LIMIT = 4096
FILE_BYTES = 256 << 20


def _digests(tree, listing, sources, inventories):
    paths, found = [], set()
    for entry in listing.split(b'\0'):
        if not entry:
            continue
        mode, _, name = entry.partition(b'\t')
        path = PurePosixPath(os.fsdecode(name))
        parents = sources.intersection((path, *path.parents))
        if not parents:
            continue
        found.update(parents)
        if path in inventories:
            continue
        if not mode.startswith((b'100644 blob ', b'100755 blob ')) or documents.relative_path_problem(str(path)):
            raise ValueError('Expected only regular files under the declared analysis sources.')
        paths.append(str(path))
        if len(paths) > LIMIT:
            raise ValueError('Match at most 4096 committed analysis files.')
    if found != sources:
        raise ValueError('A declared analysis source is missing at this revision.')
    return Counter(hashlib.sha256(raw).hexdigest() for raw in tree.required_regular(paths, FILE_BYTES))


def prepare(selection, studies, expected):
    from . import research_collection as maps

    if not isinstance(selection, (tuple, list)) or len(selection) != 2:
        raise ValueError('Choose an analysis project and full Git revision.')
    directory, revision = selection
    tree = snapshot.ProjectDocuments(directory, commit=revision)
    snapshot.require_commit(tree.top, revision, exact=True)
    for root, listing, base, manifest, files, candidates, training in maps._definitions(Path(tree.top), revision):
        if base == PurePosixPath(tree.prefix) and not training:
            project = manifest['id']
            analysis, _, sources, inventories = maps._analysis(root, base, manifest, files.items(), candidates)
            break
    else:
        raise ValueError('Choose a committed analysis project with steps or benchmarks and no recipes.')
    entries = [s for s in studies if s.get('project') == project and s.get('revision') == revision
               and all(s.get(k) == v for k, v in analysis.items())]
    if len(entries) != 1:
        raise ValueError('Refresh the Map with this exact analysis revision and check for duplicate entries.')
    if {src['sha256'] for src in analysis['inventorySources']} != set(expected):
        raise ValueError('Supply exactly the saved inventories declared by the analysis.')
    return Matches(entries[0], _digests(tree, listing, sources, inventories))


class Matches:
    def __init__(self, entry, digests):
        self.entry = entry
        self.digests = digests
        self.runs = defaultdict(dict)
        self.count = 0

    def observe(self, project, item, name, leaf):
        if leaf is None or (digest := leaf.hex()) not in self.digests:
            return
        key = project, item['run_id']
        if key not in self.runs[digest]:
            if self.count >= LIMIT:
                raise ValueError('Match at most 4096 distinct file and run combinations.')
            self.count += 1
            self.runs[digest][key] = dict(project=project, run=item['run_id'], reference=item['reference'],
                                          subject=item['subject'], revision='' if item['scratch'] else item['commit'])

    def report(self):
        matches = [dict(sha256=h, copies=self.digests[h], runs=[runs[k] for k in sorted(runs)])
                   for h, runs in sorted(self.runs.items())]
        return dict(project=self.entry['project'], revision=self.entry['revision'],
                    analysisDigest=self.entry['analysisDigest'], files=sum(self.digests.values()),
                    matched=sum(m['copies'] for m in matches),
                    ambiguous=sum(m['copies'] for m in matches if len(m['runs']) > 1), matches=matches)


def _hex(value, length):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{%d}' % length, value)


def validate(study):
    if 'inputMatches' not in study:
        return
    data = study['inputMatches']
    keys = {'project', 'revision', 'analysisDigest', 'files', 'matched', 'ambiguous', 'matches'}
    if (not isinstance(data, dict) or data.keys() != keys
            or not _hex(data['project'], 32) or not _hex(data['analysisDigest'], 64)
            or not isinstance(data['revision'], str) or not snapshot._COMMIT.fullmatch(data['revision'])
            or any(data[k] != study.get(k) for k in ('project', 'revision', 'analysisDigest'))
            or any(type(data[k]) is not int or not 0 <= data[k] <= LIMIT for k in ('files', 'matched', 'ambiguous'))
            or not isinstance(data['matches'], list) or not isinstance(study.get('inventorySources'), list)
            or not study['inventorySources']):
        raise ValueError('Invalid committed file match summary.')
    sources = {}
    for s in study['inventorySources']:
        if (not isinstance(s, dict) or not _hex(s.get('project'), 32) or not _hex(s.get('sha256'), 64)
                or not isinstance(s.get('revisions'), list)
                or not all(isinstance(r, str) and snapshot._COMMIT.fullmatch(r) for r in s['revisions'])):
            raise ValueError('Invalid inventory for committed file matches.')
        sources.setdefault(s['project'], set()).update(s['revisions'])
    seen = set()
    matched = ambiguous = count = 0
    for item in data['matches']:
        if (not isinstance(item, dict) or item.keys() != {'sha256', 'copies', 'runs'}
                or not _hex(item['sha256'], 64) or item['sha256'] in seen
                or type(item['copies']) is not int or item['copies'] <= 0
                or not isinstance(item['runs'], list) or not item['runs']):
            raise ValueError('Invalid matched analysis file.')
        seen.add(item['sha256'])
        matched += item['copies']
        if len(item['runs']) > 1:
            ambiguous += item['copies']
        runs = set()
        for row in item['runs']:
            if (not isinstance(row, dict) or row.keys() != {'project', 'run', 'revision', 'reference', 'subject'}
                    or not _hex(row['project'], 32) or row['project'] not in sources or not _hex(row['run'], 32)
                    or not isinstance(row['revision'], str) or row['revision'] and row['revision'] not in sources[row['project']]
                    or not documents.parse_reference(row['reference'])
                    or not (row['subject'] == '' or documents.is_name(row['subject']))
                    or (row['project'], row['run']) in runs):
                raise ValueError('Invalid run for a matched analysis file.')
            runs.add((row['project'], row['run']))
            count += 1
    if count > LIMIT or matched > data['files'] or (matched, ambiguous) != (data['matched'], data['ambiguous']):
        raise ValueError('Inconsistent committed file match counts.')
