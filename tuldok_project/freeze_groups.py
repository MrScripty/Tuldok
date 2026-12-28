"""Source fields, constraints and audit records for a grouped project freeze."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
import os
import re
import unicodedata

from source_groups import SplitError, allocate, connected_components
from . import temporal

POLICY = 'connected-sources-v1'
DEFAULT_POLICY = 'whole-content-v3'
IMAGE_LINKS_POLICY = 'image-links-v1'
FIELDS_HELP = ('Use group_by with 1 to 16 distinct fields such as origin.path or meta.speaker. '
               'Each field must name a single key under origin or meta.')
_FIELD = re.compile(r'(?:origin|meta)\.[a-zA-Z0-9_][a-zA-Z0-9_-]{0,127}')


def valid_fields(fields):
    return (isinstance(fields, list) and 1 <= len(fields) <= 16
            and all(isinstance(field, str) and _FIELD.fullmatch(field) for field in fields)
            and len(set(fields)) == len(fields))


def image_links(settings):
    """Canonical, undirected pairs of reviewed file digests."""
    if 'image_links' not in settings:
        return []
    pairs = settings['image_links']
    if not isinstance(pairs, list) or not 1 <= len(pairs) <= 3000:
        raise SplitError('Use 1 to 3,000 pairs of image SHA-256 digests for image_links.')
    seen = set()
    for pair in pairs:
        if (not isinstance(pair, list) or len(pair) != 2 or pair[0] == pair[1]
                or not all(isinstance(d, str) and re.fullmatch('[a-f0-9]{64}', d) for d in pair)):
            raise SplitError('Each image_links pair needs two different lowercase SHA-256 digests.')
        key = tuple(sorted(pair))
        if key in seen:
            raise SplitError('Remove the duplicate pair in image_links.')
        seen.add(key)
    return [list(pair) for pair in sorted(seen)]


def _reviewed_edges(universe, pairs):
    """One edge per pair suffices since byte-identical records are already connected."""
    edges = defaultdict(list)
    if pairs:
        owners = {record['hash']: key for key, record in universe.items() if record['kind'] == 'image'}
        for a, b in pairs:
            for digest in (a, b):
                if digest not in owners:
                    raise SplitError(f'image_links names an absent image ({digest}). '
                                     'Review the current input images before rebuilding.')
            edges[owners[a]].append(('content', b))
    return edges


def split_shares(settings):
    """Return active destinations. Chronological windows have fixed assignments."""
    if 'temporal' in settings:
        spec = settings['temporal']
        temporal.validate(spec, 'shares' in settings)
        if not valid_fields([spec[key] for key in ('start', 'end', 'source') if key in spec]):
            raise SplitError('Use distinct temporal fields under origin or meta, such as meta.first and meta.stop.')
        if 'test_from' in spec:
            return dict(train=1, validation=1, test=1) if 'validation_from' in spec else dict(train=1, test=1)
    return settings['shares']


def policy(settings):
    if 'temporal' in settings:
        return temporal.WINDOW_POLICY if 'source' in settings['temporal'] else temporal.TIME_POLICY
    return POLICY if 'group_by' in settings else DEFAULT_POLICY


def _fixed_split(record, shares):
    split = record.get('split')
    if split == 'unassigned' and split not in shares:
        return None
    return split


def needs_assignment(universe, shares, *, force_images=False):
    """The simple seeded cut only sees one hash per selected record and no fixed splits."""
    active = [name for name, weight in shares.items() if weight > 0]
    sole = active[0] if len(active) == 1 else None
    for record in universe.values():
        split = _fixed_split(record, shares)
        if split is not None and split != sole:
            return True
        if record.get('kind') == 'image' and (sole is None or force_images):
            return True
        if sole is None and record.get('path') and record.get('text'):
            return True
    return False


def record_links(record, fields, windows=None, *, pixels=None):
    """Exact payloads and declared relationships shared by freezes and cross-run checks."""
    # Tuple namespaces prevent a speaker called "clip7" from matching a video called "clip7".
    yield 'content', record['hash']
    if pixels is not None:
        yield 'image_pixels', pixels
    if windows and windows.links:
        yield 'window', windows.links[record['id']]
    if record.get('path') and record.get('text'):
        yield 'content', hashlib.sha256(record['text'].encode('utf-8')).hexdigest()
    for field in fields:
        section, key = field.split('.')
        data = record.get(section)
        value = data.get(key) if isinstance(data, dict) else None
        labels = value if isinstance(value, list) else [value]
        if not labels or any(not isinstance(label, str) or not label or label.strip() != label
                             or not label.isprintable() for label in labels):
            raise SplitError(f'Record {record["id"]!r} needs {field} as a nonempty string or list of strings '
                             'without surrounding whitespace. Check every input, including unselected records.')
        for label in labels:
            yield field, unicodedata.normalize('NFC', label)


def _digest(value):
    return hashlib.sha256(json.dumps(value, separators=(',', ':')).encode('ascii')).hexdigest()


@dataclass
class Assignment:
    splits: dict
    groups: dict
    report: dict
    excluded: dict

    def write(self, output, emitted):
        """Name the IDs actually written, including any normalization by the freeze writer."""
        with open(os.path.join(output, 'split-groups.jsonl'), 'x', encoding='utf-8') as handle:
            for source, identifier in emitted:
                member = dict(id=identifier, group=self.groups[source], split=self.splits[source])
                print(json.dumps(member, separators=(',', ':')), file=handle)
        with open(os.path.join(output, 'split-report.json'), 'x', encoding='utf-8') as handle:
            print(json.dumps(self.report, sort_keys=True, indent=2), file=handle)
        if self.report['policy'] == temporal.TIME_POLICY:
            with open(os.path.join(output, 'split-exclusions.jsonl'), 'x', encoding='utf-8') as handle:
                for key in sorted(self.excluded):
                    print(json.dumps(self.excluded[key], separators=(',', ':')), file=handle)


def assign(universe, selected, settings, *, images=None):
    """All records connect families. Only selected examples count towards target sizes."""
    fields = settings.get('group_by', [])
    seed = settings['seed']
    requested = split_shares(settings)
    windows = None
    if 'temporal' in settings:
        windows = temporal.prepare(universe, {row['id'] for row in selected}, settings['temporal'])
        if 'test_from' in settings['temporal']:
            empty = sorted(requested.keys() - set(windows.destinations.values()))
            if empty:
                raise SplitError(f"No eligible windows for {', '.join(empty)} after temporal exclusions. "
                                 'Review the cutoffs, gap and selected records.')
    # Keep catalog priority for conventional names, then custom names in sorted order.
    conventional = ('train', 'validation', 'test')
    order = (*conventional, *sorted(requested.keys() - set(conventional)))
    shares = {key: requested[key] for key in order if key in requested}
    eligible = {row['id'] for row in selected}
    if windows:
        eligible.difference_update(windows.excluded)

    pairs = image_links(settings)
    reviewed = _reviewed_edges(universe, pairs)

    def links(key, record):
        pixels = images.observe(record, key in eligible) if images is not None else None
        yield from record_links(record, fields, windows, pixels=pixels)
        yield from reviewed.get(key, ())

    def edges():
        for key, record in universe.items():
            yield key, links(key, record)

    roots = connected_components(edges())
    components = defaultdict(list)
    for record in selected:
        key = record['id']
        if windows and key in windows.excluded:
            continue
        components[roots[key]].append(key)

    members = defaultdict(list)
    constraints = {}
    for key, root in roots.items():
        if root not in components:
            continue
        members[root].append(key)
        split = _fixed_split(universe[key], shares)
        if split is None:
            continue
        if not isinstance(split, str) or split not in shares:
            raise SplitError(f'Record {key!r} belongs to an unavailable split {split!r}. '
                             'Include that split in shares or exclude its entire group.')
        constraints[key] = split

    # Preserve the catalog's seeded tie order for the usual simple IDs.
    def tie_break(ids):
        ordered = sorted(ids)
        return hashlib.sha256(f'{seed}:{",".join(ordered)}'.encode()).digest(), ordered

    fixed_groups = len({roots[key] for key in constraints})
    if windows and windows.destinations:
        constraints.update(windows.destinations)
        bound = {}
        for key in sorted(constraints):
            other = bound.setdefault(roots[key], key)
            if constraints[key] != constraints[other]:
                raise SplitError(f'Connected records {other!r} and {key!r} cross temporal splits. '
                                 'Review shared content, source groups and cutoffs.')
    splits, counts = allocate(components, ((roots[key], name, True) for key, name in constraints.items()), shares, tie_break)
    identities = {root: _digest(sorted(ids)) for root, ids in members.items()}
    groups = {key: identities[roots[key]] for key in splits}
    per_split = Counter(splits[ids[0]] for ids in components.values())
    report = dict(policy=policy(settings), group_by=fields, seed=seed, shares=shares if 'shares' in settings else None,
                  input_records=len(universe), selected_records=len(splits), selected_groups=len(components),
                  linked_unselected_records=sum(map(len, members.values())) - len(splits),
                  fixed_groups=fixed_groups,
                  records_by_split={name: counts.get(name, 0) for name in shares},
                  groups_by_split={name: per_split[name] for name in shares})
    if windows:
        report.update(windows.report(splits))
        report['eligible_before_exclusions'] = len(selected)
    if images is not None and images.images:
        report['image_pixels'] = images.report()
    if pairs:
        report['image_links'] = pairs
    return Assignment(splits, groups, report, windows.excluded if windows else {})
