"""Build requests: builds asked for through the service, approved by the owner and run by its worker.

Owns section 4 of docs/plans/definition-first-projects/spec-m7.md, except the
worker's thread and lock, which service.py owns. One table of a project
schema, build_requests, holds every request: what was asked (targets, every,
scratch), what it covers (the build steps, their subjects, the commit and the
SHA-256 of every definition in the plan) and the SHA-256 of that, who asked
and who decided, and how its build ended. The owner's request is queued at
once; an agent's waits for the owner's approval, which is refused (stale) when
what the request covers has changed since it was shown. The functions the
worker needs are here too: reap_orphans, take, started, stop_asked,
ask_to_stop and finish. The few the worker calls while a build runs, with the
project closed, use a connection of their own and never the project lock.
store.py creates the table with the project schema.
"""
import datetime
import json
import os
import re
import uuid

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from metadata import StorageError

from . import builds, dependencies, launcher, operations, run_states, snapshot, steps as project_steps, store
from .definition_versions import digest as _sha256

STATES = operations.REQUEST_STATES
PENDING = operations.REQUEST_PENDING
PENDING_LIMIT = 20          # at most this many requests may await approval or be queued
EXPIRY_SECONDS = 3600       # a queued request not started within this long after its approval expires
PREFIX_MINIMUM = 6          # a request may be named by at least this many of its first characters
CHANGES_NAMED = 5
ORPHAN_PROBLEM = 'Tuldok stopped while this was running.'
_TEXT = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}')
_STATUS_ID = re.compile(operations.FULL_REQUEST_ID)
_STATUS_RUN_LIMIT = 32

TABLES = (
    '''CREATE TABLE IF NOT EXISTS {schema}.build_requests (
           id text PRIMARY KEY,
           state text NOT NULL,
           targets jsonb NOT NULL, every boolean NOT NULL, scratch boolean NOT NULL,
           covers jsonb NOT NULL, covers_sha256 text NOT NULL,
           requested_at timestamptz NOT NULL, requested_by jsonb NOT NULL,
           decided_at timestamptz, decided_by jsonb,
           started_at timestamptz, finished_at timestamptz,
           owner_pid integer, owner_boot text,
           plan_id text, cancel_requested boolean NOT NULL DEFAULT false,
           result jsonb, problem text)''',
    'ALTER TABLE {schema}.build_requests ADD COLUMN IF NOT EXISTS owner_start_ticks bigint',
)

_COLUMNS = ('id', 'state', 'targets', 'every', 'scratch', 'covers', 'requested_at', 'requested_by', 'decided_at',
            'decided_by', 'started_at', 'finished_at', 'plan_id', 'cancel_requested', 'result', 'problem')
_LISTED = tuple(column for column in _COLUMNS if column != 'covers')


def _q(schema, template):
    return sql.SQL(template).format(schema=sql.Identifier(schema))


def _who(actor):
    return {key: actor.get(key) for key in ('actor_id', 'kind', 'label')}


# ------------------------------------------------------------------- covers

def covers_sha256(covers):
    """The SHA-256 of covers as JSON with sorted keys and no spaces (UTF-8, characters as they are)."""
    return _sha256(json.dumps(covers, sort_keys=True, separators=(',', ':'), ensure_ascii=False))


def _head(project, scratch):
    """HEAD of the code root, or None when scratch or when the code root is not in Git (or has no commit)."""
    if scratch:
        return None
    code_root = builds._code_root(project)
    try:
        return snapshot.located(code_root)[2]
    except snapshot.SnapshotError:
        return None


def covered_references(made, documents):
    """Every definition bound by a plan, including non-product dependencies."""
    references = sorted({step['reference'] for step in made['steps']}
                        | {task for step in made['steps'] for task in step.get('annotations') or ()}
                        | {step['recipe'] for step in made['steps'] if step['kind'] == 'sweep'})   # spec-t7.md
    return sorted(set(references) | {other for ref in references
                                    for other in dependencies.references(documents.get(ref, {}))})


def covers(project, made, targets, *, every, scratch, planning=False, inspection=None):
    """What a build of made (plan.build_plan's result for targets) covers now (section 4).

    steps are the plan's build steps in order, each with the benchmark
    subjects execute would run (those to run that are not built yet);
    definitions has the SHA-256 of the text of every reference in the plan's
    steps, whatever its action, and of the tasks a freeze among them reads
    (whose line files the commit covers, as it covers code).
    """
    steps = []
    for step in made['steps']:
        if step['action'] != 'build':
            continue
        subjects = []
        if step['kind'] == 'benchmark':
            subjects = list(step['subjects']['run'])
        steps.append({'reference': step['reference'], 'subjects': subjects})
    inspection = inspection or builds.Inspection(project)
    documents = inspection.definitions
    references = covered_references(made, documents)
    routing = {ref: route for ref in references if (route := dependencies.machine(documents.get(ref, {})))}
    reused = [step['reference'] for step in made['steps'] if step['action'] == 'built']
    if inspection.reproduction or not reused:
        # Bind the products already verified by this plan's locked inspection.
        products = {ref: inspection.products[ref, '']['run_id'] for ref in reused if (ref, '') in inspection.products}
    else:
        products = {ref: run for ref, run in project._execute(
            "SELECT reference, run_id FROM {schema}.products WHERE current AND subject = '' AND reference = ANY(%s)",
            (reused,))}
    if scratch:
        for step in made['steps']:
            if step['kind'] == 'benchmark':
                ref = step['reference']
                subjects = inspection.reproduction.get(ref, {}).get('subjects') or {}
                products.update({ref + '#' + name: item['run_id'] for name, item in subjects.items()
                                 if item['state'] == 'built'})
    working = {ref: dependencies.fingerprint(value) for ref, value in getattr(made, 'working_sources', {}).items()}
    texts = inspection.texts
    from . import gpu_guard
    budget = gpu_guard.policy() if made.get('gpu_steps') else None
    return {'targets': list(targets), 'every': bool(every), 'scratch': bool(scratch),
            **({'gpu_policy': budget} if budget else {}),
            **({'recover': True} if made.get('recover') else {}),
            **({'continuation': dict(made['continuation'])} if 'continuation' in made else {}),
            'commit': inspection.parent_commit or (None if planning and not products else _head(project, scratch)),
            'steps': steps, 'products': products, **({'working': working} if working else {}),
            'selection': selection(project), 'routing': routing,
            'definitions': {reference: _sha256(texts[reference]) for reference in references if reference in texts}}


def selection(project):
    state = project._state()
    return dependencies.fingerprint([builds._code_root(project), state['code_root'],
                                     sorted(state['project'].get('code_paths', []))])


def bind_external(project, covered):
    """Only an owner's decision authorizes a first read of a private import."""
    external = {}
    imports = project._execute(f'''SELECT {store._REFERENCE_SQL}, text, document->'run'
        FROM {{schema}}.definitions WHERE NOT removed AND document->'run'->>'step' = 'import'
        AND {store._REFERENCE_SQL} = ANY(%s)''', ([step['reference'] for step in covered['steps']],))
    for ref, text, run in imports:
        if os.path.isabs(run['settings']['source']):
            # A changed definition must not redirect the first authorized read.
            if _sha256(text) != covered['definitions'].get(ref):
                raise store.ProjectError(f'{ref} changed. Review a fresh plan before importing.',
                                         'stale', references=[ref])
            try:
                external[ref] = project_steps.external_import_digest(run['settings'])
            except (OSError, project_steps.StepError) as exc:
                raise store.ProjectError(f'Cannot verify the external source of {ref}. Check access and retry.',
                                         'invalid', references=[ref]) from exc
    if external:
        covered['external'] = external
    return covered


def _changed(before, now):
    """Words naming what differs between two covers: the commit, or up to five references."""
    words = []
    if before.get('commit') != now.get('commit'):
        words.append(f'the commit (was {(before.get("commit") or "none")[:12]}, '
                     f'now {(now.get("commit") or "none")[:12]})')
    old, new = before.get('definitions') or {}, now.get('definitions') or {}
    references = sorted(reference for reference in set(old) | set(new) if old.get(reference) != new.get(reference))
    if references:
        more = len(references) - CHANGES_NAMED
        words.append(', '.join(references[:CHANGES_NAMED]) + (f' and {more} more' if more > 0 else ''))
    if before.get('selection') != now.get('selection'):
        words.append('the code root or code selection')
    if before.get('gpu_policy') != now.get('gpu_policy'):
        words.append('the local GPU memory policy')
    for key in ('external', 'products', 'routing', 'working'):
        if before.get(key) != now.get(key):
            words.append(f'{key} inputs for ' + ', '.join(sorted(set(before.get(key, {})) | set(now.get(key, {})))[:5]))
    if not words:
        words.append('the steps to build')
    return ' and '.join(words)


def _current(project, row, verb):
    """Return matching coverage and plan, or a problem for the caller's decision."""
    from . import plan as planning

    try:
        made = planning.build_plan(project, row['targets'], every=row['every'],
                                   recover=row['covers'].get('recover', False), working_files=row['scratch'],
                                   continuation=row['covers'].get('continuation'))
    except store.ProjectError as exc:
        return None, None, _stale_problem(row, None, str(exc), verb)
    now = _request_coverage(project, made, row['targets'], every=row['every'], scratch=row['scratch'])
    if 'external' in row['covers'] and now['definitions'] == row['covers']['definitions']:
        bind_external(project, now)
    if covers_sha256(now) != row['covers_sha256']:
        return None, None, _stale_problem(row, now, None, verb)
    return now, made, None


def _stale_problem(row, now, why, verb):
    if now is None:
        return f'The request was {verb} because the original plan is no longer available. {why}'
    return f'The request was {verb} because {_changed(row["covers"], now)} changed after review.'


# --------------------------------------------------------------- reading

def _row(project, request_id):
    row = project._execute('SELECT ' + ', '.join(_COLUMNS) + ', covers_sha256 FROM {schema}.build_requests '
                           'WHERE id = %s', (request_id,)).fetchone()
    return dict(zip(_COLUMNS + ('covers_sha256',), row))


def _with_expiry(shown):
    """shown with expires_at: when a queued request expires if it has not started; None in any other state."""
    queued = shown['state'] == 'queued' and shown['decided_at'] is not None
    shown['expires_at'] = shown['decided_at'] + datetime.timedelta(seconds=EXPIRY_SECONDS) if queued else None
    return shown


def _shown(row):
    return _with_expiry({column: row[column] for column in _COLUMNS})


def find(project, text):
    """The id of the request named by text: its id, or an unambiguous prefix of at least PREFIX_MINIMUM characters.

    Raises ProjectError not-found or ambiguous, as builds.find_run does for runs.
    """
    if not isinstance(text, str) or not _TEXT.fullmatch(text):
        raise store.ProjectError(f'{text!r} is not a build request id.', 'not-found')
    if project._execute('SELECT 1 FROM {schema}.build_requests WHERE id = %s', (text,)).fetchone() is not None:
        return text
    if len(text) < PREFIX_MINIMUM:
        raise store.ProjectError(f'There is no build request {text}; name a request by its id or at least its first '
                                 f'{PREFIX_MINIMUM} characters.', 'not-found')
    rows = project._execute('SELECT id, state, targets FROM {schema}.build_requests WHERE left(id, %s) = %s '
                            'ORDER BY requested_at DESC, id', (len(text), text)).fetchall()
    if not rows:
        raise store.ProjectError(f'There is no build request {text}.', 'not-found')
    if len(rows) > 1:
        listed = '\n'.join(f'  {request_id}  {state}  {" ".join(targets) or "-"}'
                            for request_id, state, targets in rows)
        raise store.ProjectError(f'{text} is the start of {len(rows)} build requests; give more of the id:\n{listed}',
                                 'ambiguous', references=[request_id for request_id, *_ in rows])
    return rows[0][0]


def listing(project, *, state=None, limit=100):
    """List requests with their checkpoint choice, omitting the rest of the approval evidence."""
    query = 'SELECT ' + ', '.join(_LISTED) + ", covers->'continuation' FROM {schema}.build_requests"
    parameters = ()
    if state is not None:
        query += ' WHERE state = %s'
        parameters = (state,)
    query += ' ORDER BY requested_at DESC, id LIMIT %s'
    result = []
    for row in project._execute(query, (*parameters, limit)).fetchall():
        request = _with_expiry(dict(zip(_LISTED, row[:-1], strict=True)))
        if row[-1] is not None:
            request['continuation'] = row[-1]
        result.append(request)
    return result


def _interrupted_step(steps):
    return next((step for step in reversed(steps) if step['state'] not in ('succeeded', builds.ADOPTED)), None)


def _recovery(state, runs):
    """Suggest a review using only runs recorded against this request's plan."""
    if state not in ('failed', 'cancelled', 'expired'):
        return None
    run = _interrupted_step(runs)
    if state == 'expired':
        message = 'Approval expired before work started. Check that the worker is running.'
    elif run and run['state'] == 'cancelled':
        message = 'Work stopped. Review the log and check which completed products can be reused.'
    elif run:
        message = f"Check the log for {run['reference']} ({run['state']}) before reviewing a new plan."
    elif state == 'cancelled':
        message = ('Work was cancelled. Review which completed products can be reused.' if runs else
                   'The request was cancelled. No run was recorded.')
    elif runs:
        message = 'The recorded steps completed. Check the request problem before reviewing a new plan.'
    else:
        message = 'No run was recorded. Review the current inputs before trying again.'
    return {'message': message, 'run': run['id'] if run else None}


def show(project, request_id, *, preview=False, include_experiment=False):
    """One request with its covers, and runs: the runs of its build (its plan), oldest first."""
    if include_experiment and not preview:
        raise store.ProjectError('Use include_experiment with a pending preview.', 'invalid')
    row = _row(project, find(project, request_id))
    shown = _shown(row)
    if preview:
        from . import plan
        shown['preview'] = None
        if row['state'] != 'awaiting-approval':
            shown['preview_problem'] = f'This request is {row["state"]}. Only pending approvals have a preview.'
        else:
            _now, made, shown['preview_problem'] = _current(project, row, 'not previewed')
            if made is not None:
                shown['preview'] = dict(plan.add_advice(project, made))
                if include_experiment:
                    from . import receipt_review
                    if experiment := receipt_review.request_experiment(project, row['covers'], made):
                        shown['experiment'] = experiment
    builds.reap_orphans(project._connection, project.schema)
    rows = [] if shown['plan_id'] is None else project._execute(
        'SELECT ' + ', '.join(builds._RUN_COLUMNS) + ' FROM {schema}.runs WHERE plan_id = %s ORDER BY queued_at, id',
        (shown['plan_id'],)).fetchall()
    shown['runs'] = [dict(zip(builds._RUN_COLUMNS, row)) for row in rows]
    shown['recovery'] = _recovery(shown['state'], shown['runs'])
    return shown


def status(project_id, request_id, *, dsn=None):
    """Read a stored request and its newest 32 run states in one statement.

    Bind to the admitted project's database identity, not to mutable folder
    contents. Unlike detail, this neither opens the folder nor reaps orphans.
    A request can be running before its first run is linked.
    """
    if not isinstance(request_id, str) or not _STATUS_ID.fullmatch(request_id):
        raise store.ProjectError('Use the full lowercase build request ID returned by submission.', 'invalid')
    schema = store._schema(project_id)
    query = """
        SELECT q.state, q.cancel_requested, recent.id, recent.state, recent.exit_status
        FROM {schema}.build_requests q
        LEFT JOIN LATERAL (
            SELECT r.id, r.state, r.exit_status, r.queued_at
            FROM {schema}.runs r
            WHERE r.plan_id = q.plan_id
            ORDER BY r.queued_at DESC, r.id
            LIMIT %s
        ) recent ON true
        WHERE q.id = %s
        ORDER BY recent.queued_at DESC, recent.id
    """
    try:
        with _connect(dsn) as connection:
            rows = connection.execute(_q(schema, query), (_STATUS_RUN_LIMIT + 1, request_id)).fetchall()
    except (StorageError, psycopg.Error):
        raise store.ProjectError('Request status is unavailable in this project store.', 'unavailable') from None
    if not rows:
        raise store.ProjectError('No build request has that ID in this project store.', 'not-found')
    state, cancel_requested, *_ = rows[0]
    if state not in STATES or type(cancel_requested) is not bool:
        raise store.ProjectError('The stored request state is unsupported.', 'unavailable')
    runs = []
    for _, _, run_id, run_state, exit_status in rows[:_STATUS_RUN_LIMIT]:
        if run_id is None:  # The outer join's empty child, not a run.
            continue
        if (not isinstance(run_id, str) or not _STATUS_ID.fullmatch(run_id)
                or run_state not in run_states.PERSISTED
                or (exit_status is not None and (type(exit_status) is not int or not -(2**31) <= exit_status < 2**31))):
            raise store.ProjectError('The stored run status is unsupported.', 'unavailable')
        runs.append(dict(id=run_id, state=run_state, exit_status=exit_status))
    return dict(project_id=project_id, id=request_id, state=state, ended=ended(state),
                cancel_requested=cancel_requested, runs=runs, runs_truncated=len(rows) > _STATUS_RUN_LIMIT)


# -------------------------------------------------------------- requests

def _pin_commit(project, made):
    """Plans without reused products defer the Git read until review."""
    if not made.review['scratch'] and not made.review.get('commit'):
        made.review['commit'] = _head(project, False)


def review_id(project, made, *, expected=None):
    """Match the exact plan displayed by a client, excluding advisory free space."""
    _pin_commit(project, made)
    current = covers_sha256(made.review)
    if expected is not None and current != expected:
        raise store.ProjectError('The dependencies of ' + ', '.join(made['targets'][:5]) +
                                 ' changed after planning. Review a fresh plan before requesting a build.', 'stale')
    return current


def _request_coverage(project, made, targets, *, every, scratch, review=None):
    """Bind this decision's fresh plan once. Never reread HEAD after comparing the token."""
    if scratch != made.review['scratch']:
        raise store.ProjectError('The build mode changed. Review a fresh plan.', 'stale')
    if review is not None:
        review_id(project, made, expected=review)
    elif not scratch:
        _pin_commit(project, made)
    # Requests retain the original scope (including "every") and scratch
    # choice. Owner-only external digests must never enter the public review.
    return dict(made.review, targets=list(targets), every=bool(every))


def _reconnect(project, actor, key, targets, review, recover, continuation):
    """Under the project lock, find an earlier submission even after it finished or was declined."""
    request_id = covers_sha256(['agent-v1', project.project_id, actor['actor_id'], key])[:32]
    if not project._execute('SELECT 1 FROM {schema}.build_requests WHERE id = %s', (request_id,)).fetchone():
        return request_id, None
    previous = _row(project, request_id)
    # An owner's approval may have added private input digests after the agent reviewed the plan.
    covered = {k: v for k, v in previous['covers'].items() if k != 'external'}
    if (previous['requested_by']['actor_id'] != actor['actor_id'] or previous['targets'] != list(targets)
            or covered.get('continuation') != continuation
            or covered.get('recover', False) != recover or covers_sha256(covered) != review):
        raise store.ProjectError('This key already identifies another review. Inspect the original request.',
                                 'conflict', references=[request_id])
    return request_id, _shown(previous)


def request(project, targets, *, every, scratch, actor, eligible=False, recover=False, review=None, defer=False,
            client_key=None, targets_only=False, continuation=None):
    """Ask for a build of targets; return the request (with covers).

    Refused (ProjectError): not-found for a target that is not a definition,
    blocked when a target cannot be built, nothing-to-build when the plan has
    no build step, too-many when PENDING_LIMIT requests await approval or are
    queued. Only an owner may queue immediately. Deferred requests go through
    the same dependency recheck at approval as agent requests.
    """
    from . import plan as planning

    request_id = None
    if client_key is not None:
        if (actor.get('kind') != 'agent' or not actor.get('actor_id') or not review or not targets
                or every or eligible or scratch):
            raise store.ProjectError('Use client_key as an agent with a review and explicit committed targets.',
                                     'invalid')
        request_id, earlier = _reconnect(project, actor, client_key, targets, review, recover, continuation)
        if earlier is not None:
            if targets_only:
                planning.require_targets_only(earlier['covers'], targets, request_id=request_id)
            return earlier
    planning.require_build_mode(recover=recover, scratch=scratch)
    made = planning.build_plan(project, list(targets), every=every, eligible=eligible, recover=recover,
                               working_files=scratch, targets_only=targets_only, continuation=continuation)
    if client_key is not None and list(targets) != made['targets']:
        raise store.ProjectError('Use the resolved targets returned by plan with client_key.', 'invalid')
    if eligible:
        # Approval and later rechecks cover this exact list, even when another
        # target becomes runnable before the worker gets to the request.
        targets = made['targets']
    covered = _request_coverage(project, made, targets, every=every, scratch=scratch, review=review)
    planning.require_unblocked(made)
    if made.get('request_problem'):
        raise store.ProjectError(made['request_problem'], 'not-ready')
    if made['counts']['build'] == 0:
        raise store.ProjectError('Nothing would be built: everything asked for is built already.', 'nothing-to-build')
    pending = project._execute('SELECT count(*) FROM {schema}.build_requests WHERE state = ANY(%s)',
                               (list(PENDING),)).fetchone()[0]
    if pending >= PENDING_LIMIT:
        raise store.ProjectError(f'{pending} build requests already await approval or are queued; at most '
                                 f'{PENDING_LIMIT} may. Wait for them, or cancel some.', 'too-many')
    queue_now = actor.get('kind') == 'owner' and not defer
    if queue_now:
        bind_external(project, covered)
    request_id = request_id or uuid.uuid4().hex
    project._execute('''INSERT INTO {schema}.build_requests (id, state, targets, every, scratch, covers, covers_sha256,
                            requested_at, requested_by, decided_at, decided_by)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, now(), %s, CASE WHEN %s THEN now() END, %s)''',
                     (request_id, 'queued' if queue_now else 'awaiting-approval', Jsonb(list(targets)), bool(every),
                      bool(scratch), Jsonb(covered), covers_sha256(covered), Jsonb(_who(actor)), queue_now,
                      Jsonb(_who(actor)) if queue_now else None))
    return _shown(_row(project, request_id))


def _awaiting(project, text):
    row = _row(project, find(project, text))
    if row['state'] != 'awaiting-approval':
        raise store.ProjectError(f'Build request {row["id"]} is {row["state"]}; only a request awaiting approval can '
                                 'be approved or declined.', 'not-awaiting')
    return row


def ended(state):
    return state in operations.REQUEST_ENDED


def _channel(schema, request_id):
    return 'tu_request_' + _sha256(f'{schema}.{request_id}')[:48]


def _complete(project, request_id, state, problem, *, decision=None, plan_id=None, steps=None):
    """End a request once under the project lock. Wake listeners on the same commit."""
    if not ended(state):
        raise ValueError(state)
    actor = Jsonb(_who(decision)) if decision is not None else None
    result = Jsonb(list(steps)) if steps is not None else None
    project._execute('''UPDATE {schema}.build_requests SET state = %s, finished_at = now(), problem = %s,
                            decided_at = CASE WHEN %s THEN now() ELSE decided_at END,
                            decided_by = coalesce(%s, decided_by), plan_id = coalesce(%s, plan_id),
                            result = coalesce(%s, result)
                        WHERE id = %s AND finished_at IS NULL RETURNING pg_notify(%s, '')''',
                     (state, problem, decision is not None, actor, plan_id, result, request_id,
                      _channel(project.schema, request_id)))


def approve(project, request_id, *, actor):
    """Queue a request awaiting approval, when what it covers is unchanged; return it.

    Refused: not-awaiting for a request in another state; stale when its covers,
    computed again now, has another SHA-256 (the request is then declined, its
    problem naming what changed).
    """
    row = _awaiting(project, request_id)
    now, _made, problem = _current(project, row, 'declined')
    if problem:
        _complete(project, row['id'], 'declined', problem, decision=actor)
        raise store.ProjectError(problem + ' Ask for the build again to see what it covers now.', 'stale',
                                 references=[row['id']])
    bind_external(project, now)
    project._execute('''UPDATE {schema}.build_requests SET state = 'queued', decided_at = now(), decided_by = %s,
                        covers = %s, covers_sha256 = %s WHERE id = %s''',
                     (Jsonb(_who(actor)), Jsonb(now), covers_sha256(now), row['id']))
    return _shown(_row(project, row['id']))


def decline(project, request_id, *, actor, reason=''):
    """Decline a request awaiting approval (not-awaiting otherwise); the reason becomes its problem."""
    row = _awaiting(project, request_id)
    _complete(project, row['id'], 'declined', reason or None, decision=actor)
    return _shown(_row(project, row['id']))


def cancel(project, request_id, *, actor):
    """Cancel a request: one awaiting approval or queued is cancelled; a running one is asked to stop.

    For a running request cancel_requested is set (the worker's stop function
    reads it) and every queued or running run of its plan is cancelled with
    builds.cancel; the worker records it cancelled when its build ends. Any
    other state is refused (not-cancellable).
    """
    row = _row(project, find(project, request_id))
    if row['state'] in PENDING:
        _complete(project, row['id'], 'cancelled', f'Cancelled by {actor.get("label") or actor.get("kind")}.')
    elif row['state'] == 'running':
        project._execute('UPDATE {schema}.build_requests SET cancel_requested = true WHERE id = %s', (row['id'],))
        if row['plan_id'] is not None:
            active = project._execute('SELECT id FROM {schema}.runs WHERE plan_id = %s AND state = ANY(%s)',
                                      (row['plan_id'], list(builds.ACTIVE))).fetchall()
            for (run_id,) in active:
                try:
                    builds.cancel(project, run_id)
                except store.ProjectError as exc:
                    if exc.code != 'not-active':  # it ended meanwhile
                        raise
    else:
        raise store.ProjectError(f'Build request {row["id"]} is {row["state"]}; only a request awaiting approval, '
                                 'queued or running can be cancelled.', 'not-cancellable')
    return _shown(_row(project, row['id']))


# ------------------------------------------------------------- the worker

def reap_orphans(project, *, worker_pid=None):
    """Mark failed every running request whose owner process is gone (or ran before this boot).

    worker_pid, given by the worker between requests while it holds the
    worker lock, counts a running request of that process as gone too: the
    worker runs one request at a time, so one still running then was left
    unrecorded. Returns the ids marked.
    """
    rows = project._execute("SELECT id, owner_pid, owner_boot, owner_start_ticks FROM {schema}.build_requests "
                            "WHERE state = 'running'").fetchall()
    boot = builds.boot_id()
    gone = [request_id for request_id, pid, owner_boot, ticks in rows
            if pid == worker_pid or not builds.owner_alive(pid, owner_boot, ticks, boot)]
    for request_id in gone:
        _complete(project, request_id, 'failed', ORPHAN_PROBLEM)
    return gone


def take(project):
    """The oldest queued request that may run, marked running by this process: (request, plan), or None.

    Requests are taken in the order they were queued (decided_at). One
    queued more than EXPIRY_SECONDS ago becomes expired; one whose covers,
    computed again, has another SHA-256 becomes failed, naming what changed.
    Each is passed over and the next one looked at.
    """
    while True:
        found = project._execute('''SELECT id, now() - decided_at > make_interval(secs => %s)
                                     FROM {schema}.build_requests WHERE state = 'queued'
                                     ORDER BY decided_at, requested_at, id LIMIT 1''', (EXPIRY_SECONDS,)).fetchone()
        if found is None:
            return None
        request_id, expired = found
        row = _row(project, request_id)
        if expired:
            _complete(project, request_id, 'expired',
                      f'It was approved more than {EXPIRY_SECONDS / 3600:g} h ago and had not started; '
                      'ask for the build again.')
            continue
        try:
            _now, made, problem = _current(project, row, 'not run')
        except Exception as exc:  # not a refusal: this request fails and the worker goes on
            _complete(project, request_id, 'failed', f'{type(exc).__name__}: {exc}')
            continue
        if problem:
            _complete(project, request_id, 'failed', problem)
            continue
        project._execute('''UPDATE {schema}.build_requests SET state = 'running', started_at = now(),
                                owner_pid = %s, owner_boot = %s, owner_start_ticks = %s WHERE id = %s''',
                         (os.getpid(), builds.boot_id(), launcher.owner_start_ticks(), request_id))
        return _shown(_row(project, request_id)), made


def _connect(dsn):
    return psycopg.connect(store.connection_info(dsn), autocommit=True)


def _receive(connection, seconds):
    next(connection.notifies(timeout=seconds, stop_after=1), None)


def wait(dsn, schema, request_id, seconds):
    """Subscribe before checking so completion cannot fall between the check and subscription.

    A notification only shortens the wait. The caller always reads the actual result afterwards.
    """
    with _connect(dsn) as connection:
        connection.execute(sql.SQL('LISTEN {}').format(sql.Identifier(_channel(schema, request_id))))
        row = connection.execute(_q(schema, 'SELECT state FROM {schema}.build_requests WHERE id = %s'),
                                 (request_id,)).fetchone()
        if row and not ended(row[0]):
            _receive(connection, seconds)


def started(dsn, schema, request_id, run_id):
    """Record the plan of a running request from its first run (once); return whether it is asked to stop.

    Called while a build runs, with the project closed: uses its own connection.
    """
    with _connect(dsn) as connection:
        connection.execute(_q(schema, '''UPDATE {schema}.build_requests
                                             SET plan_id = (SELECT plan_id FROM {schema}.runs WHERE id = %s)
                                         WHERE id = %s AND plan_id IS NULL'''), (run_id, request_id))
        row = connection.execute(_q(schema, 'SELECT cancel_requested FROM {schema}.build_requests WHERE id = %s'),
                                 (request_id,)).fetchone()
    return bool(row and row[0])


def stop_asked(dsn, schema, request_id):
    """Whether cancelling was asked for the request; its own connection, for the build's stop function."""
    with _connect(dsn) as connection:
        row = connection.execute(_q(schema, 'SELECT cancel_requested FROM {schema}.build_requests WHERE id = %s'),
                                 (request_id,)).fetchone()
    return bool(row and row[0])


def ask_to_stop(dsn, schema, request_id):
    """Set cancel_requested on a running request without opening the project (the service closing)."""
    with _connect(dsn) as connection:
        connection.execute(_q(schema, "UPDATE {schema}.build_requests SET cancel_requested = true "
                                      "WHERE id = %s AND state = 'running'"), (request_id,))


def waiting(dsn, schema):
    """Whether any request is queued or running: the worker's cheap look before it opens the project."""
    with _connect(dsn) as connection:
        return connection.execute(_q(schema, "SELECT EXISTS (SELECT 1 FROM {schema}.build_requests "
                                             "WHERE state IN ('queued', 'running'))")).fetchone()[0]


def finish(project, request_id, *, done=None, problem=None, plan_id=None, steps=None):
    """Record how a running request's build ended; return the request.

    done is what builds.execute returned, or None when it raised; problem is
    then the refusal's message. succeeded when done is ok; cancelled when
    cancel was requested; otherwise failed, with the problem of the step that
    did not succeed (or problem). result is the steps (done's, or steps: those
    that ended before it raised).
    """
    row = _row(project, request_id)
    if done is not None:
        steps, plan_id = done['steps'], done['plan_id']
    if done is not None and done['ok']:
        state, problem = 'succeeded', None
    elif row['cancel_requested']:
        state, problem = 'cancelled', 'It was cancelled while it ran.' + (f' {problem}' if problem else '')
    else:
        state = 'failed'
        if done is not None:
            step = _interrupted_step(steps)
            if step is None:
                problem = 'The build stopped before it was done.'
            else:
                name = step['reference'] + (f" {step['subject']}" if step['subject'] else '')
                if step['state'] == 'cancelled':
                    problem = f'The build could not finish because {name} was cancelled.'
                else:
                    problem = f"{name} ended {step['state']}. {step['problem'] or ''}".rstrip()
    _complete(project, request_id, state, problem, plan_id=plan_id, steps=steps or [])
    return _shown(_row(project, request_id))
