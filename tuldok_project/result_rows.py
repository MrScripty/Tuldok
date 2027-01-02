"""Benchmark results in the database: per-case values files, summary rows and their tables.

Owns sections 1 to 4 of docs/plans/definition-first-projects/spec-m3.md: the
check of a tuldok_results_v1 values file against its benchmark, the three
results tables of a project schema, and the SQL that fills and reads them.
Summaries are computed in Python with results.summarise, never in SQL, so the
numbers are exactly the ones the lab's build script writes; floats travel as
Python floats into double precision columns and back. A subject's summaries
come from its values when the database holds values for it (origin 'values'),
otherwise from results/<benchmark>.csv (origin 'file'). store.py calls these
functions inside its own transactions; nothing here reads a file.
"""
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property
import hashlib
import math

# The offline readers share the values checker without a database driver.
from . import documents, results
from .documents import Problem
from .measurements_v1 import FORMAT, VALUES_LIMIT

ORIGINS = ('file', 'values')

TABLES = (
    '''CREATE TABLE IF NOT EXISTS {schema}.results_files (
           benchmark text PRIMARY KEY,
           file_sha256 text NOT NULL)''',
    'ALTER TABLE {schema}.results_files ADD COLUMN IF NOT EXISTS producers jsonb',
    '''CREATE TABLE IF NOT EXISTS {schema}.result_summaries (
           benchmark text NOT NULL, subject text NOT NULL, metric text NOT NULL, grp text NOT NULL,
           count integer NOT NULL, unavailable integer NOT NULL,
           mean double precision, median double precision, p10 double precision,
           p90 double precision, min double precision, max double precision,
           commit text NOT NULL, produced text NOT NULL,
           origin text NOT NULL CHECK (origin IN ('file', 'values')),
           PRIMARY KEY (benchmark, subject, metric, grp))''',
    # Imports and pre-assessment summaries have no managed run provenance.
    'ALTER TABLE {schema}.result_summaries ADD COLUMN IF NOT EXISTS run_id text',
    'ALTER TABLE {schema}.result_summaries ADD COLUMN IF NOT EXISTS imported_producer text',
    '''CREATE TABLE IF NOT EXISTS {schema}.result_values (
           benchmark text NOT NULL, subject text NOT NULL, case_id text NOT NULL,
           metric text NOT NULL, grp text NOT NULL,
           value double precision, reason text,
           PRIMARY KEY (benchmark, subject, case_id, metric, grp))''',
    'CREATE INDEX IF NOT EXISTS result_values_lookup ON {schema}.result_values (benchmark, metric, subject)',
)

_SUMMARY_COLUMNS = ('subject', 'metric', 'grp', 'count', 'unavailable', *results.STATISTICS, 'commit', 'produced')
_INSERT_SUMMARY = ('INSERT INTO {schema}.result_summaries (benchmark, ' + ', '.join(_SUMMARY_COLUMNS)
                   + ', origin, imported_producer) VALUES (' + ', '.join(['%s'] * (len(_SUMMARY_COLUMNS) + 3)) + ')')
# Read the actual recipe dependency of a managed run, never today's subject mapping.
_SELECT_SUMMARY = 'SELECT benchmark, ' + ', '.join(_SUMMARY_COLUMNS) + """,
    CASE WHEN s.run_id IS NOT NULL THEN r.producer
         WHEN s.origin = 'file' THEN f.producers ->> s.subject
         ELSE s.imported_producer END AS producer, origin
    FROM {measurements}.result_summaries s
    LEFT JOIN {schema}.results_files f USING (benchmark)
    LEFT JOIN (SELECT id, COALESCE(inputs -> '{{recipe}}' ->> 'reference', '-') ||
                      COALESCE('@v1:' || measurement_identity, '') AS producer
               FROM {schema}.runs) r ON r.id = s.run_id"""
SUMMARY_TABLES = ('result_summaries', 'results_files', 'runs')   # every table _SELECT_SUMMARY reads
_ORDER = ' ORDER BY benchmark COLLATE "C", subject COLLATE "C", metric COLLATE "C", grp COLLATE "C"'

_TOP_FIELDS = ('format', 'benchmark', 'subject', 'commit', 'produced', 'values')
_VALUE_FIELDS = frozenset(('case', 'metric', 'value', 'reason', 'group'))
_GROUP_REUSE_LIMIT = 128


@dataclass(frozen=True)
class Value:
    """One per-case value: value is a float, or None with a reason; group is 'k=v;k=v' with keys sorted."""
    case: str
    metric: str
    group: str
    value: float | None
    reason: str | None
    pairs: tuple = ()     # the group as ((key, text), ...), keys sorted


@dataclass(frozen=True)
class ValuesFile:
    """A values file that passed check_values."""
    benchmark: str
    subject: str
    commit: str
    produced: str
    values: tuple
    producer: str = ''


@dataclass(frozen=True)
class StoredSummary:
    """One row of result_summaries: the results.SummaryRow and where it came from ('file' or 'values')."""
    row: results.SummaryRow
    origin: str

    def as_dict(self):
        row = dict(vars(self.row))
        del row['identity']
        if not self.row.producer:
            del row['producer']  # Preserve the original JSON for unbound rows.
        return {**row, 'origin': self.origin}


def _q(schema, template, *, measurements=None):
    from psycopg import sql
    return sql.SQL(template).format(schema=sql.Identifier(schema),
                                    measurements=sql.Identifier(measurements or schema))


def sha256_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


# ------------------------------------------------------ the values file (1)

def _group_text(value):
    """The stored text of a group value (strings as they are, true/false, numbers by repr), or None if not allowed."""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        return repr(value)
    return None


def _number(value):
    """value as a finite float, or None when it is not a finite number."""
    if type(value) is float:
        return value if math.isfinite(value) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


@dataclass(frozen=True)
class ValuesSource:
    """One bounded file shared by receipt hashing and historical row validation."""
    raw: bytes | str

    @cached_property
    def document(self):
        size = len(self.raw.encode('utf-8')) if isinstance(self.raw, str) else len(self.raw)
        if size > VALUES_LIMIT:
            raise documents.DocumentError(f'The file is {size} bytes; a values file is at most {VALUES_LIMIT} bytes.')
        return documents.decode(self.raw)


def check_values(text, find_benchmark, *, path='', keep_metrics=None):
    """Check a values file; return (ValuesFile or None, [Problem]).

    text is bytes, str or a captured ValuesSource. find_benchmark(name) returns that
    benchmark's decoded definition, or None when the project has none. Every
    problem is an error; the ValuesFile is returned only when there is none.
    A read-only comparison may keep just the rows for its selected metrics.
    Imports and summaries must use the default to retain the complete file.
    """
    problems = []

    def add(pointer, message):
        problems.append(Problem('error', path, pointer, message))

    source = text if isinstance(text, ValuesSource) else ValuesSource(text)
    try:
        document = source.document
    except documents.DocumentError as exc:
        add('', str(exc))
        return None, problems

    for key in sorted(set(document) - set(_TOP_FIELDS) - {'producer'}):
        add(documents.pointer(key), f'The field {key!r} is not part of a values file; remove it.')
    for key in _TOP_FIELDS:
        if key not in document:
            add('', f'The field {key!r} is required.')
    if 'format' in document and document['format'] != FORMAT:
        add('/format', f'The format must be exactly {FORMAT}.')
    producer = document.get('producer', '')
    if not results.valid_producer(producer):
        add('/producer', 'Use a recipe reference or - with an optional @v1 digest, or leave the producer empty.')
    commit, produced = document.get('commit'), document.get('produced')
    if 'commit' in document and not (isinstance(commit, str) and (commit == '' or results._COMMIT.fullmatch(commit))):
        add('/commit', 'The commit must be 40 lowercase hexadecimal characters or empty.')
    if 'produced' in document and not (isinstance(produced, str) and results._produced_is_valid(produced)):
        add('/produced', 'The produced date must be YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ.')

    benchmark_name, subject = document.get('benchmark'), document.get('subject')
    benchmark = None
    if 'benchmark' in document:
        benchmark = find_benchmark(benchmark_name) if documents.is_name(benchmark_name) else None
        if benchmark is None:
            add('/benchmark', f'There is no benchmark {benchmark_name!r} in this project.')
    subjects, metrics, group_by, _ = results._benchmark_names(benchmark)
    if benchmark is not None and 'subject' in document and subject not in subjects:
        add('/subject', f'{subject!r} is not a subject of benchmarks/{benchmark_name}.')

    rows = document.get('values')
    if 'values' in document and not isinstance(rows, list):
        add('/values', 'The values must be a list.')
        rows = []
    elif 'values' in document and not rows:
        add('/values', 'The values list is empty; a values file holds at least one value.')
    values, seen, groups = [], set(), {}
    row_errors = []
    for index, row in enumerate(rows or []):
        found = _check_value(row, metrics, group_by, benchmark is not None, groups, row_errors)
        if row_errors:
            for *parts, message in row_errors:
                add(documents.pointer('values', index, *parts), message)
            row_errors.clear()
        if found is None:
            continue
        case, metric, group, value, reason, labels = found
        key = (case, metric, group)
        if key in seen:
            add(documents.pointer('values', index), 'This (case, metric, group) appears earlier in the file.')
        seen.add(key)
        # An unselected outcome can still invalidate the whole file.
        if keep_metrics is None or metric in keep_metrics:
            values.append(Value(case, metric, group, value, reason, labels))
    if problems:
        return None, problems
    return ValuesFile(benchmark_name, subject, commit, produced, tuple(values), producer), problems


def group_key(pairs):
    """Exact measurement key from validated, sorted group pairs."""
    return ';'.join(f'{key}={text}' for key, text in pairs)


def _check_value(row, metrics, group_by, known, groups, problems):
    """Return fields of a valid row. Record relative error paths for the caller."""
    if not isinstance(row, dict):
        problems.append(('Each value must be an object.',))
        return None
    if not row.keys() <= _VALUE_FIELDS:
        for key in sorted(row.keys() - _VALUE_FIELDS):
            problems.append((key, f'The field {key!r} is not part of a value; remove it.'))
    case = row.get('case')
    if not (isinstance(case, str) and 1 <= len(case) <= 200):
        problems.append(('case', 'The case must be a string of 1 to 200 characters.'))
    metric = row.get('metric')
    if not isinstance(metric, str) or (known and metric not in metrics):
        problems.append(('metric', f'The metric {metric!r} is not a metric id of the benchmark.'))
    value = None
    if 'value' not in row:
        problems.append(("The field 'value' is required: a number, or null with a reason.",))
    elif row['value'] is not None:
        value = _number(row['value'])
        if value is None:
            problems.append(('value', 'The value must be a finite number, or null.'))
    reason = row.get('reason')
    if 'value' in row and row['value'] is None:
        if not (isinstance(reason, str) and 1 <= len(reason) <= 400):
            problems.append(('reason', 'A null value needs a reason of 1 to 400 characters.'))
    elif 'reason' in row:
        problems.append(('reason', 'A reason is allowed only when the value is null.'))
    group = row.get('group')
    if 'group' in row and not isinstance(group, dict):
        problems.append(('group', 'The group must be an object.'))
        return None
    if not group:
        return None if problems else (case, metric, '', value, reason, ())
    # Cache only valid groups within this file. Key by the stored text,
    # since True, 1 and 1.0 compare equal in Python.
    if len(group) == 1:
        key, = group
        labels = ((key, _group_text(group[key])),)
    else:
        labels = tuple((k, _group_text(group[k])) for k in sorted(group))
    entry = groups.get(labels)
    if entry is None:
        for key, text in labels:
            if known and key not in group_by:
                problems.append(('group', key, f"The group key {key!r} is not in the benchmark's summary.group_by."))
            if text is None:
                problems.append(('group', key, 'A group value must be a string, a number or a boolean.'))
            elif ';' in text or '=' in text or '\r' in text or '\n' in text:
                problems.append(('group', key, 'A group value may not contain ";", "=" or a line break.'))
        if problems:
            return None
        entry = group_key(labels), labels
        if len(groups) < _GROUP_REUSE_LIMIT:
            groups[labels] = entry
    elif problems:
        return None
    key, labels = entry
    return case, metric, key, value, reason, labels


# ------------------------------------------------------------ summaries (3)

def summaries_from_values(values_file):
    """The SummaryRow items of one values file: per metric, the ungrouped row and one per single key=value."""
    measured, missing = defaultdict(list), defaultdict(int)
    for item in values_file.values:
        for group in ('', *(f'{key}={text}' for key, text in item.pairs)):
            measured[item.metric, group]  # every set gets a row, even with nothing measured
            if item.value is None:
                missing[item.metric, group] += 1
            else:
                measured[item.metric, group].append(item.value)
    producer, identity = results.split_producer(values_file.producer)
    return [results.SummaryRow(subject=values_file.subject, metric=metric, group=group,
                               commit=values_file.commit, produced=values_file.produced,
                               producer=producer, identity=identity,
                               **results.summarise(measured[metric, group], missing[metric, group]))
            for metric, group in sorted(measured)]


def _fits(row, subjects, metrics, group_by):
    """True when a summary row still belongs to the benchmark: known subject and metric, group keys in group_by."""
    if row.subject not in subjects or row.metric not in metrics:
        return False
    return row.group == '' or all(pair.partition('=')[0] in group_by for pair in row.group.split(';'))


def _summary_parameters(benchmark, row, origin):
    return (benchmark, row.subject, row.metric, row.group, row.count, row.unavailable,
            *(None if getattr(row, name) is None else float(getattr(row, name)) for name in results.STATISTICS),
            row.commit, row.produced, origin, row.producer_token if origin == 'values' else None)


def summary_facts(connection, schema):
    """{question: answer} worked out from the summary rows as they are now, for readers to look in and add to.

    It is empty again once any row of SUMMARY_TABLES has changed. The answers are shared: nobody may change one.
    """
    from . import definition_rows
    return definition_rows.kept(connection, schema, SUMMARY_TABLES, 'summary facts', dict)


def _fact(facts, question, ask):
    if question not in facts:
        facts[question] = ask()
    return facts[question]


def summary_subjects(project, facts):
    """Every (benchmark, subject) with a summary row."""
    return _fact(facts, 'subjects', lambda: project._execute(
        'SELECT DISTINCT benchmark, subject FROM {schema}.result_summaries').fetchall())


def observation_problems(project, benchmarks, *, committed=False, states=None, require_producer=True, inspection=None,
                         facts=None):
    """Which subjects cannot be joined to the current definitions?

    Saved summaries preserve the original producer independently of local runs.
    Only callers preserving unattributed history under its own subject
    name may opt out of requiring a producer.
    Local scratch points remain inspectable for recovery. Publication and
    statistical comparisons require the full committed chain.
    """
    from . import builds

    names = list(set(benchmarks))
    if not names:
        return {}
    if facts is None:   # one benchmark's rows are read for less than it takes to ask whether any row changed
        facts = summary_facts(project._connection, project.schema) if len(names) > 1 else {}

    def producing():
        return project._execute("""SELECT p.reference, p.subject, p.run_id, r.measurements_sha256
        FROM {schema}.products p LEFT JOIN {schema}.runs r
          ON r.id = p.run_id AND r.reference = p.reference AND r.subject = p.subject AND r.state = 'succeeded'
        WHERE p.current AND p.reference = ANY(%s)
          AND EXISTS (SELECT 1 FROM {schema}.definitions d
                      WHERE d.directory = 'benchmarks' AND NOT d.removed AND 'benchmarks/' || d.name = p.reference
                        AND d.document -> 'subjects' @> jsonb_build_array(jsonb_build_object('name', p.subject)))
        UNION ALL
        SELECT DISTINCT 'benchmarks/' || s.benchmark, s.subject, s.run_id, NULL
        FROM {schema}.result_summaries s
        WHERE s.benchmark = ANY(%s) AND s.run_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM {schema}.products p WHERE p.current AND p.run_id = s.run_id
              AND p.reference = 'benchmarks/' || s.benchmark AND p.subject = s.subject)
        ORDER BY 1, 2""", (['benchmarks/' + name for name in names], names)).fetchall()

    if len(names) == 1:
        producers = producing()
    else:   # this answer also depends on two tables that summary_facts does not watch
        from . import definition_rows
        rest = definition_rows.table_versions(project._connection, project.schema, ('products', 'definitions'))
        known = facts.get(('producers', frozenset(names)))
        if known is None or known[0] != rest:
            known = facts['producers', frozenset(names)] = rest, producing()
        producers = known[1]
    problems = {}
    # Deduplicate the producer keys alone. Including the whole benchmark
    # document here made the database compare it for every summary row.
    saved = _fact(facts, ('saved', frozenset(names)), lambda: project._execute("""SELECT DISTINCT s.benchmark, s.subject,
            CASE WHEN s.origin = 'file' THEN f.producers ->> s.subject ELSE s.imported_producer END
        FROM {schema}.result_summaries s LEFT JOIN {schema}.results_files f USING (benchmark)
        WHERE s.benchmark = ANY(%s) AND s.run_id IS NULL""", (names,)).fetchall())
    documents = {}
    if saved:
        if inspection is not None:
            documents = {name: inspection.definitions.get('benchmarks/' + name) for name in names}
        else:
            documents = dict(project._execute("""SELECT name, document FROM {schema}.definitions
                    WHERE directory = 'benchmarks' AND name = ANY(%s) AND NOT removed""", (names,)))
    receipts = {}
    for name, subject, producer in saved:
        document = documents.get(name)
        if document is None:
            continue
        label, identity = results.split_producer(producer)
        if require_producer and not identity:
            problems[name, subject] = (f'Rebuild benchmarks/{name} for {subject} before comparing. '
                                       'Historical measurements lack producer evidence.')
        elif results.producer_changed(document, subject, producer):
            problems[name, subject] = (f'Rebuild benchmarks/{name} for {subject} before comparing. '
                                       f'The saved measurements belong to a different execution of {label}.')
        elif ':' in identity:
            receipts[name, subject] = identity.partition(':')[2]
    if receipts:
        for name, subject in builds.changed_measurements(project, receipts, inspection=inspection):
            problems[name, subject] = (f'Rebuild benchmarks/{name} for {subject} before comparing. '
                                       'The measured inputs changed or cannot be verified here.')
    if not producers:
        return problems
    if states is None:
        refs = sorted({row[0] for row in producers})
        states = builds.status(project, reproduction_targets=refs, recover=True) if committed else builds.status(
            project, focus=refs)
    for ref, subject, run_id, evidence in producers:
        benchmark = states.get(ref, {})
        entry = (benchmark.get('subjects') or {}).get(subject, {})
        if (benchmark.get('state') != 'running' and entry.get('state') == 'built'
                and entry.get('run_id') == run_id and evidence):
            continue
        reason = next(iter(entry.get('causes', [])), 'the producing run cannot be verified')
        problems[ref.split('/', 1)[1], subject] = f'Rebuild {ref} for {subject} before comparing because {reason}.'
    return problems


class Measurements:
    """One source for a comparison's row digests, observations and summaries."""

    def __init__(self, project, *, historical=False):
        self.connection = project._connection
        self.project_schema = project.schema
        self.schema = 'pg_temp' if historical else project.schema
        self._prepared = False

    def load_verified(self, values, run):
        """Reconstruct only the selected products inside the historical read transaction."""
        if self.schema != 'pg_temp' or not self.connection.info.transaction_status:
            raise RuntimeError('Historical measurements require an isolated transaction.')
        if not self._prepared:
            from psycopg import sql
            for name in ('result_values', 'result_summaries'):
                self.connection.execute(sql.SQL(
                    'CREATE TEMP TABLE {} (LIKE {} INCLUDING INDEXES) ON COMMIT DROP'
                ).format(sql.Identifier(name), sql.Identifier(self.project_schema, name)))
            self._prepared = True
        record_managed(self.connection, self.schema, values, run)

    def _execute(self, template, parameters):
        return self.connection.execute(_q(self.schema, template), parameters)

    def restore(self, benchmark, subjects):
        """Copy just the verified panel, not rows left by earlier search candidates."""
        if not self._prepared or self.schema != 'pg_temp':
            raise RuntimeError('Restoring measurements requires verified temporary rows.')
        for table in ('result_values', 'result_summaries'):
            params = (benchmark, subjects)
            where = ' WHERE benchmark = %s AND subject = ANY(%s)'
            self.connection.execute(_q(self.project_schema, 'DELETE FROM {schema}.' + table + where), params)
            self.connection.execute(_q(self.project_schema, 'INSERT INTO {schema}.' + table +
                                       ' SELECT * FROM pg_temp.' + table + where), params)
        # A caller may have an outer transaction that outlives this command.
        self.connection.execute('DROP TABLE pg_temp.result_values, pg_temp.result_summaries')
        self._prepared = False

    def observations(self, name, metrics):
        return self._execute(
            '''SELECT subject, metric, case_id, grp, value FROM {schema}.result_values
               WHERE benchmark = %s AND metric = ANY(%s) ORDER BY subject, metric, case_id, grp''',
            (name, metrics))

    def coverage(self, name, metrics):
        """Counts for metrics with distinct cases and at least one measured value."""
        return {(subject, metric): size for subject, metric, size in self._execute(
            '''SELECT subject, metric, count(*) FROM {schema}.result_values
               WHERE benchmark = %s AND metric = ANY(%s) GROUP BY subject, metric
               HAVING count(*) = count(DISTINCT case_id) AND count(value) > 0''',
            (name, metrics))}

    def summaries(self, benchmark):
        return summaries(self.connection, self.project_schema, benchmark, measurements=self.schema)

    def preview(self, name, subject, metric, run, better):
        """Rank the verified observations only when their summary belongs to this run."""
        if not self._prepared:
            return None
        key = (name, subject, metric)
        summary = self._execute('''SELECT count, unavailable, mean FROM {schema}.result_summaries
            WHERE benchmark = %s AND subject = %s AND metric = %s AND grp = '' AND run_id = %s''',
                                (*key, run)).fetchone()
        if not summary:
            return None
        order = 'ASC' if better == 'higher' else 'DESC'
        rows = self._execute(f'''SELECT case_id, grp, value, reason FROM {{schema}}.result_values
            WHERE benchmark = %s AND subject = %s AND metric = %s
            ORDER BY value {order} NULLS LAST, case_id COLLATE "C", grp COLLATE "C" LIMIT 5''', key)
        return dict(count=summary[0], unavailable=summary[1], mean=summary[2],
                    rows=[dict(case=case, group=group, value=value, reason=reason)
                          for case, group, value, reason in rows])

    def digest(self, benchmark, subject):
        """Bind the observation rows and their derived summaries to one managed run.

        Include every run link. Order by the primary keys to ignore insertion order.
        Keep the original managed column order, excluding manual import metadata.
        Return only hashes across the database boundary, even for large case sets.
        """
        if self.schema == 'pg_temp' and not self._prepared:
            return None
        row = self._execute('''SELECT
            (SELECT sha256(convert_to(string_agg(row_to_json(v)::text, chr(10)
                     ORDER BY case_id COLLATE "C", metric COLLATE "C", grp COLLATE "C"), 'UTF8'))
             FROM {schema}.result_values v WHERE benchmark = %s AND subject = %s),
            (SELECT sha256(convert_to(string_agg(row_to_json(s)::text, chr(10)
                     ORDER BY metric COLLATE "C", grp COLLATE "C"), 'UTF8'))
             FROM (SELECT benchmark, subject, metric, grp, count, unavailable, mean, median, p10, p90,
                          min, max, commit, produced, origin, run_id
                   FROM {schema}.result_summaries WHERE benchmark = %s AND subject = %s) s)''',
                               (benchmark, subject, benchmark, subject)).fetchone()
        return hashlib.sha256(row[0] + row[1]).hexdigest() if all(row) else None


def subjects_with_values(connection, schema, benchmark):
    return {subject for (subject,) in connection.execute(
        _q(schema, 'SELECT DISTINCT subject FROM {schema}.result_values WHERE benchmark = %s'), (benchmark,))}


def import_file(connection, schema, benchmark, text, document):
    """Replace the benchmark's origin-'file' summaries with the rows of its results file and record its digest.

    Subjects with values in the database keep their 'values' summaries; rows
    that no longer fit the benchmark document (an unsaved edit) are left out.
    """
    from psycopg.types.json import Jsonb
    subjects, metrics, group_by, _ = results._benchmark_names(document)
    keep = subjects_with_values(connection, schema, benchmark)
    rows = [row for row in results.read_results(text)
            if row.subject not in keep and _fits(row, subjects, metrics, group_by)]
    connection.execute(_q(schema, "DELETE FROM {schema}.result_summaries WHERE benchmark = %s AND origin = 'file'"),
                       (benchmark,))
    if rows:
        with connection.cursor() as cursor:
            cursor.executemany(_q(schema, _INSERT_SUMMARY), [_summary_parameters(benchmark, row, 'file') for row in rows])
    record_file(connection, schema, benchmark, sha256_text(text))
    producers = {row.subject: row.producer_token for row in rows if row.producer}
    connection.execute(_q(schema, 'UPDATE {schema}.results_files SET producers = %s WHERE benchmark = %s'),
                       (Jsonb(producers), benchmark))


def forget_file(connection, schema, benchmark):
    """The results file is gone: drop its origin-'file' summaries and its digest."""
    connection.execute(_q(schema, "DELETE FROM {schema}.result_summaries WHERE benchmark = %s AND origin = 'file'"),
                       (benchmark,))
    connection.execute(_q(schema, 'DELETE FROM {schema}.results_files WHERE benchmark = %s'), (benchmark,))


def record_file(connection, schema, benchmark, sha):
    connection.execute(_q(schema, '''INSERT INTO {schema}.results_files (benchmark, file_sha256) VALUES (%s, %s)
                                     ON CONFLICT (benchmark) DO UPDATE SET file_sha256 = EXCLUDED.file_sha256'''),
                       (benchmark, sha))


def record_managed(connection, schema, values, run):
    """Link the checked values and summaries to their producer in the caller's transaction."""
    replace_values(connection, schema, values)
    connection.execute(_q(schema, 'UPDATE {schema}.result_summaries SET run_id = %s '
                          'WHERE benchmark = %s AND subject = %s'), (run, values.benchmark, values.subject))


def replace_values(connection, schema, values_file):
    """Replace one (benchmark, subject)'s values and summaries; the caller holds the transaction."""
    key = (values_file.benchmark, values_file.subject)
    connection.execute(_q(schema, 'DELETE FROM {schema}.result_values WHERE benchmark = %s AND subject = %s'), key)
    connection.execute(_q(schema, 'DELETE FROM {schema}.result_summaries WHERE benchmark = %s AND subject = %s'), key)
    with connection.cursor() as cursor:
        with cursor.copy(_q(schema, 'COPY {schema}.result_values '
                                    '(benchmark, subject, case_id, metric, grp, value, reason) FROM STDIN')) as copy:
            for item in values_file.values:
                copy.write_row((*key, item.case, item.metric, item.group, item.value, item.reason))
        rows = summaries_from_values(values_file)
        cursor.executemany(_q(schema, _INSERT_SUMMARY),
                           [_summary_parameters(values_file.benchmark, row, 'values') for row in rows])
    return {'benchmark': values_file.benchmark, 'subject': values_file.subject,
            'values': len(values_file.values), 'summaries': len(rows)}


def remove_benchmark(connection, schema, benchmark):
    """Drop a benchmark's summaries and values (its results_files digest stays until save deletes the file)."""
    for table in ('result_summaries', 'result_values'):
        connection.execute(_q(schema, f'DELETE FROM {{schema}}.{table} WHERE benchmark = %s'), (benchmark,))


def prune(connection, schema, benchmark, document):
    """Drop rows that no longer fit the benchmark: unknown subjects or metrics, and summaries of unknown group keys."""
    subjects, metrics, group_by, _ = results._benchmark_names(document)
    subjects, metrics = sorted(subjects), sorted(metrics)
    for table in ('result_summaries', 'result_values'):
        connection.execute(_q(schema, f'DELETE FROM {{schema}}.{table} WHERE benchmark = %s '
                                      'AND (NOT subject = ANY(%s) OR NOT metric = ANY(%s))'),
                           (benchmark, subjects, metrics))
    stale = [(row.subject, row.metric, row.group) for row in (stored.row for stored in summaries(connection, schema, benchmark))
             if not _fits(row, set(subjects), set(metrics), group_by)]
    if stale:
        with connection.cursor() as cursor:
            cursor.executemany(_q(schema, 'DELETE FROM {schema}.result_summaries WHERE benchmark = %s '
                                          'AND subject = %s AND metric = %s AND grp = %s'),
                               [(benchmark, *key) for key in stale])


# --------------------------------------------------------------- reading (4)

def _stored(record):
    *columns, producer, origin = record
    producer, identity = results.split_producer(producer)
    return StoredSummary(results.summary_row(*columns, producer, identity), origin)


def summaries(connection, schema, benchmark, subject=None, metric=None, group=None, *, measurements=None):
    """StoredSummary rows of a benchmark, sorted by subject, metric and group.

    group None means every group, '' only the ungrouped rows, and a key the
    rows whose group is that one key (key=value), not combinations.
    """
    where, parameters = ['benchmark = %s'], [benchmark]
    if subject is not None:
        where.append('subject = %s')
        parameters.append(subject)
    if metric is not None:
        where.append('metric = %s')
        parameters.append(metric)
    return [row for _, row in _summaries(connection, schema, where, parameters, group, measurements)]


def subject_summaries(project, pairs, *, group):
    """Read the same summary columns and group selection across benchmark subjects."""
    where = ['(benchmark, subject) IN (SELECT * FROM unnest(%s::text[], %s::text[]))']
    parameters = [[name for name, _ in pairs], [subject for _, subject in pairs]]
    return _summaries(project._connection, project.schema, where, parameters, group)


def _summaries(connection, schema, where, parameters, group, measurements=None):
    if group == '':
        where.append("grp = ''")
    elif group is not None:
        where.append("left(grp, length(%s) + 1) = %s || '=' AND strpos(grp, ';') = 0")
        parameters += [group, group]
    query = _SELECT_SUMMARY + ' WHERE ' + ' AND '.join(where) + _ORDER
    statement = _q(schema, query, measurements=measurements)
    return [(record[0], _stored(record[1:])) for record in connection.execute(statement, parameters)]


def values(connection, schema, benchmark, subject, metric=None, offset=0, limit=200):
    """{'total', 'values': [{case, metric, group, value, reason}]} for one subject; total 0 when none are held."""
    where, parameters = 'benchmark = %s AND subject = %s', [benchmark, subject]
    if metric is not None:
        where += ' AND metric = %s'
        parameters.append(metric)
    total = connection.execute(_q(schema, f'SELECT count(*) FROM {{schema}}.result_values WHERE {where}'),
                               parameters).fetchone()[0]
    rows = connection.execute(_q(schema, f'''SELECT case_id, metric, grp, value, reason FROM {{schema}}.result_values
                                             WHERE {where} ORDER BY metric COLLATE "C", case_id COLLATE "C", grp COLLATE "C"
                                             OFFSET %s LIMIT %s'''), [*parameters, offset, limit]).fetchall()
    return {'total': total, 'values': [{'case': case, 'metric': row_metric, 'group': grp, 'value': value,
                                        'reason': reason} for case, row_metric, grp, value, reason in rows]}


def _render(connection, schema, names=None):
    """Use the save writer for every comparison, including a partial refresh."""
    query, args = _SELECT_SUMMARY, ()
    if names is not None:
        if not names:
            return {}
        query += ' WHERE benchmark = ANY(%s)'
        args = (list(names),)
    grouped = defaultdict(list)
    for record in connection.execute(_q(schema, query), args):
        grouped[record[0]].append(record[1:-1])
    tokens = {token: results.encode_producer(*results.split_producer(token))
              for token in {record[-1] for records in grouped.values() for record in records}}
    return {name: results.write_records([(*record[:-1], tokens[record[-1]]) for record in records])
            for name, records in grouped.items()}


def recorded_files(connection, schema):
    return dict(connection.execute(_q(schema, 'SELECT benchmark, file_sha256 FROM {schema}.results_files')))


def file_texts(connection, schema):
    """All save targets and recorded digests. Always render from current rows."""
    rendered = _render(connection, schema)
    recorded = recorded_files(connection, schema)
    return {name: (rendered.get(name), recorded.get(name)) for name in sorted(rendered.keys() | recorded.keys())}


class FileDigests:
    """One served project's last input and output hashes per benchmark. Access under the project lock."""

    def __init__(self):
        self._last = {}
        self._facts = None      # the summary_facts these hashes were compared under

    def rendered(self):
        """CSV identities from the most recent read, for inclusion in that same refresh."""
        return {name: digest for name, (_, digest) in self._last.items()}

    def read(self, connection, schema, facts=None):
        # The tables of _SELECT_SUMMARY. While no row of theirs has changed, neither has any answer below.
        facts = summary_facts(connection, schema) if facts is None else facts
        if facts is not self._facts:
            self._facts = None
            self._compare(connection, schema)
            self._facts = facts
        return self.rendered()

    def _compare(self, connection, schema):
        # Hash the same query the writer consumes, including resolved producer
        # tokens. Binary fields preserve nulls, text boundaries and signed zero.
        # Fixed-length row hashes bound the aggregate to 32 bytes per row.
        query = """SELECT benchmark, sha256(string_agg(sha256(record_send(r)), ''::bytea
                       ORDER BY subject COLLATE "C", metric COLLATE "C", grp COLLATE "C"))
                   FROM (""" + _SELECT_SUMMARY + """) r GROUP BY benchmark"""
        inputs = dict(connection.execute(_q(schema, query)))
        current = {name: pair for name, pair in self._last.items() if inputs.get(name) == pair[0]}
        changed = inputs.keys() - current.keys()
        rendered = _render(connection, schema, changed)
        for name in changed:
            current[name] = inputs[name], sha256_text(rendered[name])
        self._last = current


def file_status(connection, schema, digests=None, facts=None):
    """Compare current CSV bytes to the last import or save. Never retain the decision."""
    if digests is None:
        actual = {name: sha256_text(text) for name, text in _render(connection, schema).items()}
    else:
        actual = digests.read(connection, schema, facts)
    recorded = recorded_files(connection, schema)
    unsaved = {name for name in actual.keys() | recorded.keys() if actual.get(name) != recorded.get(name)}
    return recorded, unsaved


def overview(connection, schema, digests=None):
    """Per benchmark: subjects with results, subjects with values, summary rows per origin, and whether it differs from its file."""
    names = {name for (name,) in connection.execute(
        _q(schema, "SELECT name FROM {schema}.definitions WHERE directory = 'benchmarks' AND NOT removed"))}
    counts = defaultdict(dict)
    facts = summary_facts(connection, schema)
    for benchmark, subjects, file_rows, value_rows in _fact(facts, 'counts', lambda: connection.execute(_q(schema, '''
            SELECT benchmark, count(DISTINCT subject), count(*) FILTER (WHERE origin = 'file'),
                   count(*) FILTER (WHERE origin = 'values')
            FROM {schema}.result_summaries GROUP BY benchmark''')).fetchall()):
        counts[benchmark].update(subjects_with_results=subjects, rows_file=file_rows, rows_values=value_rows)
    for benchmark, subjects in connection.execute(_q(schema, '''
            SELECT benchmark, count(*) FROM (SELECT DISTINCT benchmark, subject FROM {schema}.result_values) AS held
            GROUP BY benchmark''')):
        counts[benchmark]['subjects_with_values'] = subjects
    recorded, unsaved = file_status(connection, schema, digests, facts)
    found = []
    for benchmark in sorted(names | set(counts) | recorded.keys()):
        count = counts.get(benchmark, {})
        file_rows, value_rows = count.get('rows_file', 0), count.get('rows_values', 0)
        found.append({'benchmark': benchmark, 'subjects_with_results': count.get('subjects_with_results', 0),
                      'subjects_with_values': count.get('subjects_with_values', 0),
                      'rows': file_rows + value_rows, 'rows_file': file_rows, 'rows_values': value_rows,
                      'differs_from_file': benchmark in unsaved})
    return found
