"""The definitions table as last read, so that a request decodes only the rows that changed.

Every read asks Postgres whether any row's version changed (its transaction and place,
which no other version of a row in that table ever had), and then for the rows whose
version is not the one held. Nothing here is trusted without that answer. The
documents are shared by later requests, so nobody may change one: copy it first.
"""
from dataclasses import dataclass
from functools import cached_property

from psycopg import sql

from . import dependencies, graph
from .kept import Kept

_kept = Kept(8)         # the Rows of a project
_answers = Kept(32)     # and other answers about one

# In the order of a plain scan of the table, which is the order these reads always had.
_READ = """SELECT d.directory || '/' || d.name, v.version, v.version IS NOT DISTINCT FROM known.version,
                  CASE WHEN v.version IS DISTINCT FROM known.version THEN d.text END,
                  CASE WHEN v.version IS DISTINCT FROM known.version THEN d.document END,
                  d.kind, d.title, d.unsaved, d.removed
           FROM {schema}.definitions d
           CROSS JOIN LATERAL (SELECT d.xmin::text || d.ctid::text AS version) v
           LEFT JOIN unnest(%s::text[], %s::text[]) AS known(reference, version)
                  ON known.reference = d.directory || '/' || d.name
           ORDER BY d.ctid"""


@dataclass(frozen=True)
class Row:
    version: str
    reference: str
    text: str
    document: dict
    kind: str
    title: str
    unsaved: bool
    removed: bool


class Rows:
    """Every row of one project at one moment."""

    def __init__(self, rows, table):
        self.rows = rows
        self.table = table      # what table_versions said just before

    @cached_property
    def encoded_texts(self):
        """dependencies.canonical({reference: text}) of the rows that are not removed."""
        return dependencies.canonical({row.reference: row.text for row in self.rows if not row.removed})

    @cached_property
    def _all(self):
        return graph.Definitions((row.reference, row.document) for row in self.rows)

    @cached_property
    def _present(self):
        if not any(row.removed for row in self.rows):
            return self._all
        return graph.Definitions((row.reference, row.document) for row in self.rows if not row.removed)

    def definitions(self, *, removed):
        """{reference: document}, the caller's own mapping of shared documents."""
        return (self._all if removed else self._present).copy()


def _place(connection, schema):
    """What tells this table from any other of the same name: its server, that server's start, and its own id."""
    info = connection.info
    started, table = connection.execute(
        'SELECT pg_postmaster_start_time()::text, %s::regclass::oid',
        (sql.Identifier(schema, 'definitions').as_string(connection),)).fetchone()
    return info.host, info.port, info.dbname, started, table


def table_versions(connection, schema, tables):
    """A value that changes when any row of these tables is added, changed or removed."""
    query = ' UNION ALL '.join(
        f"SELECT '{table}', tableoid::text, count(*), sum(hashtextextended(xmin::text || ctid::text, 0)) "
        f'FROM {{schema}}.{table} GROUP BY tableoid' for table in tables)
    found = connection.execute(sql.SQL(query).format(schema=sql.Identifier(schema))).fetchall()
    return _place(connection, schema), tuple(sorted(found))


def kept(connection, schema, tables, name, work):
    """work(), the answer called name, again only when a row of the tables it reads has changed.

    The answer is shared as the documents are: nobody may change it. The caller holds the project.
    """
    place, versions = table_versions(connection, schema, tables)
    found = _answers.get((place, name))
    if found is None or found[0] != versions:
        found = versions, work()
        _answers.put((place, name), found)
    return found[1]


def read(connection, schema):
    place, versions = table_versions(connection, schema, ('definitions',))
    kept = _kept.get(place)
    if kept is not None and kept.table == versions:
        return kept
    known = {row.reference: row for row in kept.rows} if kept else {}
    found = connection.execute(sql.SQL(_READ).format(schema=sql.Identifier(schema)),
                               (list(known), [row.version for row in known.values()])).fetchall()
    rows = tuple(known[reference] if same else Row(version, reference, text, document, *rest)
                 for reference, version, same, text, document, *rest in found)
    current = Rows(rows, versions)
    _kept.put(place, current)
    return current
