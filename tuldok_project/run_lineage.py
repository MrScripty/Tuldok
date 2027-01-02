"""Follow recorded input IDs within a single project inspection. Never search by newest product."""
from graphlib import CycleError, TopologicalSorter

from . import builds, continuation, documents

MAX_RUNS = 64

_MESSAGES = {
    'shared': 'Shared input runs',
    'no-overlap': 'No recorded input runs in common. Data or code may still be shared.',
    'no-input-runs': 'No producers record input runs. Check external inputs separately.',
    'unavailable': 'Input history unavailable. Check that the producers and their committed input records exist here.',
    'truncated': f'Input history exceeds {MAX_RUNS} runs. Overlap is unknown.',
}


_HISTORY_ISSUES = {
    'local-producer': 'Local run record missing or inconsistent. Check the selected run in this workspace.',
    'local-inputs': 'Local input records missing or inconsistent. Check the selected run’s upstream producers.',
    'cited-producer': 'Cited run unavailable in this workspace. Check its input history in the original workspace.',
    'cited-inputs': 'Cited input records missing or inconsistent. Check the cited run’s upstream producers.',
}


class _Chain:
    """Breadth first so a repeated input retains its shortest distance from the output."""

    def __init__(self, run, reference, subject, commit=None):
        self.root = run
        self.commit = commit
        self.expected = {run: (reference, subject)}
        self.pending = {run: 0}
        self.depth = {}
        self.state = 'complete'

    def advance(self, records):
        layer, self.pending = self.pending, {}
        for run, depth in layer.items():
            reference, subject = self.expected[run]
            record = records.get(run)
            if (not record or record['reference'] != reference or record['subject'] != subject
                    or (run == self.root and self.commit and record['commit'] != self.commit)):
                self.state = 'unavailable'
                return
            self.depth[run] = depth
            for edge in record['inputs'].values():
                source = edge['run_id']
                identity = edge['reference'], ''
                if source in self.expected:
                    if self.expected[source] != identity:
                        self.state = 'unavailable'
                        return
                    continue
                if len(self.expected) >= MAX_RUNS:
                    self.state = 'truncated'
                    continue
                self.expected[source] = identity
                self.pending[source] = depth + 1
        if not self.pending and self.state == 'complete':
            graph = {run: [item['run_id'] for item in records[run]['inputs'].values()] for run in self.depth}
            try:
                TopologicalSorter(graph).prepare()
            except CycleError:
                self.state = 'unavailable'


def _read_missing(project, ids):
    """Fetch recorded Git producers without reading their products."""
    rows = project._execute("""SELECT id, reference, subject, commit, definition, inputs FROM {schema}.runs
                               WHERE id = ANY(%s) AND state = 'succeeded' AND NOT scratch""", (sorted(ids),))
    for run, ref, subject, commit, raw, inputs in rows:
        try:
            document = documents.decode(raw)
        except (ValueError, RecursionError):
            continue
        parsed = documents.parse_reference(ref)
        if (commit and parsed and document.get('kind') == documents.KINDS[parsed[0]]
                and isinstance(document.get('run'), dict) and builds.recorded_inputs(document, subject, inputs)):
            yield run, dict(reference=ref, subject=subject, commit=commit, inputs=inputs)


def scored_fit(project, score):
    """Resolve only the historical subject recipe. A recorded input ID is never a prefix."""
    record = dict(_read_missing(project, [score['id']])).get(score['id'])
    if (not record or not record['subject'] or record['reference'] != score['reference']
            or record['commit'] != score['commit'] or not score['content_sha256']):
        raise ValueError('Choose a successful committed benchmark run with intact recorded subject inputs.')
    link = record['inputs'].get(documents.RECIPE_INPUT)
    if not link:
        raise ValueError('This benchmark subject has no recorded recipe. Choose a scored training run.')
    fit = builds.inspection_product(project, link['run_id'])
    if fit['id'] != link['run_id'] or fit['reference'] != link['reference']:
        raise ValueError('The recorded subject recipe does not match the training run.')
    return fit, dict(run=score['id'], reference=score['reference'], subject=record['subject'],
                     commit=score['commit'], fit=fit['id'])


def export_inputs(project, products):
    """Capture only the selected producers' direct edges while the project is open."""
    from .errors import ProjectError

    result = {row['run_id']: None for row in products}
    committed = {row['run_id']: row for row in products if not (row['scratch'] or row['adopted'])}
    records = dict(_read_missing(project, committed)) if committed else {}
    for run, row in committed.items():
        record = records.get(run)
        if not record or any(record[key] != row[key] for key in ('reference', 'subject', 'commit')):
            raise ProjectError(f'Cannot confirm the recorded inputs of {run}. Inspect the run with run --lineage '
                               'or omit --with-lineage to save outputs alone.', 'unavailable')
        result[run] = record['inputs']
    return result


def _walk(project, records, chains, *, historical=False):
    active = chains
    while active:
        if historical:
            missing = {run for chain in active for run in chain.pending if run not in records}
            if missing:
                records.update(dict.fromkeys(missing))
                records.update(_read_missing(project, missing))
        for chain in active:
            chain.advance(records)
        active = [chain for chain in active if chain.pending and chain.state != 'unavailable']


def failed_check(inspection, run, reference, subject):
    """Only attribute failures to exact current products on a complete recorded path."""
    if not run or not inspection.product_problems:
        return None
    records = {p['run_id']: p for p in inspection.products.values()}
    chain = _Chain(run, reference, subject)
    while chain.pending and chain.state == 'complete':
        for key in chain.pending:
            row = records.get(key)
            if (not row or not row['current'] or row['state'] != 'succeeded' or row['scratch']
                    or not row['commit'] or not builds.recorded_inputs(
                        documents.decode(row['definition']), row['subject'], row['inputs'])):
                return None
        chain.advance(records)
    if chain.state != 'complete':
        return None
    for key in chain.depth:
        identity = chain.expected[key]
        if problem := inspection.product_problems.get(identity):
            return identity[0], key, problem


def recorded_sources(project, products):
    """Resolve a union in breadth-first order with a separate history bound for each root."""
    from .errors import ProjectError

    chains = [_Chain(p['run_id'], p['reference'], p['subject'], p['commit']) for p in products]
    records = {}
    _walk(project, records, chains, historical=True)
    for chain in chains:
        if chain.state != 'complete':
            raise ProjectError(_MESSAGES[chain.state], 'unavailable')
    # Match the order of select-products --with-inputs even for shared parents.
    pending = [p['run_id'] for p in products]
    seen = set(pending)
    sources = {}
    while pending:
        level, pending = pending, []
        for key in level:
            for edge in records[key]['inputs'].values():
                source = edge['run_id']
                if source not in seen:
                    seen.add(source)
                    pending.append(source)
                    sources[source] = records[source]
    return sources


def recorded_lineage(project, row, *, checkpoints=False):
    """Follow exact run IDs even when a newer product now occupies a reference."""
    chain = _Chain(row['id'], row['reference'], row['subject'], row['commit'])
    records = {}
    _walk(project, records, [chain], historical=True)
    if chain.state != 'complete':
        return dict(state=chain.state, description=_MESSAGES[chain.state], runs=[])
    rows = [dict(run=key, depth=depth, **records[key]) for key, depth in chain.depth.items()]
    if checkpoints:
        continuation.describe_history(project, rows)
    return dict(state='complete', runs=rows)


class Lineage:
    def __init__(self, inspection):
        self.project = inspection.project
        self._descriptions = {}
        self.records = {}
        self.include(inspection)

    def include(self, inspection):
        self.records.update((p['run_id'], p) for p in inspection.products.values()
                            if p['state'] == 'succeeded' and p['commit'] and not p['scratch'])

    def describe(self, run, reference, subject):
        """Case inspection displays source settings only for the inspected products."""
        chain = _Chain(run, reference, subject)
        _walk(self.project, self.records, [chain])
        if chain.state == 'unavailable':
            return [], False
        rows = []
        fresh = []
        for key in chain.depth:
            if key not in self._descriptions:
                row = self.records[key]
                block = documents.decode(row['definition'])['run']
                self._descriptions[key] = dict(
                    run=key, reference=row['reference'], commit=row['commit'], sources=block.get('sources', []),
                    settings=block.get('settings'), settings_file=block.get('settings_file'),
                    environment=block.get('environment'), inputs={k: v['run_id'] for k, v in row['inputs'].items()})
                fresh.append(self._descriptions[key])
            rows.append(self._descriptions[key])
        continuation.describe_history(self.project, fresh)
        return rows, chain.state == 'truncated'

    def receipt(self, files):
        """Use the same selected chains for overlap and for any displaced citations."""
        selected = {f['run']: _Chain(f['run'], f['target'], f['subject'], f['commit']) for f in files}
        _walk(self.project, self.records, list(selected.values()))
        result = {}
        if len(selected) > 1:
            inputs = self._shared_inputs(selected.values(), selected=selected)
            inputs['shared'].sort(key=lambda row: min(use['depth'] for use in row['consumers']))
            result['shared_inputs'] = inputs
        pairs = []
        for item in files:
            if item['producer'] == 'different-run':
                original = item['original']
                cited = _Chain(original['run'], item['target'], item['subject'], original['commit'])
                pairs.append((selected[item['run']], cited))
        if pairs:
            _walk(self.project, self.records, [right for left, right in pairs if left.state == 'complete'], historical=True)
            result['input_history'] = [self._receipt_comparison(left, right) for left, right in pairs]
        return result

    def _receipt_comparison(self, local, cited):
        row = self._comparison(local, cited, 'run', 'cited_run', 'selected_depth', 'cited_depth')
        if row['state'] == 'unavailable':
            # Only look up cited history after the local chain succeeds. A missing record
            # and a record rejected by the integrity checks are both unusable here.
            side, chain = ('local', local) if local.state == 'unavailable' else ('cited', cited)
            issue = side + ('-inputs' if chain.root in chain.depth else '-producer')
            row.update(history_issue=issue, description=_HISTORY_ISSUES[issue] + ' Shared input runs are unknown.')
        return row

    def _shared_inputs(self, chains, *, selected=()):
        """Index by exact upstream ID, without comparing every pair of outputs."""
        consumers = {}
        empty = []
        for chain in chains:
            if chain.state != 'complete':
                return dict(state=chain.state, description=_MESSAGES[chain.state], shared=[], without_inputs=[])
            if len(chain.depth) == 1:
                empty.append(chain.root)
            for run, depth in chain.depth.items():
                if depth:
                    consumers.setdefault(run, []).append(dict(run=chain.root, depth=depth))
        shared = []
        for run, uses in consumers.items():
            # A selected result may itself feed another result. List only actual consumers.
            if len(uses) > 1 or run in selected:
                item = dict(run=run, reference=self.records[run]['reference'], consumers=uses)
                if run in selected:
                    item['selected'] = True
                shared.append(item)
        state = 'shared' if shared else 'no-overlap' if consumers else 'no-input-runs'
        return dict(state=state, description=_MESSAGES[state], shared=shared, without_inputs=empty)

    def between(self, first, second):
        """Compare two inspected runs directly, even if the receipt cites a third run."""
        chains = [_Chain(f['run'], f['target'], f['subject'], f['commit']) for f in (first, second)]
        _walk(self.project, self.records, chains)
        return self._comparison(*chains, 'first_run', 'second_run', 'first_depth', 'second_depth')

    def _comparison(self, left, right, left_run, right_run, left_depth, right_depth):
        target, subject = left.expected[left.root]
        overlap = self._shared_inputs((left, right))
        shared = []
        for item in overlap['shared']:
            first, second = item['consumers']
            shared.append({'run': item['run'], 'reference': item['reference'],
                           left_depth: first['depth'], right_depth: second['depth']})
        return {'target': target, 'subject': subject, left_run: left.root,
                right_run: right.root, 'shared': shared, 'state': overlap['state'],
                'description': overlap['description']}


def receipt_inputs(inspection, files):
    """One record per producer, even if a step emitted several checked files."""
    producers = {f['run']: f for f in files}
    if len(producers) < 2 and not any(f['producer'] == 'different-run' for f in producers.values()):
        return {}
    return Lineage(inspection).receipt(producers.values())
