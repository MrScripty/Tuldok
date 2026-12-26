"""Compose display data under one project lock. Never retain a check across reads.

Only the ordinary project-wide build state belongs here. An observation may
need stricter, committed evidence. A display cannot authorize an action.
"""
from functools import cached_property
import hashlib

from . import builds, dependencies, generations, graph


class _View:
    """Share facts for this read only. Projections ask for the fields they need."""

    def __init__(self, project):
        self.inspection = builds.Inspection(project)
        self.status = builds.status(project, inspection=self.inspection)
        self.local = project._local_states(checked=self.status)

    @cached_property
    def rows(self):
        return self.inspection.project._definition_index()

    @cached_property
    def active(self):
        return graph.states(self.inspection.definitions, self.local)

    @cached_property
    def all_states(self):
        # A removed definition can still be listed and influence other
        # labels in the inclusive graph. Only then does the graph differ.
        if any(removed for _, _, _, _, removed in self.rows):
            return graph.states(self.inspection.project._documents(), self.local)
        return self.active

    @cached_property
    def generations(self):
        return generations.labelled(self.inspection.definitions)

    def key(self, summary, facts):
        """dependencies.fingerprint of the list of these, with the texts as encoded for the rows they came from."""
        parts = [dependencies.canonical(value) for value in (summary, self.inspection.state['project'])]
        parts.append(self.inspection.rows.encoded_texts)
        parts += [dependencies.canonical(value) for value in (self.rows, self.local, self.status, facts)]
        return hashlib.sha256(f'[{",".join(parts)}]'.encode('ascii')).hexdigest()


def read(project, *, summary=False, definitions=False, kind=None, prepare_map=None, known_view=None):
    """Materialize the requested projections. Only display values escape this call."""
    if not (summary or definitions or prepare_map):
        return {}
    view = _View(project)
    answer = project._summary(view.active, view.inspection.state) if summary else {}
    facts, render_map = prepare_map(view) if prepare_map else (None, None)
    if known_view is not None:
        # Verify local products and saved evidence before omitting projections.
        answer['view_key'] = view.key(answer, facts)
        if known_view == answer['view_key']:
            return answer
    if definitions:
        answer['definitions'] = project._definitions(kind, view)
    if render_map:
        answer['map'] = render_map()
    return answer
