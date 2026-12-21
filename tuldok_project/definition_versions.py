"""Exact project-local definition text retained by approved plans.

A code commit need not contain the project, and approval can cover unsaved
text. Keep one copy per digest. Execution still checks live inputs at launch.
"""
import hashlib

from psycopg.types.json import Jsonb

from .errors import ProjectError

TABLES = (
    '''CREATE TABLE IF NOT EXISTS {schema}.definition_versions (
           sha256 text PRIMARY KEY, text text NOT NULL,
           CHECK (sha256 = encode(sha256(convert_to(text, 'UTF8')), 'hex')))''',
    '''CREATE TABLE IF NOT EXISTS {schema}.plan_definitions (
           plan_id text NOT NULL REFERENCES {schema}.plans (id) ON DELETE CASCADE,
           reference text NOT NULL, sha256 text NOT NULL REFERENCES {schema}.definition_versions (sha256),
           PRIMARY KEY (plan_id, reference))''',
    'CREATE INDEX IF NOT EXISTS plan_definitions_ref ON {schema}.plan_definitions (reference)',
    'CREATE INDEX IF NOT EXISTS plan_definitions_version ON {schema}.plan_definitions (sha256)',
)


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def record_plan(project, plan_id, plan, scratch, approved):
    """Publish the plan and its complete reviewed definition set atomically."""
    with project._connection.transaction():
        project._execute('INSERT INTO {schema}.plans (id, created_at, targets, steps, scratch) '
                         'VALUES (%s, now(), %s, %s, %s)',
                         (plan_id, Jsonb(plan['targets']), Jsonb(plan['steps']), scratch))
        # Already retained versions need no working copy. Only look up missing
        # texts, by the approved reference, while holding the project lock.
        missing = project._execute("""SELECT a.key, a.value, d.text
            FROM jsonb_each_text(%s) a
            LEFT JOIN {schema}.definition_versions v ON v.sha256 = a.value
            LEFT JOIN {schema}.definitions d ON d.directory || '/' || d.name = a.key AND NOT d.removed
            WHERE v.sha256 IS NULL""", (Jsonb(approved),)).fetchall()
        for reference, expected, text in missing:
            if text is None or digest(text) != expected:
                raise ProjectError(f'{reference} is not what the build was approved with; ask for the build again.',
                                   'stale', references=[reference])
        if missing:
            project._execute("""INSERT INTO {schema}.definition_versions (sha256, text)
                SELECT * FROM unnest(%s::text[], %s::text[]) ON CONFLICT (sha256) DO NOTHING""",
                             ([row[1] for row in missing], [row[2] for row in missing]))
        project._execute("""INSERT INTO {schema}.plan_definitions (plan_id, reference, sha256)
            SELECT %s, key, value FROM jsonb_each_text(%s)""", (plan_id, Jsonb(approved)))


def read(project, plan_id, reference, expected=None):
    """Return the exact approved text or None for a plan without this binding."""
    row = project._execute("""SELECT p.sha256, v.text FROM {schema}.plan_definitions p
        JOIN {schema}.definition_versions v USING (sha256)
        WHERE p.plan_id = %s AND p.reference = %s""", (plan_id, reference)).fetchone()
    if row is None:
        return None
    if expected is not None and row[0] != expected:
        raise ProjectError(f'{reference} disagrees with its recorded plan.', 'stale', references=[reference])
    return row[1]


def forget(project, references):
    """Release only the versions orphaned by this permanent deletion, in its transaction."""
    rows = project._execute('DELETE FROM {schema}.plan_definitions WHERE reference = ANY(%s) RETURNING sha256',
                            (references,)).fetchall()
    if rows:
        project._execute('''DELETE FROM {schema}.definition_versions v WHERE v.sha256 = ANY(%s)
                            AND NOT EXISTS (SELECT FROM {schema}.plan_definitions p WHERE p.sha256 = v.sha256)''',
                         (list({row[0] for row in rows}),))
