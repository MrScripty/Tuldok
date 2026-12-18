"""Follow recorded input IDs within a single project inspection. Never search by newest product."""
from graphlib import CycleError, TopologicalSorter

from . import builds, documents

MAX_RUNS = 64

_MESSAGES = {
    'shared': 'Shared input runs',
    'no-overlap': 'No recorded input runs in common. Data or code may still be shared.',
    'no-input-runs': 'Neither producer records input runs. Check external inputs separately.',
    'unavailable': 'Input history unavailable. Check that both producers and their committed input records exist here.',
    'truncated': f'Input history exceeds {MAX_RUNS} runs. Overlap is unknown.',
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
    """Only the displaced side may need additional records. Never read those products."""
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


class Lineage:
    def __init__(self, inspection):
        self.project = inspection.project
        self._descriptions = {}
        self.records = {}
        self.include(inspection)

    def include(self, inspection):
        self.records.update((p['run_id'], p) for p in inspection.products.values()
                            if p['state'] == 'succeeded' and p['commit'] and not p['scratch'])

    def _walk(self, chains, *, historical=False):
        active = chains
        while active:
            if historical:
                missing = {run for chain in active for run in chain.pending if run not in self.records}
                if missing:
                    self.records.update(dict.fromkeys(missing))
                    self.records.update(_read_missing(self.project, missing))
            for chain in active:
                chain.advance(self.records)
            active = [chain for chain in active if chain.pending and chain.state != 'unavailable']

    def describe(self, run, reference, subject):
        """Case inspection displays source settings only for the inspected products."""
        chain = _Chain(run, reference, subject)
        self._walk([chain])
        if chain.state == 'unavailable':
            return [], False
        rows = []
        for key in chain.depth:
            if key not in self._descriptions:
                row = self.records[key]
                block = documents.decode(row['definition'])['run']
                self._descriptions[key] = dict(
                    run=key, reference=row['reference'], commit=row['commit'], sources=block.get('sources', []),
                    settings=block.get('settings'), settings_file=block.get('settings_file'),
                    environment=block.get('environment'), inputs={k: v['run_id'] for k, v in row['inputs'].items()})
            rows.append(self._descriptions[key])
        return rows, chain.state == 'truncated'

    def compare(self, files):
        """One comparison per distinct run even if it emitted several checked files."""
        pairs = []
        for item in files:
            original = item['original']
            target = item['target'], item['subject']
            pairs.append((_Chain(item['run'], *target, item['commit']),
                          _Chain(original['run'], *target, original['commit'])))
        self._walk([selected for selected, _ in pairs])
        self._walk([cited for selected, cited in pairs if selected.state == 'complete'], historical=True)
        return [self._comparison(selected, cited, 'run', 'cited_run', 'selected_depth', 'cited_depth')
                for selected, cited in pairs]

    def between(self, first, second):
        """Compare two inspected runs directly, even if the receipt cites a third run."""
        chains = [_Chain(f['run'], f['target'], f['subject'], f['commit']) for f in (first, second)]
        self._walk(chains)
        return self._comparison(*chains, 'first_run', 'second_run', 'first_depth', 'second_depth')

    def _comparison(self, left, right, left_run, right_run, left_depth, right_depth):
        output = self.records[left.root]
        shared = []

        def result(state):
            return {'target': output['reference'], 'subject': output['subject'], left_run: left.root,
                    right_run: right.root, 'shared': shared, 'state': state, 'description': _MESSAGES[state]}

        for chain in (left, right):
            if chain.state != 'complete':
                return result(chain.state)
        for run, depth in left.depth.items():
            if depth and right.depth.get(run):
                shared.append({'run': run, 'reference': self.records[run]['reference'],
                               left_depth: depth, right_depth: right.depth[run]})
        if shared:
            return result('shared')
        if len(left.depth) == len(right.depth) == 1:
            return result('no-input-runs')
        return result('no-overlap')
