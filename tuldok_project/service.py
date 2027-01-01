"""The operations of one served project folder, called with an actor and JSON arguments.

Owns section 3 of docs/plans/definition-first-projects/spec-m7.md. Service.call
checks a call against the table in operations.py (the operation exists, the
actor satisfies its who rule from kind and scopes alone, the arguments match
its schema), runs it with the project open only for the moment it needs, and
returns a JSON-plain object. Calls are answered one at a time under one lock
of the service. Every mutating call that passed the actor check writes one
activity row, done or refused. The six operations on build requests are
passed to build_requests. The five reads inside a product (spec-d1.md), the
three reads of a model's weights (spec-d2.md), the two of the fields a run
kept (spec-d6.md), the three of a model's graph (spec-t2.md) and the five of
an embeddings set (docs/plans/training-and-curation/spec-t5.md) find the
finished run (and for weights_compare and the graph's overlay and comparison
the other run, for an embeddings set the run of its records) with the project
open for a moment and read its output directory through inside.py,
inside_weights.py, inside_fields.py, inside_graph.py and embeddings.py after
closing it; embeddings, which lists a dataset's sets, finds the products
under the lock and reads their indexes after;
product_file does the same for the file route; those reads run outside the
lock, so a long one holds up no other call. The five reads of what a
training script logged (docs/plans/training-and-curation/spec-t1.md) do the
same for a run in any state that has a directory (training.py), and
product_file serves a file under training/ of such a run. The five operations
on annotations (spec-d4.md section 5) work the same way: what the database
holds of a task (its rows, the hashes kept for its product) is read under the
lock, the product is read and hashed outside it (annotation_records), and
what was computed is kept under the lock again; set_annotation finds and
reads the records it names before it takes the lock to check and store them.
The five operations on the Pumas endpoint (spec-d5.md sections 2 and 4) call
it outside the lock, through pumas.py: endpoint, set_endpoint and
find_endpoints need no project at all (the address is a setting of the
machine, in local.py's settings file), and suggestion_models and
suggest_annotation find the task's product under the lock and read it and
ask the endpoint after releasing it. Two of the three comparisons of
spec-t3.md (intervals, model_compare) read the project under the lock and
resample its per-case values after releasing it (comparing.py). The seven
operations of serving (docs/plans/training-and-curation/spec-t6.md section 6)
are answered outside the lock too: serve_start and serve_approve work out
what a served process needs with the project open (its product, its
environment's interpreter, the code snapshot) and leave the process to
serving.Supervisor, which the service holds and closes; serve_predict never
opens the project; serve_values imports values under the lock. Nothing here
knows of HTTP or of the app's access layer.

The worker (section 4) is one thread per service, started by start() and
stopped by close(). It runs queued build requests one at a time while it
holds a non-blocking flock on <local home>/<project id>/build-requests.lock,
so one process on the machine runs a project's requests; a service whose
worker finds the lock taken reports worker "elsewhere" and tries again every
pass. About every POLL_SECONDS it looks, on a connection of its own, whether
any request is queued or running; only then does it open the project, mark
orphaned requests failed and take the oldest queued one, and it runs that
one with builds.execute with the project closed. It does not take the
service's call lock. close() asks a running build to stop and waits up to
CLOSE_SECONDS for the thread.
"""
import datetime
import fcntl
import json
import logging
import math
import os
import threading
import time

import psycopg

from . import (activity, annotation_records, annotation_review, annotation_rows, annotations, benchmark_evidence,
               build_requests, builds, charts, check, checkpoint_stop, comparing, dependencies, documents, embeddings, environments, folder, inside, inside_fields,
               inside_graph, inside_weights, launcher, local, operations, output_tables, plan, pumas, result_rows, schema_match, serve_protocol, serving, snapshot, step_outputs, store,
               sweeps, training, usage, work_budget, workspace)
from .documents import Problem
from .errors import AdditionalBuildsRequired

CHECK_PROBLEMS = 200

# The reads inside a product (spec-d1.md, spec-d2.md, spec-d6.md, and spec-t2.md's model graph), each a function of
# ({argument: inside.Product}, arguments):
# the products of the arguments in PRODUCT_ARGUMENTS that the call gives. call() finds them under the service's lock
# and reads outside it: decompressing a large member, parsing a large mesh or comparing two large weights files takes
# seconds, and the other calls (the page's own readings among them) must not wait for it. inside.py guards what it
# keeps.
PRODUCT_ARGUMENTS = ('run', 'other_run', 'records_run')
INSIDE_READS = {
    'records': lambda found, a: inside.records(found['run'], offset=a.get('offset', 0), limit=a.get('limit', 50),
                                               kind=a.get('kind'), split=a.get('split')),
    'record': lambda found, a: inside.record(found['run'], a.get('id'), path=a.get('path')),
    'inside': lambda found, a: inside.inside(found['run'], path=a.get('path', ''), offset=a.get('offset', 0),
                                             limit=a.get('limit', 200)),
    'array_slice': lambda found, a: inside.array_slice(found['run'], path=a['path'], array=a.get('array'),
                                                       axes=a.get('axes'), index=a.get('index'),
                                                       most=a.get('most', 256)),
    'array_summary': lambda found, a: inside.array_summary(found['run'], path=a['path'], array=a.get('array'),
                                                           bins=a.get('bins', 64)),
    'weights': lambda found, a: inside_weights.weights(found['run']),
    'weights_compare': lambda found, a: inside_weights.weights_compare(
        found['run'], path=a['path'], other=found['other_run'], other_path=a['other_path'],
        select_layers=a.get('select_layers'), sample_per_tensor=a.get('sample_per_tensor')),
    'array_tiles': lambda found, a: inside_weights.array_tiles(found['run'], path=a['path'], array=a.get('array'),
                                                               across=a.get('across'), axes=a.get('axes'),
                                                               index=a.get('index'), first=a.get('first', 0),
                                                               most=a.get('most', 16)),
    'fields': lambda found, a: inside_fields.fields(found['run']),
    'field_compare': lambda found, a: inside_fields.field_compare(found['run'], entry=a['entry'], case=a['case'],
                                                                  axis=a.get('axis'), index=a.get('index'),
                                                                  mean_free=a.get('mean_free', False)),
    'model_graph': lambda found, a: inside_graph.model_graph(found['run'], depth=a.get('depth'),
                                                             opened=a.get('open', ()), closed=a.get('close', ())),
    'model_graph_overlay': lambda found, a: inside_graph.model_graph_overlay(
        found['run'], kind=a['kind'], against=a.get('against'), other=found.get('other_run'), path=a.get('path'),
        other_path=a.get('other_path')),
    'model_graph_compare': lambda found, a: inside_graph.model_graph_compare(found['run'], other=found['other_run']),
    # Curation by embeddings (docs/plans/training-and-curation/spec-t5.md section 4): a set in run's product, the
    # records it describes in records_run's (default run's).
    'embedding_map': lambda found, a: embeddings.embedding_map(
        found['run'], found.get('records_run', found['run']), a['name'], colour=a.get('colour'),
        cells=a.get('cells', 24), thin=a.get('thin', 0.25)),
    'embedding_neighbours': lambda found, a: embeddings.embedding_neighbours(
        found['run'], found.get('records_run', found['run']), a['name'], record=a['record'],
        limit=a.get('limit', 12)),
    'embedding_duplicates': lambda found, a: embeddings.embedding_duplicates(
        found['run'], found.get('records_run', found['run']), a['name'], threshold=a.get('threshold', 0.98),
        limit=a.get('limit', 200)),
    'embedding_outliers': lambda found, a: embeddings.embedding_outliers(
        found['run'], found.get('records_run', found['run']), a['name'], k=a.get('k', 5), limit=a.get('limit', 50)),
    'embedding_leakage': lambda found, a: embeddings.embedding_leakage(
        found['run'], found.get('records_run', found['run']), a['name'], threshold=a.get('threshold', 0.95),
        train=a.get('train', 'train'), limit=a.get('limit', 200)),
}
# The reads of what a training script logged (docs/plans/training-and-curation/spec-t1.md section 4), each a function
# of (training.Run, arguments): the run is found under the service's lock, whatever its state, and its files are read
# outside it, as the reads inside a product are.
TRAINING_READS = {
    'training': lambda run, a: training.overview(run),
    'training_series': lambda run, a: training.series(run, a['series'], most=a.get('most', 1000)),
    'training_histograms': lambda run, a: training.histograms(run, name=a['name'], kind=a['kind'],
                                                              most=a.get('most', 120), bins=a.get('bins', 48)),
    'training_samples': lambda run, a: training.samples(run, name=a.get('name'), offset=a.get('offset', 0),
                                                        limit=a.get('limit', 50)),
    'training_sample': lambda run, a: training.sample(run, index=a['index']),
}
# The reads of annotations (spec-d4.md section 5): each takes the service's lock itself, only for its database work.
ANNOTATION_READS = ('annotation_tasks', 'annotated_records', 'annotation',
                    'annotation_sets', 'annotation_agreement', 'annotation_compare')   # the last three: spec-t4
# The calls to the Pumas endpoint (spec-d5.md): each is made outside the service's lock; those that read a project
# take the lock themselves, only for their database work.
# The comparisons of spec-t3.md that resample per-case values: read under the lock, computed outside it.
COMPARING_READS = ('intervals', 'model_compare', 'benchmark_evidence')
# keep_annotation reads the sets outside the lock, then keeps its decision as set_annotation does (spec-t4.md).
# Serving (spec-t6.md section 6): each takes the lock itself, only to read or change the project.
SERVING_CALLS = ('served', 'serve_session', 'serve_start', 'serve_approve', 'serve_stop', 'serve_predict',
                 'serve_values')
OUTSIDE_LOCK = ANNOTATION_READS + COMPARING_READS + SERVING_CALLS + (
    'keep_annotation', 'endpoint', 'set_endpoint', 'find_endpoints', 'suggestion_models', 'suggest_annotation',
    'embeddings', 'set_embedder', 'wait_build', 'output_table', 'output_figure', 'saved_case', 'experiment_notes', 'case_followup',
    'decision_review_proposal', 'decision_proposal_index', 'run')
POLL_SECONDS = 1.0          # how often the worker looks for a queued request
CLOSE_SECONDS = 30.0        # how long close() waits for the worker
WORKER_LOCK = 'build-requests.lock'
_LOG = logging.getLogger(__name__)
_TARGET_ARGUMENTS = ('reference', 'run', 'request', 'task', 'session')


_PLAIN_ALREADY = frozenset((str, int, bool, type(None)))


def _plain(value):
    """value as plain JSON: datetimes as ISO 8601 text in UTC, non-finite numbers as None, tuples as lists.

    Dictionaries and lists are always new, so the caller may change the answer.
    """
    # Most items are text or whole numbers, and are kept here without a call for each.
    kind = type(value)
    if kind is dict:
        return {key if type(key) is str else str(key): item if type(item) in _PLAIN_ALREADY else _plain(item)
                for key, item in value.items()}
    if kind is list or kind is tuple:
        return [item if type(item) in _PLAIN_ALREADY else _plain(item) for item in value]
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, datetime.datetime):
        if value.tzinfo is not None:
            value = value.astimezone(datetime.timezone.utc)
        return value.isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    raise TypeError(f'{type(value).__name__} is not plain JSON.')


def _allowed(who, actor):
    """Whether actor ({kind, scopes, ...}) satisfies the who rule, as the host's access.require calls would."""
    kind, scopes = actor.get('kind'), actor.get('scopes')
    if kind not in ('owner', 'agent') or not isinstance(scopes, (list, tuple)):
        return False
    if who in ('inspect', 'edit', 'cancel'):
        return who in scopes
    if who == 'request':
        return 'inspect' in scopes and (kind == 'owner' or 'execute' in scopes)
    if who == 'owner':
        return kind == 'owner' and 'approve-execution' in scopes
    return False


def _argument_problems(operation, arguments):
    validator = schema_match.validator(operation.arguments)
    return [Problem('error', '', '/' + '/'.join(str(part) for part in error.absolute_path), error.message)
            for error in sorted(validator.iter_errors(arguments), key=lambda error: list(error.absolute_path))]


def _target(arguments):
    if isinstance(arguments, dict):
        for key in _TARGET_ARGUMENTS:
            if isinstance(arguments.get(key), str):
                if key == 'task':  # a task is named by its reference, given as a bare name or not
                    return annotation_rows.reference(documents.bare_name(arguments[key], annotation_rows.DIRECTORY))
                return arguments[key]
    return ''


def _detail(name, result):
    """The detail of a done activity row: how many records a change of annotations touched."""
    if name == 'set_annotation':
        return f'{result["set"]} set, {result["removed"]} removed'
    if name == 'revert_annotations':
        return f'{result["reverted"]} reverted'
    if name == 'set_endpoint':
        return 'set' if result['address'] else 'cleared'
    if name == 'keep_annotation':
        return f'{result["record"]} {result["state"]}'
    if name == 'set_embedder':
        return 'set' if result['model'] else 'default'
    return ''


def _now():
    """The time an annotation is made: UTC, to the second (spec-d4.md section 2)."""
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _write_cancel_file(directory):
    """Ask the launcher running in directory to cancel its run (builds.cancel does the same with a run's row)."""
    try:
        os.close(os.open(os.path.join(directory, launcher.CANCEL_FILE),
                         os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o644))
    except OSError:
        pass  # the run ended and its directory went, or it was asked already


class Service:
    """One project folder served by one process; see the module docstring."""

    def __init__(self, folder, *, dsn=None):
        """Open the folder once (importing what changed) and close it; raises ProjectError when it does not open."""
        self.folder = os.path.realpath(os.fspath(folder))
        self.dsn = dsn
        self._lock = usage.TimedLock(threading.Lock())
        self._result_digests = result_rows.FileDigests()
        self._worker = 'stopped'
        self._thread = None
        self._stopping = threading.Event()
        self._running = None        # (request id, run directory or None) while the worker runs a request
        with builds.opened(self.folder, dsn) as project:
            self.project_id = project.project_id
            self.schema = project.schema
        self.serving = serving.Supervisor(self.project_id)

    # ------------------------------------------------------------ lifecycle

    def start(self):
        """Start the worker that runs queued build requests (section 4); does nothing when it is started."""
        if self._thread is not None:
            return
        self._stopping = threading.Event()
        descriptor = self._take_worker_lock()
        self._thread = threading.Thread(target=self._work, args=(self._stopping, descriptor),
                                        name=f'tuldok-build-requests-{self.project_id[:8]}', daemon=True)
        self._thread.start()

    def close(self):
        """Stop the worker: ask a running build to stop, wait up to CLOSE_SECONDS, return. Safe to call twice.

        The request being run is marked cancel_requested and its current run's
        cancel file is written; the worker records it cancelled when the build
        ends. When the thread does not end in time it is left to finish (and
        to release the worker lock) on its own.
        """
        self.serving.close()   # every served model is stopped (spec-t6.md section 2)
        thread, self._thread = self._thread, None
        self._worker = 'stopped'
        if thread is None:
            return
        self._stopping.set()
        running = self._running
        if running is not None:
            try:
                build_requests.ask_to_stop(self.dsn, self.schema, running[0])
            except psycopg.Error:
                _LOG.exception('Could not mark build request %s to stop.', running[0])
            if running[1] is not None:
                _write_cancel_file(running[1])
        thread.join(CLOSE_SECONDS)
        self._worker = 'stopped'  # again: a lock taken while close began must not show as running

    # --------------------------------------------------------------- worker

    def _take_worker_lock(self):
        """Take the worker lock without waiting: its descriptor (worker running), or None (elsewhere).

        The descriptor belongs to the thread that runs with it; closing it
        releases the lock.
        """
        path = os.path.join(local.home(self.project_id, create=True), WORKER_LOCK)
        descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o644)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(descriptor)
            self._worker = 'elsewhere'
            return None
        self._worker = 'running'
        return descriptor

    def _work(self, stopping, descriptor):
        failure = None  # the last pass's failure, so a failure that repeats every pass is logged once
        try:
            while not stopping.is_set():
                try:
                    if descriptor is None:
                        descriptor = self._take_worker_lock()
                    if descriptor is not None:
                        self._pass(stopping)
                    failure = None
                except Exception as exc:  # the worker goes on; the next pass tries again
                    if f'{type(exc).__name__}: {exc}' != failure:
                        failure = f'{type(exc).__name__}: {exc}'
                        _LOG.exception('The build request worker of %s failed in a pass; it will keep trying.',
                                       self.folder)
                stopping.wait(POLL_SECONDS)
        finally:
            if descriptor is not None:
                os.close(descriptor)  # releases the flock

    def _pass(self, stopping):
        """One look: mark orphans failed, take the oldest queued request that may run, run it, record it."""
        if not build_requests.waiting(self.dsn, self.schema):
            return
        with self._open() as project:
            build_requests.reap_orphans(project, worker_pid=os.getpid())
            taken = None if stopping.is_set() else build_requests.take(project)
        if taken is None:
            return
        request, made = taken
        request_id = request['id']
        self._running = (request_id, None)
        ended = []

        def on_event(kind, item):
            if kind == 'end':
                ended.append(item)
                return
            self._running = (request_id, item['directory'])
            asked = build_requests.started(self.dsn, self.schema, request_id, item['run_id'])
            if asked or stopping.is_set():
                _write_cancel_file(item['directory'])

        def stop():
            return stopping.is_set() or build_requests.stop_asked(self.dsn, self.schema, request_id)

        outcome = {}
        try:
            if made.get('sweep'):   # a sweep's trials, one after another (spec-t7.md section 5)
                outcome['done'] = sweeps.execute(self.folder, made, request_id=request_id, scratch=request['scratch'],
                                                 dsn=self.dsn, expect=request['covers'], stop=stop, on_event=on_event)
            else:
                outcome['done'] = builds.execute(self.folder, made, confirm=lambda _plan: True,
                                                 scratch=request['scratch'], dsn=self.dsn, expect=request['covers'],
                                                 stop=stop, on_event=on_event)
        except store.ProjectError as exc:
            outcome['problem'] = str(exc)
        except Exception as exc:
            _LOG.exception('Build request %s failed in the worker.', request_id)
            outcome['problem'] = f'{type(exc).__name__}: {exc}'
        try:
            with builds.finishing(self.project_id, self.dsn) as project:
                build_requests.finish(project, request_id, steps=ended, **outcome)
        finally:
            self._running = None

    # ---------------------------------------------------------------- calls

    def call(self, name, arguments, actor, *, contract_version=1):
        """Run the operation name (without the project. prefix) for actor; return its JSON-plain result.

        Raises ProjectError: not-found for an unknown operation, forbidden when
        actor does not satisfy its who rule, invalid (one problem per schema
        error) for arguments that do not match, or the operation's own refusal.
        """
        operation = operations.by_name(name, contract_version=contract_version)
        if operation is None:
            raise store.ProjectError(f'There is no operation project.{name}.', 'not-found')
        if not _allowed(operation.who, actor):
            raise store.ProjectError(f'This credential may not call project.{name}.', 'forbidden')
        if name in INSIDE_READS:
            problems = _argument_problems(operation, arguments)
            if problems:
                raise store.ProjectError(f'The arguments of project.{name} do not match its schema.', 'invalid',
                                         problems=problems)
            with self._lock, self._open() as project:
                found = {key: self._product(project, arguments[key]) for key in PRODUCT_ARGUMENTS if key in arguments}
            return _plain(INSIDE_READS[name](found, dict(arguments)))
        if name in TRAINING_READS:
            problems = _argument_problems(operation, arguments)
            if problems:
                raise store.ProjectError(f'The arguments of project.{name} do not match its schema.', 'invalid',
                                         problems=problems)
            with self._lock:
                run = self._training_run(arguments['run'])
            return _plain(TRAINING_READS[name](run, dict(arguments)))
        if name in OUTSIDE_LOCK:
            try:
                problems = _argument_problems(operation, arguments)
                if problems:
                    raise store.ProjectError(f'The arguments of project.{name} do not match its schema.', 'invalid',
                                             problems=problems)
                options = dict(arguments)
                if name == 'run' and contract_version == 2:
                    options.setdefault('verify_checkpoints', False)
                if name == 'intervals' and contract_version == 2:
                    options.setdefault('unit', 'case-row')
                result = _plain(getattr(self, f'_{name}')(options, actor))
            except store.ProjectError as exc:
                if operation.mutation:
                    self._record_activity(actor, name, _target(arguments), exc.code, str(exc))
                raise
            except Exception as exc:
                if operation.mutation:
                    self._record_activity(actor, name, _target(arguments), 'error', f'{type(exc).__name__}: {exc}')
                raise
            if operation.mutation:
                target = result.get('model', '') if name == 'serve_start' else _target(arguments)
                self._record_activity(actor, name, target, 'done', _detail(name, result))
            return result
        prepared = ()
        if name == 'set_annotation':  # the records are found and read before the lock is taken to store them
            try:
                problems = _argument_problems(operation, arguments)
                if problems:
                    raise store.ProjectError(f'The arguments of project.{name} do not match its schema.', 'invalid',
                                             problems=problems)
                prepared = (self._prepare_annotations(dict(arguments)),)
            except store.ProjectError as exc:
                self._record_activity(actor, name, _target(arguments), exc.code, str(exc))
                raise
            except Exception as exc:
                self._record_activity(actor, name, _target(arguments), 'error', f'{type(exc).__name__}: {exc}')
                raise
        with self._lock:
            try:
                problems = [] if prepared else _argument_problems(operation, arguments)  # prepared: checked above
                if problems:
                    raise store.ProjectError(f'The arguments of project.{name} do not match its schema.', 'invalid',
                                             problems=problems)
                result = _plain(getattr(self, f'_{name}')(dict(arguments), actor, *prepared))
            except store.ProjectError as exc:
                if operation.mutation:
                    self._record_activity(actor, name, _target(arguments), exc.code, str(exc))
                raise
            except Exception as exc:
                if operation.mutation:
                    self._record_activity(actor, name, _target(arguments), 'error', f'{type(exc).__name__}: {exc}')
                raise
            if operation.mutation:
                target = result.get('id', '') if name == 'request_build' else _target(arguments)
                if name in ('draft_script', 'keep_matrix'):
                    target = result['target']
                self._record_activity(actor, name, target, 'done', _detail(name, result))
            return result

    def _record_activity(self, actor, name, target, outcome, detail=''):
        # Its own connection: the row is written even when the project would not open.
        with psycopg.connect(store.connection_info(self.dsn), autocommit=True) as connection:
            activity.record(connection, self.schema, actor, name, target, outcome, detail)

    def _open(self, **options):
        return builds.opened(self.folder, self.dsn, **options)

    def _summary_of(self, project, screen=None, known_view=None):
        shown = workspace.opening(project, screen, known_view=known_view) if screen else project.summary()
        return {**shown, 'worker': self._worker}

    def _status_of(self, project):
        return project.status(result_digests=self._result_digests)

    @staticmethod
    def _runs_of(project, reference=None, limit=100):
        return {'runs': builds.runs(project, reference, limit=limit)}

    @staticmethod
    def _requests_of(project, **options):
        return {'requests': build_requests.listing(project, **options)}

    @staticmethod
    def _environments_of(project):
        return {'environments': environments.listing(project)}

    # ----------------------------------------------------------------- reads

    def _summary(self, arguments, actor):
        with self._open() as project:
            result = self._summary_of(project, arguments.get('workspace'), arguments.get('known_view'))
        if 'research' in arguments:
            from . import receipt_review
            result['research'] = receipt_review.research_summary(self.folder, self.project_id, **arguments['research'])
        return result

    def _status(self, arguments, actor):
        with self._open() as project:
            return self._status_of(project)

    def _workspace_refresh(self, arguments, actor):
        """One opening for a complete refresh, or just the activity required between inspections."""
        mode = arguments['mode']
        with self._open() as project:
            reads = {'runs': self._runs_of(project), 'build_requests': self._requests_of(project)}
            activity_key = dependencies.fingerprint(_plain(reads))
            if mode == 'activity' and activity_key == arguments['known_activity']:
                return dict(inspected=False, activity_key=activity_key, reads={})

            reads['status'] = self._status_of(project)
            reads['environments'] = self._environments_of(project)
            # A reimported CSV can change a plotted value while remaining clean.
            # The status read above already computed its exact serialization.
            sources_key = dependencies.fingerprint(_plain([
                activity_key, reads['status'], reads['environments'], self._result_digests.rendered()]))
            if mode != 'sources':
                # Activity, edits or environment changes always request complete
                # views. Even a matching hint requires a fresh product inspection.
                known = arguments['known_view'] if arguments.get('known_sources') == sources_key else ''
                summary = self._summary_of(project, arguments['workspace'], known)
                if 'map' in summary:
                    reads['map'] = summary.pop('map')
                if 'definitions' in summary:
                    reads['definitions'] = {'definitions': summary.pop('definitions')}
                reads['summary'] = summary
            return dict(inspected=mode != 'sources', activity_key=activity_key, sources_key=sources_key, reads=reads)

    def _check(self, arguments, actor):
        report = check.check_folder(self.folder)
        return {'ok': report.ok, 'errors': report.count('error'), 'warnings': report.count('warning'),
                'problems': [problem.as_dict() for problem in report.problems[:CHECK_PROBLEMS]]}

    def _definitions(self, arguments, actor):
        with self._open() as project:
            return {'definitions': project.definitions(arguments.get('kind'))}

    def _definition(self, arguments, actor):
        with self._open() as project:
            return project.definition(arguments['reference'])

    def _graph(self, arguments, actor):
        with self._open() as project:
            return project.graph()

    def _results_overview(self, arguments, actor):
        with self._open() as project:
            return {'benchmarks': project.results_overview(result_digests=self._result_digests)}

    def _assess(self, arguments, actor):
        from .assessment import assess
        with self._open() as project:
            return assess(project, documents.bare_name(arguments['benchmark'], 'benchmarks'))

    def _matching_cases(self, arguments, actor):
        from . import replay
        with self._open() as project:
            return replay.matching_cases(project, **arguments)

    def _inspect_cases(self, arguments, actor):
        from . import case_inspection
        with self._open() as project:
            return case_inspection.inspect(project, **arguments)

    def _results(self, arguments, actor):
        offset, limit = arguments.get('offset', 0), arguments.get('limit', 500)
        with self._open() as project:
            name = documents.bare_name(arguments['benchmark'], 'benchmarks')
            document, stored = project.benchmark_results(
                name, subject=arguments.get('subject'), metric=arguments.get('metric'), group=arguments.get('group'))
            problem = comparing.comparison_problem(project, name)
            historical = result_rows.observation_problems(project, [name]) if problem else {}
        page = {'comparison_problem': problem, 'historical_subjects': sorted(s for _, s in historical),
                'rows': [item.as_dict() for item in stored[offset:offset + limit]], 'total': len(stored)}
        if arguments.get('include_document'):
            page['document'] = document
        return page

    def _values(self, arguments, actor):
        with self._open() as project:
            held = project.result_values(documents.bare_name(arguments['benchmark'], 'benchmarks'), arguments['subject'],
                                         metric=arguments.get('metric'), offset=arguments.get('offset', 0),
                                         limit=arguments.get('limit', 200))
        return {'rows': held['values'], 'total': held['total']}

    def _chart(self, arguments, actor):
        reference = charts.chart_reference(arguments['chart'])
        if reference is None:
            raise store.ProjectError(f'{arguments["chart"]!r} is not a chart name or a reference such as '
                                     'charts/<name>.', 'not-found', references=[arguments['chart']])
        with self._open() as project:
            data = charts.chart_data(project, reference)
        result = {'data': data}
        if arguments.get('svg'):
            result['svg'] = charts.render_svg(data, theme=arguments.get('theme', 'light'))
        return result

    def _intervals(self, arguments, actor):
        if arguments.get('unit', 'case-row') == 'case-row':
            with self._lock, self._open() as project:
                gathered = comparing.gather_intervals(project, arguments['benchmark'])
            result = comparing.intervals(gathered)
            if 'unit' not in arguments:
                return result
            # The comparison cache also serves v1 callers. Leave its value intact.
            return dict(result, unit='case-row',
                        scope='Non-null case and group rows within each subject. A case may contribute '
                              'multiple rows. Use unit=fit for variation across paired training seeds.')

        from . import study_runs, uncertainty
        selection = study_runs.SeedPairs(arguments['benchmark'], arguments['baseline_prefix'],
                                         arguments['candidate_prefix'])
        with self._lock, self._open() as project:
            study = study_runs.read(project, arguments['metric'], selection)
        return uncertainty.paired_review(study, selection, unit=arguments['unit'], group_by=arguments.get('group_by'),
                                         interval_method=arguments.get('interval_method', 'bootstrap'),
                                         detail=arguments.get('detail', 'summary'),
                                         expected_report_sha256=arguments.get('expected_report_sha256'))

    def _model_compare(self, arguments, actor):
        with self._lock, self._open() as project:
            gathered = comparing.gather_compare(project, arguments['recipes'])
        return comparing.model_compare(gathered, arguments.get('statistic', 'median'))

    def _benchmark_evidence(self, arguments, actor):
        name = documents.bare_name(arguments.pop('benchmark'), 'benchmarks')
        use_product = arguments.pop('local', False)
        with self._lock, self._open() as project:
            definition = comparing._benchmark_document(project, name)
            code_root = builds._code_root(project)
            product = benchmark_evidence.current_product(project, name, definition, arguments.get('subject')) if use_product else None
            retained = os.path.join(local.home(project.project_id), 'retained')
        return {'evidence': benchmark_evidence.read(self.folder, definition, code_root=code_root, product=product,
                                                    retained_root=retained, **arguments)}

    def _benchmark_axes(self, arguments, actor):
        with self._open() as project:
            gathered = comparing.gather_axes(project, arguments['benchmark'])
        return comparing.benchmark_axes(gathered, arguments.get('statistic', 'median'))

    def _report(self, arguments, actor):
        with self._open() as project:
            return {'html': charts.render_report(project, theme=arguments.get('theme', 'light'),
                                                 result_digests=self._result_digests)}

    def _plan(self, arguments, actor):
        with self._open() as project:
            return plan.review(project, arguments['targets'], every=arguments.get('every', False),
                               eligible=arguments.get('eligible', False), recover=arguments.get('recover', False),
                               working_files=arguments.get('scratch', False),
                               continuation=arguments.get('continuation'),
                               targets_only=arguments.get('targets_only', False))

    def _evidence(self, arguments, actor):
        from . import replay
        with self._open() as project:
            return replay.evidence(project, arguments['validation'], arguments.get('final', []),
                                   trials=arguments.get('trials', ()), count_above=arguments.get('count_above', ()))

    def _handoff(self, arguments, actor):
        from . import replay
        with self._open() as project:
            return replay.handoff(project, arguments.get('validation'), arguments.get('final', []),
                                  arguments.get('variables', []), study=arguments.get('study'),
                                  note=arguments.get('note'), review=arguments.get('review'),
                                  trials=arguments.get('trials', ()), count_above=arguments.get('count_above', ()))

    def _case_note(self, arguments, actor):
        from . import case_notes
        with self._open() as project:
            return case_notes.draft(project, arguments)

    def _case_followup(self, arguments, actor):
        from . import case_notes
        if 'from_study' in arguments:
            from . import receipt_review
            return receipt_review.followup_from_study(self.folder, self.project_id, **arguments)
        if 'comparison' in arguments:
            with self._lock, self._open() as project:
                return case_notes.followup(self.project_id, project=project, **arguments)
        return case_notes.followup(self.project_id, **arguments)

    def _case_link(self, arguments, actor):
        from . import case_notes
        with self._open() as project:
            return case_notes.link(project, **arguments)

    def _experiment_notes(self, arguments, actor):
        from . import receipt_review
        return receipt_review.experiment_notes(self.folder, self.project_id)

    def _saved_case(self, arguments, actor):
        from . import case_notes
        expected = arguments.get('check')
        if expected is None:
            if arguments.get('include_handoff') and not _allowed('owner', actor):
                raise store.ProjectError('Reading the Git root handoff requires the owner.', 'forbidden')
            from . import receipt_review
            return receipt_review.discover(self.folder, self.project_id, **arguments)
        with self._lock:
            found = case_notes.read_saved(self.folder, arguments.get('note'), required=True)
            with self._open() as project:
                compact = arguments.get('receipt_only', False)
                digest = arguments.get('expected_report_sha256')
                options = {k: v for k, v in arguments.items()
                           if k not in ('note', 'check', 'receipt_only', 'expected_report_sha256')}
                result = case_notes.saved_record(self.project_id, **found, project=project, expected=expected,
                                                 study_required=compact or digest is not None, **options)
        if compact or digest is not None:
            response = case_notes.study_receipt(_plain(result), digest)
            if compact:
                from .study_findings import findings
                receipt = response['receipt']
                receipt['findings'] = findings(receipt)
            return response
        return result

    def _open_case_note(self, arguments, actor):
        from . import case_notes
        with self._open() as project:
            return case_notes.open_note(project, arguments['receipt'])

    def _draft_benchmark_variant(self, arguments, actor):
        from . import variants
        with self._open() as project:
            return variants.preview(project, **arguments)

    def _keep_benchmark_variant(self, arguments, actor):
        from . import variants
        edits = dict(arguments)
        review = edits.pop('review')
        with self._open() as project:
            return variants.stage(project, variants.propose(project, **edits), review)

    def _draft_case_variant(self, arguments, actor):
        from . import case_variants
        with self._open() as project:
            return case_variants.draft(project, **arguments)

    def _keep_case_variant(self, arguments, actor):
        from . import case_variants
        with self._open() as project:
            return case_variants.keep(project, **arguments)

    def _check_trials(self, arguments, actor):
        from . import replay
        with self._open() as project:
            return replay.check_trials(project, **arguments)

    def _resume(self, arguments, actor):
        from . import replay
        with self._open() as project:
            return replay.resume(project, **arguments)

    def _estimates(self, arguments, actor):
        with self._open() as project:
            return {'estimates': builds.stored_estimates(project)}

    def _environments(self, arguments, actor):
        with self._open() as project:
            return self._environments_of(project)

    def _environment(self, arguments, actor):
        with self._open() as project:
            return environments.show(project, arguments['reference'])

    def _decision_review(self, arguments, actor):
        from . import decision_review
        with self._open() as project:
            try:
                return decision_review.read_project(project, **arguments)
            except decision_review.Refused as error:
                raise store.ProjectError("Decision review unavailable. Re-read the exact target.", error.code) from None

    def _decision_proposal_plan(self, arguments, actor):
        from . import decision_proposal, local_inputs

        def current_head(directory):
            return snapshot.ProjectDocuments(directory)

        try:
            head = current_head(self.folder)
            revision = head.commit
            checked = decision_proposal.reopen(self.folder, arguments['name'] + '.json',
                                               revision=arguments['revision'], compare_to=revision,
                                               expected_project=self.project_id)
            prepared = checked.get('prepared_target')
            if not prepared:
                raise store.ProjectError('This proposal does not name an exact target to preview.', 'missing-target')
            if prepared['state'] != 'ready-for-preview':
                raise store.ProjectError('The proposal inputs could not be rechecked unchanged at the current commit.',
                                         prepared['reason'] or 'stale')
            target = prepared['reference']
            proposal = checked['proposal']
            definition = proposal['target']['definition']
            if (prepared['revision'] != revision or prepared['definition_blob'] != definition['blob']
                    or prepared['definition_sha256'] != definition['sha256']
                    or target != proposal['target']['reference']):
                raise store.ProjectError('Proposal target identity changed. Reopen the proposal.', 'stale')
            # Recheck the same selected files before and after planning; do not let the live guard drift from reopen.
            paths = sorted({pin['repository_path'] for _, pin, _ in decision_proposal._pins(proposal)}
                           | {head._local(folder.PROJECT_FILE)})
            project_path = os.path.normpath(os.path.join(head.top, head.prefix))
            manifests = head.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT}, {})
            if manifests is None:
                raise store.ProjectError('The current commit lacks a regular project manifest.', 'missing-project')
            manifest = documents.decode(next(manifests))
            if (project_path != self.folder or manifest.get('id') != self.project_id
                    or proposal['project']['path'] != (head.prefix or '.')):
                raise store.ProjectError('The committed project location or identity changed.', 'stale')
            declared = manifest.get('code_root', '.')
            # Preserve path components until any preceding links have been resolved in the commit.
            # A fresh plan can lack prior products and never need Inspection.proposal's route check.
            route = os.path.join(project_path, declared)
            tree = snapshot.CommitFiles(head.top, revision, None)
            committed_source = tree.realpath(route)
            if not tree.isdir(committed_source):
                raise store.ProjectError('The committed code root is not a directory.', 'invalid-code-root')
            source_prefix = os.path.relpath(committed_source, head.top)
            source_prefix = '' if source_prefix == '.' else source_prefix

            def verify_checkout(directory, prefix):
                checkout = current_head(directory)
                if (checkout.top, checkout.commit, checkout.prefix) != (head.top, revision, prefix):
                    raise store.ProjectError('The project commit or source repository changed.', 'stale')
                if snapshot._changed_tracked(head.top, paths):
                    raise store.ProjectError('Selected proposal files have uncommitted edits.', 'dirty')

            def verify_source(project=None):
                if os.path.realpath(route) != committed_source:
                    raise store.ProjectError('The current code route differs from the committed route.', 'dirty')
                if project is not None:
                    state = project._state()
                    if (project.project_id != self.project_id or not state or state['folder'] != project_path
                            or state['project'] != manifest or state['code_root'] != declared
                            or builds._code_root(project, state=state) != committed_source):
                        raise store.ProjectError('The configured project binding changed.', 'stale')
                verify_checkout(committed_source, source_prefix)

            verify_checkout(self.folder, head.prefix)
            verify_source()
            with self._open() as project:
                # Use the same routed code root and stored estimates as the ordinary plan. No estimator is run.
                verify_source(project)
                made = plan.review(project, [target], targets_only=True)
                covered = made.review
                hashes = covered['definitions']
                if (covered['commit'] != revision or hashes.get(target) != definition['sha256']
                        or made['targets'] != [target] or covered['targets'] != [target] or covered['scratch']
                        or any(step['reference'] != target for step in covered['steps'])):
                    raise store.ProjectError('The plan no longer matches the one pinned proposal target.', 'stale')
                # The planner may read stored definitions; bind their exact text and the manifest to this commit.
                builds.Inspection(project).verify_definitions(revision, hashes)
                verify_source(project)
                verify_checkout(self.folder, head.prefix)
        except AdditionalBuildsRequired as error:
            raise store.ProjectError('This target needs additional builds. Review a wider ordinary plan separately '
                                     'before deciding whether to request work.', error.code) from None
        except (decision_proposal.Refused, snapshot.SnapshotError, store.ProjectError) as error:
            # Existing store/planner errors can carry machine-local paths and problem details.
            raise store.ProjectError('Proposal plan unavailable. Check the committed proposal and current project.',
                                     error.code) from None
        except (OSError, documents.DocumentError):
            raise store.ProjectError('Proposal plan unavailable. Read the committed project and try again.',
                                     'unavailable') from None
        # Keep this distinct from the execution-capable plan envelope: no review token, argv, environment or paths.
        counts = {action: made['counts'][action] for action in ('build', 'set-up', 'blocked', 'ready', 'built')}
        costs = {name: made[name] for name in ('gpu_steps', 'disk_gb', 'disk_unknown', 'wall_hours', 'wall_unknown',
                                                'estimated_disk_gb', 'estimated_disk_steps', 'estimated_wall_hours',
                                                'estimated_wall_steps')}
        steps = []
        for step in made['steps'][:100]:
            row = {'reference': step['reference'], 'action': step['action']}
            if step['action'] == 'built':
                row.update(reused_run=covered['products'].get(step['reference']),
                           exploratory=bool(step.get('scratch') or step.get('adopted')))
            steps.append(row)
        blocked = not made['buildable'] or bool(counts['blocked'] or counts['set-up'] or made.get('request_problem'))
        notice = ('Planning information only. No work was requested or approved. Declared limits and stored '
                  'estimates are shown separately; unknown costs are not zero and reuse does not prove science.')
        if made.get('request_problem') and any(local_inputs.needed(made.input_bindings)):
            notice += (' Review this target’s pinned private input in a private local Tuldok profile on the '
                       'authorized machine. This preview does not verify the input contents. Keep paths local '
                       'and approve any execution separately.')
        return {'format': 'tuldok_decision_proposal_plan_v1', 'target': target,
                'proposal_source': checked['proposal_source'], 'planning_revision': revision,
                'state': 'blocked' if blocked else 'ready', 'counts': counts, 'costs': costs, 'steps': steps,
                'steps_omitted': max(0, len(made['steps']) - len(steps)), 'notice': notice}

    def _decision_proposal_index(self, arguments, actor):
        from . import decision_proposal, decision_proposal_index
        try:
            head = snapshot.ProjectDocuments(self.folder)
            index = decision_proposal_index.list_proposals(self.folder, revision=head.commit,
                                                           expected_project=self.project_id)
            if (os.path.normpath(os.path.join(head.top, head.prefix)) != self.folder
                    or index['project'] != {'id': self.project_id, 'path': head.prefix or '.'}
                    or index['revision'] != head.commit):
                raise store.ProjectError('The committed project location changed.', 'stale')
            current = snapshot.ProjectDocuments(self.folder)
            if (current.top, current.prefix, current.commit) != (head.top, head.prefix, head.commit):
                raise store.ProjectError('The project changed during discovery. Find committed proposals again.', 'stale')
            return index
        except (decision_proposal.Refused, snapshot.SnapshotError) as error:
            raise store.ProjectError('Proposal discovery unavailable. Check the current committed project.',
                                     error.code) from None
        except OSError:
            raise store.ProjectError('Proposal discovery unavailable. Check the current committed project.',
                                     'unavailable') from None

    def _decision_review_proposal(self, arguments, actor):
        from . import decision_proposal
        try:
            return decision_proposal.reopen(self.folder, arguments['name'] + '.json',
                                            revision=arguments['revision'],
                                            compare_to=arguments.get('compare_to'),
                                            expected_project=self.project_id)
        except decision_proposal.Refused as error:
            raise store.ProjectError('Decision proposal unavailable. Check its name and committed revision.',
                                     error.code) from None

    def _runs(self, arguments, actor):
        with self._open() as project:
            return self._runs_of(project, **arguments)

    def _run(self, arguments, actor):
        with self._lock, self._open() as project:
            row = builds.run_details(project, arguments['run'])
        if 'verify_checkpoints' in arguments:
            from . import continuation
            row['checkpoint_check'] = continuation.verify_checkpoints(row) if arguments['verify_checkpoints'] else None
        row.update(step_outputs.choices(row['reference'], row['product']))
        env = row.pop('env') or {}
        row['env_names'] = sorted(env)  # the values may be secrets: they are never sent
        return row

    @staticmethod
    def _matrix_design(arguments):
        try:
            raw = arguments['design_text'].encode('utf-8')
            if len(raw) > folder.DEFINITION_LIMIT:
                raise ValueError
            return documents.decode(raw, preserve_numbers=True)
        except (ValueError, RecursionError) as error:
            raise store.ProjectError('Select a UTF-8 matrix design up to 1 MiB with unique JSON keys.', 'invalid') from error

    def _preview_matrix(self, arguments, actor):
        from . import matrix
        design = self._matrix_design(arguments)
        with self._open() as project:
            preview = matrix.run(project, design, finalist=arguments.get('finalist'))
        result = dict(format='tuldok_matrix_draft_v1', recipe=design['recipe'], evaluator=design[preview['stage']],
                      setting_paths={arm['name']: list(arm['settings']) for arm in design['arms']})
        for key in operations.by_name('preview_matrix').result:
            if key not in result:
                result[key] = preview[key]
        if 'validation' in preview:
            result['validation_runs'] = preview['validation']['runs']
        return result

    def _keep_matrix(self, arguments, actor):
        from . import matrix
        design = self._matrix_design(arguments)
        with self._open() as project:
            staged = matrix.run(project, design, finalist=arguments.get('finalist'),
                                save=arguments['review'], stage_only=True)
        return dict(target=staged['target'], definitions=staged['definitions'], unsaved=True)

    def _matrix_report(self, arguments, actor):
        from . import matrix
        design = self._matrix_design(arguments)
        with self._open() as project:
            report = matrix.run(project, design, report=True, finalist=arguments.get('finalist'),
                                expected_target='benchmarks/' + arguments['benchmark'])
        result = {key: report[key] for key in operations.by_name('matrix_report').result if key != 'format'}
        result['format'] = 'tuldok_matrix_panel_v1'
        if 'followup' in report:
            result['followup'] = report['followup']
        if report['stage'] == 'validation' and 'final' in design:
            result['has_final'] = True
        if 'selection' in report:
            result['selection'] = report['selection']
        return result

    def _training_budget(self, arguments, actor):
        if 'flops' in arguments:
            arguments['flops'] = int(arguments['flops'])
        with self._open() as project:
            return work_budget.compare(project, **arguments)

    def _progress(self, arguments, actor):
        with self._open() as project:
            row = builds.run_details(project, arguments['run'])
        ended = row['state'] not in builds.ACTIVE
        result = {'run': builds.run_summary(row), 'event': launcher.progress(row['directory'])['event'],
                  'ended': ended}
        if not ended:
            result['run']['free_bytes'] = local.free_bytes(local.home(self.project_id))
            if stop := checkpoint_stop.status(row):
                result['run']['checkpoint_stop'] = stop
        for name in launcher.LOGS:
            # Offset 0 reads the last part of the log: read_log skips what is more than one tail back.
            result[name] = builds.read_log(row['directory'], name, arguments.get(f'{name}_offset', 0), final=ended)
        return result

    def _products(self, arguments, actor):
        with self._open() as project:
            products = builds.products(project, arguments.get('reference'))
        for product in products:
            product.update(step_outputs.choices(product['reference'], product))
        return {'products': products}

    def _build_requests(self, arguments, actor):
        with self._open() as project:
            return self._requests_of(project, **arguments)

    def _build_request(self, arguments, actor):
        experiment = arguments.get('include_experiment', False)
        if experiment and not _allowed('owner', actor):
            raise store.ProjectError('Only the owner can inspect committed request code.', 'forbidden')
        with self._open() as project:
            if project.project_id != self.project_id:
                raise store.ProjectError('The project changed. Reopen it before reading this request.', 'conflict')
            return build_requests.show(project, arguments['request'], preview=arguments.get('preview', False),
                                       include_experiment=experiment)

    def _build_request_status(self, arguments, actor):
        return build_requests.status(self.project_id, arguments['request'], dsn=self.dsn)

    def _wait_build(self, arguments, actor):
        build_requests.wait(self.dsn, self.schema, arguments['request'], arguments['seconds'])
        with self._lock:
            shown = self._build_request(arguments, actor)
        return {**shown, 'ended': build_requests.ended(shown['state'])}

    def _activity(self, arguments, actor):
        with self._open() as project:
            return activity.items(project._connection, project.schema, arguments.get('offset', 0),
                                  arguments.get('limit', 100))

    def _map(self, arguments, actor):
        with self._open() as project:
            return workspace.project_map(project)

    def _note(self, arguments, actor):
        return workspace.read_note(self.folder, arguments['path'])  # from disk; the project is not opened

    def _sweeps(self, arguments, actor):
        with self._open() as project:
            return sweeps.listing(project)

    def _sweep(self, arguments, actor):
        with self._open() as project:
            return sweeps.show(project, arguments['sweep'], arguments.get('run'))

    def _recipe_results(self, arguments, actor):
        recipe = 'recipes/' + documents.bare_name(arguments['recipe'], 'recipes')
        with self._open() as project:
            return workspace.recipe_results(project, recipe, arguments.get('group'),
                                            include_titles=arguments.get('include_titles', False))

    def _draft_branch(self, arguments, actor):
        recipe = 'recipes/' + documents.bare_name(arguments['recipe'], 'recipes')
        with self._open() as project:
            return workspace.draft_branch(project, recipe, arguments['title'], name=arguments.get('name'),
                                          change=arguments.get('change'), description=arguments.get('description'))

    # ------------------------------------------------------ inside a product

    def _output_figure(self, arguments, actor):
        from . import figures
        with self._lock, self._open() as project:
            selected = step_outputs.sources(project, arguments, 'svg')
        (source, data), = step_outputs.read(selected, bytes)
        if 'sha256' in arguments and arguments['sha256'] != source['file_sha256']:
            raise store.ProjectError('This figure differs from the selected output. Check the comparison again.', 'stale')
        return dict(source=source, **figures.preview(data))

    def _output_table(self, arguments, actor):
        with self._lock, self._open() as project:
            if arguments.get('review'):
                from . import case_notes
                return case_notes.review_table(project, arguments)
            sources = step_outputs.sources(project, arguments, 'csv')
        return output_tables.inspect(sources, arguments)

    @staticmethod
    def _product(project, run):
        record = builds.inspection_product(project, run)
        reference = record['reference']
        view = None
        if reference.startswith('datasets/'):
            row = project._execute('SELECT document FROM {schema}.definitions WHERE directory = %s AND name = %s '
                                   'AND NOT removed', ('datasets', reference.split('/', 1)[1])).fetchone()
            view = row[0].get('view') if row and isinstance(row[0], dict) else None
        return inside.Product(record['id'], record['directory'], view, record['outputs'])

    def _embeddings(self, arguments, actor):
        """A dataset's embeddings sets (spec-t5.md section 3): the products are found under the lock, read after."""
        reference = arguments['dataset']
        reference = reference if reference.startswith('datasets/') else f'datasets/{reference}'
        with self._lock:
            with self._open() as project:
                if project._execute('SELECT 1 FROM {schema}.definitions WHERE directory = %s AND name = %s AND '
                                    'NOT removed', ('datasets', reference.split('/', 1)[1])).fetchone() is None:
                    raise store.ProjectError(f'There is no dataset {reference}.', 'not-found')
                holders = [reference]
                for name, document in project._execute(
                        'SELECT name, document FROM {schema}.definitions WHERE directory = %s AND NOT removed '
                        'ORDER BY name', ('datasets',)).fetchall():
                    run = document.get('run') if isinstance(document, dict) else None
                    inputs = run.get('inputs') if isinstance(run, dict) else None
                    if isinstance(inputs, dict) and reference in inputs.values() and f'datasets/{name}' != reference:
                        holders.append(f'datasets/{name}')
                current = builds.status(project, focus=holders)
                found = [(holder, product) for holder in holders for product in builds.products(project, holder)
                         if product['run_id']]
                recorded = {row[0]: row[1] or {} for row in project._execute(
                    'SELECT id, inputs FROM {schema}.runs WHERE id = ANY(%s)',
                    ([product['run_id'] for _, product in found],)).fetchall()}
        own = [product['run_id'] for holder, product in found if holder == reference]
        sets = []
        for holder, product in found:
            try:
                listed = embeddings.sets(inside.Product(product['run_id'], product['directory']))
            except store.ProjectError:
                continue
            for item in listed:
                entry = {'run': product['run_id'], 'holder': holder, 'name': item['name'], 'rows': None,
                         'dimensions': None, 'model': None, 'prefix': None, 'source': None, 'records_run': None,
                         'current': False, 'projection': None, 'notes': [], 'problem': item['problem']}
                if item['index'] is not None:
                    entry.update(embeddings.described(item['index']))
                    source = entry['source']
                    named = source['dataset'] or holder
                    if named != reference:
                        continue
                    if source['run']:
                        entry['records_run'] = source['run']
                    elif named == holder:
                        entry['records_run'] = product['run_id']
                    else:
                        used = [value.get('run_id') for value in recorded.get(product['run_id'], {}).values()
                                if isinstance(value, dict) and value.get('reference') == reference]
                        entry['records_run'] = used[0] if used else None
                        if not used:
                            entry['problem'] = (f'The run {product["run_id"][:12]} that holds it recorded no input '
                                                f'{reference}, so its records cannot be found.')
                    entry['current'] = (entry['records_run'] in own and
                                        current.get(holder, {}).get('state') == 'built')
                elif holder != reference:
                    continue
                sets.append(entry)
        return {'dataset': reference, 'run': own[0] if own else None, 'sets': sets}

    def _training_run(self, run):
        """The training.Run of a run in any state, read with the project open for a moment (spec-t1.md)."""
        with self._open() as project:
            run_id = builds.find_run(project, run)
            state, directory = project._execute('SELECT state, directory FROM {schema}.runs WHERE id = %s',
                                                (run_id,)).fetchone()
        return training.Run(run_id, state, os.path.join(directory, builds.OUTPUT) if directory else None)

    def product_file(self, run, address, range_header=None):
        """The inside.FileResponse of GET /api/project/file; the caller has checked the right to inspect.

        A file under training/ is served for a run in any state that has an output directory (a running run's
        samples, spec-t1.md section 4); any other file only for a finished run's product.
        """
        with self._lock:
            if isinstance(address, str) and address.startswith(training.DIRECTORY + '/') and '!' not in address:
                product = self._training_run(run).product()
            else:
                with self._open() as project:
                    product = self._product(project, run)
        return inside.file_response(product, address, range_header)

    # ---------------------------------------------------------- annotations

    def _located(self, project, document):
        """(run id, output directory, the dataset's view) of the current product of a task's dataset, or None."""
        dataset = document.get('dataset') if isinstance(document, dict) else None
        if not isinstance(dataset, str):
            return None
        row = project._execute('''SELECT p.run_id, r.state, r.directory FROM {schema}.products p
                                  JOIN {schema}.runs r ON r.id = p.run_id
                                  WHERE p.reference = %s AND p.subject = '' AND p.current''', (dataset,)).fetchone()
        if row is None or row[1] not in ('succeeded', builds.ADOPTED) or not row[2]:
            return None
        parsed = documents.parse_reference(dataset)
        held = project._execute('SELECT document FROM {schema}.definitions WHERE directory = %s AND name = %s '
                                'AND NOT removed', parsed).fetchone() if parsed else None
        view = held[0].get('view') if held and isinstance(held[0], dict) else None
        return row[0], os.path.join(row[2], builds.OUTPUT), view

    @staticmethod
    def _product_of(located):
        """(inside.Product, its record index) of what _located found, or (None, None) when there is none."""
        if located is None:
            return None, None
        try:
            product = inside.Product(*located)
        except store.ProjectError:
            return None, None  # its output directory is gone
        return product, annotation_records.index(product)

    def _gather(self, project, name, document):
        """What the database holds of one task for its counts and its records: read under the lock."""
        connection, schema = project._connection, project.schema
        annotation_rows.recheck(connection, schema, name, document)
        located = self._located(project, document)
        return {'name': name, 'document': document, 'located': located,
                'held': annotation_rows.held_rows(connection, schema, name),
                'unsaved': annotation_rows.unsaved_counts(connection, schema).get(name, 0),
                'kept': annotation_rows.cached_hashes(connection, schema, located[0]) if located else {}}

    @staticmethod
    def _judge(gathered):
        """Read the task's product outside the lock: its index, the hashes of the annotated records, what is stale."""
        product, index = Service._product_of(gathered['located'])
        held = gathered['held']
        hashes, computed, stale = {}, {}, set()
        if index is not None:
            hashes, computed = annotation_records.current_hashes(product, index, held, gathered['kept'])
            stale = {record for record, (sha, *_rest) in held.items()
                     if annotation_records.is_stale(record, sha, index, hashes)}
        counts = dict.fromkeys(operations.ANNOTATION_COUNTS, 0)
        for _sha, state, valid, _unsaved in held.values():
            counts[state] += 1
            counts['invalid'] += not valid
        counts['stale'] = len(stale)
        if index is not None:
            counts['unannotated'] = len(index.records) - sum(1 for record in held if record in index.by_id)
        return {**gathered, 'product': product, 'index': index, 'hashes': hashes, 'computed': computed,
                'stale': stale, 'counts': counts}

    def _keep_hashes(self, judged):
        """Keep the hashes computed outside the lock, per run and record."""
        if judged['computed']:
            with self._lock, self._open() as project:
                annotation_rows.keep_hashes(project._connection, project.schema, judged['located'][0],
                                            judged['computed'])

    def _annotation_tasks(self, arguments, actor):
        with self._lock, self._open() as project:
            gathered = [self._gather(project, name, document) for name, document in project.annotation_tasks().items()]
        tasks = []
        for item in gathered:
            judged = self._judge(item)
            self._keep_hashes(judged)
            document, index = judged['document'], judged['index']
            tasks.append({'task': annotation_rows.reference(judged['name']), 'title': document.get('title'),
                          'dataset': document.get('dataset'), 'type': document.get('task'),
                          'vocabulary': document.get('vocabulary') or [],
                          'run': judged['located'][0] if index is not None else None,
                          'records': len(index.records) if index is not None else None,
                          'counts': judged['counts'], 'unsaved': judged['unsaved']})
        return {'tasks': tasks}

    def _annotated_records(self, arguments, actor):
        with self._lock, self._open() as project:
            name, document = project.annotation_task(arguments['task'])
            gathered = self._gather(project, name, document)
        judged = self._judge(gathered)
        held, index, stale = judged['held'], judged['index'], judged['stale']
        wanted, kind = arguments.get('state'), arguments.get('kind')
        listed = [record for record in (index.records if index is not None else [])
                  if kind is None or record['kind'] == kind]
        gone = [] if kind is not None else sorted(
            (record for record in held if index is None or record not in index.by_id), key=annotations.sort_key)

        def chosen(record_id):
            if wanted is None:
                return True
            if wanted == 'unannotated':
                return record_id not in held
            if record_id not in held:
                return False
            if wanted == 'stale':
                return record_id in stale
            if wanted == 'invalid':
                return not held[record_id][2]
            return held[record_id][1] == wanted

        ids = [(record['id'], record) for record in listed if chosen(record['id'])]
        ids += [(record_id, None) for record_id in gone if wanted != 'unannotated' and chosen(record_id)]
        offset, limit = arguments.get('offset', 0), arguments.get('limit', 50)
        page = ids[offset:offset + limit]
        with self._lock, self._open() as project:
            if judged['computed']:
                annotation_rows.keep_hashes(project._connection, project.schema, judged['located'][0],
                                            judged['computed'])
            found = annotation_rows.rows(project._connection, project.schema, name, [record_id for record_id, _ in page])
        records = []
        for record_id, record in page:
            shown = (annotation_records.shown(judged['product'], record) if record is not None
                     else {'id': record_id, 'kind': None, 'path': None, 'split': None, 'rights': None,
                           'origin': None, 'meta': None, 'sha256': None, 'bytes': None})
            shown['in_product'] = record is not None
            current, _saved, unsaved = found.get(record_id, (None, None, False))
            shown['annotation'] = None if current is None else {
                'state': current['state'], 'value': current['value'], 'note': current.get('note'),
                'by': current['by'], 'at': current['at'],
                'stale': record_id in stale if index is not None else None, 'unsaved': unsaved}
            records.append(shown)
        return {'task': annotation_rows.reference(name), 'run': judged['located'][0] if index is not None else None,
                'records': records, 'total': len(ids), 'counts': judged['counts']}

    def _annotation(self, arguments, actor):
        record_id = arguments['record']
        with self._lock, self._open() as project:
            name, document = project.annotation_task(arguments['task'])
            located = self._located(project, document)
            kept = (annotation_rows.cached_hashes(project._connection, project.schema, located[0], [record_id])
                    if located else {})
            current, saved, unsaved = annotation_rows.rows(project._connection, project.schema, name,
                                                           [record_id]).get(record_id, (None, None, False))
        product, index = self._product_of(located)
        sha256, stale = None, None
        if index is not None:
            hashes, computed = annotation_records.current_hashes(product, index, [record_id], kept)
            sha256 = hashes.get(record_id)
            if current is not None:
                stale = annotation_records.is_stale(record_id, current['sha256'], index, hashes)
            self._keep_hashes({'computed': computed, 'located': located})
        return {'task': annotation_rows.reference(name), 'record': record_id, 'annotation': current,
                'saved': None if saved is None else json.loads(saved), 'unsaved': unsaved, 'stale': stale,
                'sha256': sha256}

    def _prepare_annotations(self, arguments):
        """Find the task and its product under the lock, then read the records the items set outside it.

        Returns what _set_annotation needs: the task as it was, the run, and
        for each record set, its facts and hash (None when the product does not
        have it), and the hashes computed here.
        """
        setting = [item['record'] for item in arguments['items'] if not item.get('remove')]
        with self._lock, self._open() as project:
            name, document = project.annotation_task(arguments['task'])
            located = self._located(project, document)
            kept = (annotation_rows.cached_hashes(project._connection, project.schema, located[0], setting)
                    if located and setting else {})
        known, computed = {}, {}
        if setting:
            product, index = self._product_of(located)
            if index is None:
                raise store.ProjectError(f'{document.get("dataset")} has no product to annotate; build it first.',
                                         'not-found', references=[document.get('dataset')])
            hashes, computed = annotation_records.current_hashes(product, index, setting, kept)
            for record_id in setting:
                position = index.by_id.get(record_id)
                if position is not None:
                    known[record_id] = (annotation_records.facts(product, index.records[position],
                                                                 document.get('task')), hashes.get(record_id))
        return {'name': name, 'document': document, 'run': located[0] if located else None, 'known': known,
                'computed': computed}

    def _set_annotation(self, arguments, actor, prepared):
        with self._open() as project:
            name, document = project.annotation_task(arguments['task'])
            located = self._located(project, document)
            if (annotation_rows.fingerprint(document) != annotation_rows.fingerprint(prepared['document'])
                    or document.get('dataset') != prepared['document'].get('dataset')
                    or (located[0] if located else None) != prepared['run']):
                raise store.ProjectError(f'{annotation_rows.reference(name)} or the product of its dataset changed '
                                         'while the annotations were being checked; try again.', 'busy',
                                         references=[annotation_rows.reference(name)])
            if prepared['computed']:
                annotation_rows.keep_hashes(project._connection, project.schema, prepared['run'],
                                            prepared['computed'])
            rows, removals, problems = annotation_records.check_items(
                document, arguments['items'], prepared['known'], by=annotation_records.by_of(actor), at=_now(),
                origin=arguments.get('from'))
            if problems:
                raise store.ProjectError(f'{len(problems)} of the items cannot be kept; nothing was changed.',
                                         'invalid', problems=[Problem('error', annotation_rows.path(name), pointer,
                                                                      message) for pointer, message in problems],
                                         references=[annotation_rows.reference(name)])
            done, removed, unsaved = project.set_annotations(name, rows, removals, document)
        return {'task': annotation_rows.reference(name), 'set': done, 'removed': removed, 'unsaved': unsaved}

    def _revert_annotations(self, arguments, actor):
        with self._open() as project:
            name, document = project.annotation_task(arguments['task'])
            reverted = project.revert_annotations(name, arguments.get('records'), document)
        return {'task': annotation_rows.reference(name), 'reverted': reverted}

    # ------------------------------------------------------- the endpoint

    @staticmethod
    def _embedder_setting():
        try:
            return local.embedder_settings()
        except local.SettingsError as exc:
            raise store.ProjectError(str(exc), 'invalid') from None

    def _endpoint(self, arguments, actor):
        return pumas.observe(local.pumas_endpoint(), self._embedder_setting())

    def _set_embedder(self, arguments, actor):
        """Keep the machine's embedder once the endpoint serves it with an embedding capability (spec-t5.md
        section 2); a null model is EmbeddingGemma 2, which needs no check."""
        model, profile, prefix = arguments['model'], arguments.get('profile'), arguments.get('prefix')
        if model is None and profile is not None:
            raise store.ProjectError('A profile goes with a model; name the model too, or clear both.', 'invalid')
        if model is not None:
            address = local.pumas_endpoint()
            if address is None:
                raise store.ProjectError(pumas.NO_ENDPOINT, 'unavailable')
            try:
                pumas.choose_embedder(pumas.served(address), model, profile)
            except pumas.PumasError as exc:
                raise store.ProjectError(str(exc), exc.code) from None
        local.set_embedder(model, profile, prefix)
        return self._endpoint({}, actor)['embedder']

    def _set_endpoint(self, arguments, actor):
        """Ask the address once what it serves and keep it when it answered; null clears the setting."""
        if arguments['address'] is None:
            local.set_pumas_endpoint(None)
            return pumas.observe(None, self._embedder_setting())
        try:
            address = pumas.normalize(arguments['address'])
        except pumas.PumasError as exc:
            raise store.ProjectError(str(exc), exc.code) from None
        seen = pumas.observe(address, self._embedder_setting())
        if not seen['answered']:
            raise store.ProjectError(f'The Pumas endpoint at {address} did not answer, so it was not set: '
                                     f'{seen["problem"]}', 'unavailable')
        local.set_pumas_endpoint(address)
        return seen

    def _find_endpoints(self, arguments, actor):
        try:
            return pumas.find()
        except pumas.PumasError as exc:
            raise store.ProjectError(str(exc), exc.code) from None

    def _task_product(self, task):
        """(name, document, inside.Product or None, its record index or None) of a task: found under the lock."""
        with self._lock, self._open() as project:
            name, document = project.annotation_task(task)
            located = self._located(project, document)
        product, index = self._product_of(located)
        return name, document, product, index

    def _suggestion_models(self, arguments, actor):
        name, document, _product, index = self._task_product(arguments['task'])
        task = document.get('task')
        kinds = sorted({record['kind'] for record in index.records} if index is not None else ())
        kinds = [kind for kind in kinds if annotations.allows_kind(task, kind)]
        result = {'task': annotation_rows.reference(name), 'type': task, 'address': local.pumas_endpoint(),
                  'kinds': {kind: [] for kind in kinds}, 'problem': None}
        if result['address'] is None:
            result['problem'] = pumas.NO_ENDPOINT
            return result
        try:
            listing = pumas.served(result['address'])
        except pumas.PumasError as exc:
            result['problem'] = str(exc)
            return result
        for kind in kinds:
            for entry in listing['models']:
                found = pumas.routes(entry, task, kind)
                if found:
                    result['kinds'][kind].append({'model': entry['model'], 'profile': entry['profile'],
                                                  'capability': found[0]['capability']})
        return result

    def _suggest_annotation(self, arguments, actor):
        """A value of the task for one record, asked of a served model; nothing is stored (spec-d5.md section 4)."""
        record_id = arguments['record']
        name, document, product, index = self._task_product(arguments['task'])
        reference = annotation_rows.reference(name)
        task, vocabulary = document.get('task'), document.get('vocabulary') or []
        if index is None:
            raise store.ProjectError(f'{document.get("dataset")} has no product to annotate; build it first.',
                                     'not-found', references=[document.get('dataset')])
        position = index.by_id.get(record_id)
        if position is None:
            raise store.ProjectError(f'The record {record_id!r} is not in the product of {document.get("dataset")}.',
                                     'not-found', references=[reference])
        record = index.records[position]
        if not annotations.allows_kind(task, record['kind']):
            raise store.ProjectError(f'A {task} task does not annotate records of kind {record["kind"]!r}.', 'invalid',
                                     references=[reference])
        address = local.pumas_endpoint()
        if address is None:
            raise store.ProjectError(pumas.NO_ENDPOINT, 'unavailable')
        facts = annotation_records.facts(product, record, task)

        def check(value):
            errors, unknown = annotations.value_problems(task, vocabulary, 'draft', value, kind=record['kind'],
                                                         size=facts['size'], length=facts['length'],
                                                         duration=facts['duration'])
            return errors + [f'The term {term!r} is not in the vocabulary of the task.' for term in unknown]

        try:
            listing = pumas.served(address)
            entry = pumas.choose(listing, arguments['model'], arguments.get('profile'))
            found = pumas.routes(entry, task, record['kind'])
            if not found:
                raise pumas.PumasError(f'{entry["model"]} ({entry["profile"]}) cannot suggest a value of a {task} task '
                                       f'for a {record["kind"]} record now.', 'unavailable')
            content = annotation_records.content(product, record, pumas.CONTENT_LIMIT)
            value = pumas.suggest(address, listing, entry, found[0], task, vocabulary, content,
                                  arguments.get('instruction'), request_id=f'tuldok-suggest:{os.urandom(8).hex()}',
                                  check=check)
        except pumas.PumasError as exc:
            raise store.ProjectError(str(exc), exc.code, references=[reference]) from None
        return {'task': reference, 'record': record_id,
                'suggestion': {'value': value, 'from': {'model': entry['model'], 'profile': entry['profile'],
                                                        'capability': found[0]['capability']}}}

    # --------------------------------------------- annotation sets (spec-t4.md)

    def _review(self, task):
        """What the database holds of a task's sets (annotation_review.gather), read under the lock."""
        with self._lock, self._open() as project:
            name, document = project.annotation_task(task)
            return annotation_review.gather(project, name, document, self._located(project, document))

    def _annotation_sets(self, arguments, actor):
        return annotation_review.sets_answer(self._review(arguments['task']))

    def _annotation_agreement(self, arguments, actor):
        return annotation_review.agreement_answer(self._review(arguments['task']), arguments)

    def _annotation_compare(self, arguments, actor):
        gathered = self._review(arguments['task'])
        product, index = self._product_of(gathered['located'])
        return annotation_review.compare_answer(gathered, arguments, product, index)

    def _keep_annotation(self, arguments, actor):
        """A decision on one record kept through set_annotation's own path, its sidecars staged first."""
        gathered = self._review(arguments['task'])
        item, origin, staged = annotation_review.keep_items(gathered, arguments)
        if staged:
            with self._lock, self._open() as project:
                for file, data in staged.items():
                    annotation_rows.stage_sidecar(project._connection, project.schema, gathered['name'], file, data)
        setting = {'task': arguments['task'], 'items': [item], 'from': origin}
        prepared = self._prepare_annotations(setting)
        with self._lock:
            done = self._set_annotation(setting, actor, prepared)
        return {'task': done['task'], 'record': arguments['record'], 'state': item['state'], 'unsaved': done['unsaved']}

    # ------------------------------------------------------------- changes

    def _draft_script(self, arguments, actor):
        from . import scripts
        if 'preview' in arguments:
            try:
                draft = documents.decode(arguments['preview'])
            except (ValueError, RecursionError):
                raise store.ProjectError('Use the original JSON from tu capture or a saveable script preview.',
                                         'invalid') from None
            with self._open() as project:
                state = project._state()
                if (project.project_id != self.project_id or not state or state['folder'] != self.folder
                        or state['project'] != folder.read_project_file(self.folder)):
                    raise store.ProjectError('The project binding changed. Reopen the project and capture again.', 'stale')
                # Local file reselection belongs to the owner CLI. Never open a path sent by a client.
                manifest, target, definition, request = scripts.reopen_preview(self.folder, draft, None)
                if manifest != state['project'] or manifest.get('code_root', '.') != state['code_root']:
                    raise store.ProjectError('The project changed. Review a fresh preview.', 'stale')
                return scripts.stage(project, target, definition, exact_sources=True, **request)
        packages = arguments.pop('packages', None)
        python = arguments.pop('python', None)
        target, definition = scripts.declare(**arguments)
        with self._open() as project:
            return scripts.stage(project, target, definition, packages=packages, python=python)

    def _set_definition(self, arguments, actor):
        with self._open() as project:
            project.set_definition(arguments['reference'], arguments['text'],
                                   create_only=arguments.get('create_only', False))
            return project.definition(arguments['reference'])

    def _remove_definition(self, arguments, actor):
        with self._open() as project:
            project.remove_definition(arguments['reference'])
        return {'removed': arguments['reference']}

    def _revert_definition(self, arguments, actor):
        with self._open() as project:
            return project.revert_definition(arguments['reference'])

    def _save(self, arguments, actor):
        if 'publish_results' in arguments and actor.get('kind') != 'owner':
            raise store.ProjectError('Ask the owner to review and publish the benchmark summary.', 'forbidden')
        name = documents.bare_name(arguments['publish_results'], 'benchmarks') if 'publish_results' in arguments else None
        with self._open() as project:
            return project.save(publish_results=name)

    def _resolve_conflict(self, arguments, actor):
        with self._open(on_conflict=arguments['choice']) as project:
            return self._summary_of(project)

    def _import_values(self, arguments, actor):
        with self._open() as project:
            return project.import_values(arguments['text'])

    def _check_environment(self, arguments, actor):
        with self._open() as project:
            return environments.check(project, arguments['reference'])

    def _connect_environment(self, arguments, actor):
        with self._open() as project:
            return environments.connect(project, arguments['reference'], arguments['interpreter'])

    def _disconnect_environment(self, arguments, actor):
        with self._open() as project:
            done = environments.disconnect(project, arguments['reference'])
        return {'disconnected': done['reference'], **done}

    def _request_build(self, arguments, actor):
        with self._open() as project:
            return build_requests.request(project, arguments['targets'], every=arguments.get('every', False),
                                          eligible=arguments.get('eligible', False), recover=arguments.get('recover', False),
                                          scratch=arguments.get('scratch', False), actor=actor,
                                          review=arguments.get('review'), defer=arguments.get('defer', False),
                                          client_key=arguments.get('client_key'),
                                          continuation=arguments.get('continuation'),
                                          targets_only=arguments.get('targets_only', False))

    def _approve_build(self, arguments, actor):
        with self._open() as project:
            return build_requests.approve(project, arguments['request'], actor=actor)

    def _decline_build(self, arguments, actor):
        with self._open() as project:
            return build_requests.decline(project, arguments['request'], actor=actor,
                                          reason=arguments.get('reason', ''))

    def _cancel_build(self, arguments, actor):
        with self._open() as project:
            return build_requests.cancel(project, arguments['request'], actor=actor)

    def _cancel_run(self, arguments, actor):
        with self._open() as project:
            return builds.cancel(project, arguments['run'])

    def _request_checkpoint_stop(self, arguments, actor):
        with self._open() as project:
            return builds.cancel(project, arguments['run'], checkpoint=True)

    def _stop_run(self, arguments, actor):
        return builds.stop(self.folder, arguments['run'], dsn=self.dsn)

    # ------------------------------------------------------------- serving

    @staticmethod
    def _serve_error(error):
        """A serving.ServeError as the ProjectError the caller sees, with the same code."""
        return store.ProjectError(str(error), error.code)

    def _served_recipe(self, project, model):
        """(reference, title, document, serve) of a recipe that declares serve; ProjectError otherwise."""
        reference = 'recipes/' + documents.bare_name(model, 'recipes')
        found = project.definition_record(reference)
        if found['kind'] != 'recipe' or found['removed']:
            raise store.ProjectError(f'There is no recipe {reference}.', 'not-found', references=[reference])
        document = found['document'] or {}
        serve = document.get('serve')
        if not isinstance(serve, dict):
            raise store.ProjectError(f'{reference} declares no serve; add one to serve its model.', 'not-servable',
                                     references=[reference])
        return reference, found['title'], document, serve

    def _serving_inputs(self, project, reference, scratch):
        """Bind the trained run separately from its prediction module and serving environment."""
        documents_by_reference = project._documents(removed=False)
        document = documents_by_reference.get(reference, {})
        serve = document.get('serve')
        if not serve:
            raise store.ProjectError(f'{reference} has no serving declaration.', 'not-servable')
        status = builds.status(project, focus=[reference]).get(reference, {})
        if status.get('state') != 'built' or (status['scratch'] and not scratch):
            reason = next(iter(status.get('causes', [])), 'a current product is required')
            raise store.ProjectError(f'Cannot serve {reference} because {reason}. Review the plan and rebuild.',
                                     'not-built', references=[reference])
        product = builds._current_product(project, reference)
        environment = serve.get('environment') or document.get('run', {}).get('environment')
        shown = environments.show(project, environment)
        state = project._state()
        paths = state['project'].get('code_paths')
        root = builds._code_root(project)
        home = local.home(project.project_id, create=True)
        try:
            if scratch:
                code = snapshot.prepare(root, paths, home=home, scratch=True)
                edits = None
            else:
                code, edits = snapshot.proposed(root, paths, home)
                snapshot.verify_route(state['folder'], state['code_root'], root, code.commit)
            proof, dirty = dependencies.capture(document, documents_by_reference, code, serving=True, edits=edits)
        except snapshot.SnapshotError as exc:
            raise builds._snapshot_error(exc) from None
        if dirty:
            raise store.ProjectError(f'{reference} serving files changed. Commit {builds._named(sorted(dirty))} '
                                     'and restart the model.', 'stale')
        review = dependencies.fingerprint([product['run_id'], serve, proof, shown['interpreter']])
        return serving.Launch(model=reference, serve=dict(serve), product=product['directory'],
                              cuda_backend=environments.cuda_backend(shown['packages']),
                              product_run=product['run_id'], environment=environment,
                              interpreter=shown['interpreter'], code_root=code.code_root, commit=code.commit,
                              scratch=scratch, dependencies=review)

    def _launch_of(self, model, scratch):
        with self._lock, self._open() as project:
            reference, _, document, serve = self._served_recipe(project, model)
            environment = serve.get('environment') or document.get('run', {}).get('environment')
            try:
                shown = environments.check(project, environment)
            except store.ProjectError as exc:
                if exc.code != 'not-set-up':
                    raise
                raise store.ProjectError(f'{environment} is not set up on this machine. Connect an interpreter '
                                         'and serve again.', 'not-ready', references=[environment]) from None
            if not shown['ok']:
                raise store.ProjectError(f'{environment} is not ready: '
                                         + '; '.join(shown['problems']), 'not-ready', references=[environment])
            return self._serving_inputs(project, reference, scratch)

    def _verify_launch(self, launch):
        """Recheck after queueing and before returning an answer. Never run a probe on a reader's request."""
        try:
            with self._lock, self._open() as project:
                now = self._serving_inputs(project, launch.model, launch.scratch)
                if (now.dependencies == launch.dependencies and environments.show(project, launch.environment)['ok']
                        and now.product == launch.product):
                    return
        except (store.ProjectError, local.SettingsError, OSError):
            pass
        raise serving.ServeError(f'{launch.model} dependencies changed or cannot be verified. '
                                 'Review the plan, rebuild affected products and restart serving.', 'not-ready')

    def _served(self, arguments, actor):
        limits = local.serve_settings()
        sessions = self.serving.sessions()
        latest = {}
        for session in sessions:   # newest first
            latest.setdefault(session['model'], session)
        servable = []
        with self._lock:
            with self._open() as project:
                # Every document read at once: definition() works out the whole project's states each time it is
                # asked, which on a project of 200 recipes took 13 s for a list that needs only `serve`.
                documents_by_reference = project._documents(removed=False)
                for row in project.definitions('recipe'):
                    if row['removed']:
                        continue
                    document = documents_by_reference.get(row['reference']) or {}
                    serve = document.get('serve')
                    if not isinstance(serve, dict):
                        continue
                    run = document.get('run') if isinstance(document.get('run'), dict) else {}
                    product = (builds._current_product(project, row['reference'])
                               if row['state'] == 'built' else None)
                    found = latest.get(row['reference'])
                    servable.append({'model': row['reference'], 'title': row['title'],
                                     'module_file': serve.get('module_file'),
                                     'backend': serve.get('backend', serving.BACKEND),
                                     'environment': serve.get('environment') or run.get('environment'),
                                     'built': product is not None,
                                     'product_run': product['run_id'] if product else None,
                                     'example': serve.get('example'),
                                     'idle_minutes': serve.get('idle_minutes', limits['idle_minutes']),
                                     'session': found})
        return {'sessions': sessions, 'servable': servable, 'most': limits['most'],
                'idle_minutes': limits['idle_minutes']}

    def _serve_session(self, arguments, actor):
        try:
            session = self.serving.get(arguments['session'])
        except serving.ServeError as error:
            raise self._serve_error(error) from None
        lines = self.serving.requests(session['id'])
        return {**session, 'summary': serve_protocol.summary(lines), 'recent': lines[-serving.RECENT:][::-1]}

    def _serve_start(self, arguments, actor):
        scratch = arguments.get('scratch', False)
        limits = local.serve_settings()
        awaiting = actor.get('kind') != 'owner'
        if awaiting:   # an agent's start: what it names is checked now, the process worked out at approval
            with self._lock:
                with self._open() as project:
                    reference, title, _document, serve = self._served_recipe(project, arguments['model'])
                    review = self._serving_inputs(project, reference, scratch).dependencies
            launch = None
        else:
            launch = self._launch_of(arguments['model'], scratch)
            reference, serve = launch.model, launch.serve
            with self._lock:
                with self._open() as project:
                    title = project.definition_record(reference)['title']
        try:
            session = self.serving.open_session(reference, title, actor=actor, scratch=scratch,
                                                backend=serve.get('backend', serving.BACKEND),
                                                idle_minutes=serve.get('idle_minutes', limits['idle_minutes']),
                                                most=limits['most'], awaiting=awaiting,
                                                review=review if awaiting else None)
            return session if launch is None else self.serving.launch(session['id'], launch)
        except serving.ServeError as error:
            raise self._serve_error(error) from None

    def _serve_approve(self, arguments, actor):
        try:
            model, scratch = self.serving.awaiting(arguments['session'])
            launch = self._launch_of(model, scratch)
            self.serving.approve(arguments['session'], actor, local.serve_settings()['most'],
                                 review=launch.dependencies)
            return self.serving.launch(arguments['session'], launch)
        except serving.ServeError as error:
            raise self._serve_error(error) from None

    def _serve_stop(self, arguments, actor):
        try:
            return self.serving.stop(arguments['session'], actor)
        except serving.ServeError as error:
            raise self._serve_error(error) from None

    def _serve_predict(self, arguments, actor, received=None, size=None):
        """Pass inputs to a served model; received and size are the HTTP route's (time read, bytes)."""
        received = time.perf_counter() if received is None else received
        reference = 'recipes/' + documents.bare_name(arguments['model'], 'recipes')
        try:
            inputs = serve_protocol.check_request({'inputs': arguments['inputs']})
            return self.serving.predict(reference, inputs, received, size, verify=self._verify_launch)
        except serving.ServeError as error:
            raise self._serve_error(error) from None

    def predict(self, model, body, actor, *, received, size):
        """POST /api/serve/<model>/predict (host.py): the body is {inputs}; ServeError for every refusal."""
        if not _allowed('inspect', actor):
            raise serving.ServeError('This credential may not call a served model.', 'forbidden')
        inputs = serve_protocol.check_request(body)
        reference = 'recipes/' + documents.bare_name(model, 'recipes')
        return _plain(self.serving.predict(reference, inputs, received, size, verify=self._verify_launch))

    def _serve_values(self, arguments, actor):
        try:
            session = self.serving.get(arguments['session'])
        except serving.ServeError as error:
            raise self._serve_error(error) from None
        benchmark = documents.bare_name(arguments['benchmark'], 'benchmarks')
        with self._lock:
            with self._open() as project:
                document = project.definition_record('benchmarks/' + benchmark)['document'] or {}
        subject = next((item for item in document.get('subjects') or []
                        if isinstance(item, dict) and item.get('name') == arguments['subject']), None)
        if subject is None:
            raise store.ProjectError(f'benchmarks/{benchmark} has no subject {arguments["subject"]}.', 'not-found')
        if isinstance(subject.get('recipe'), str) and subject['recipe'] != session['model']:
            raise store.ProjectError(f'The subject {subject["name"]} is {subject["recipe"]}, not the served model '
                                     f'{session["model"]}.', 'invalid')
        metric_ids = [m.get('id') for m in document.get('metrics') or [] if isinstance(m, dict)]
        metrics = arguments.get('metrics')
        if metrics is None:
            metrics = {m: m for m in metric_ids if m in serve_protocol.MEASURES}
        unknown = sorted(set(metrics) - set(metric_ids))
        if unknown or not metrics:
            raise store.ProjectError(
                f'benchmarks/{benchmark} has no metric {unknown[0]}.' if unknown else
                f'Name the metrics of benchmarks/{benchmark} to fill (none of its metrics is one of '
                + ', '.join(serve_protocol.MEASURES) + ').', 'invalid')
        lines = self.serving.requests(session['id'])
        if not lines:
            raise store.ProjectError(f'Session {session["id"]} answered no request.', 'invalid')
        values = []
        for line in lines:
            case = 'request-%06d' % line.get('n', 0)
            for metric, measure in sorted(metrics.items()):
                if line.get('ok'):
                    values.append({'case': case, 'metric': metric, 'value': serve_protocol.measure(line, measure)})
                else:
                    values.append({'case': case, 'metric': metric, 'value': None,
                                   'reason': ('The request failed: ' + str(line.get('error') or '?'))[:400]})
        last = max(line.get('at', 0) for line in lines)
        produced = datetime.datetime.fromtimestamp(last, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        commit = session.get('commit') or ''
        from . import measurements_v1
        observed = measurements_v1.document(benchmark, subject['name'], values, produced=produced,
                                             commit=commit if len(commit) == 40 else '')
        text = json.dumps(observed, indent=1) + '\n'
        path = os.path.join(self.serving.directory(create=True), session['id'],
                            f'values-{benchmark}-{subject["name"]}.json')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(text)
        with self._lock:
            with self._open() as project:
                done = project.import_values(text, path=path)
        return {**done, 'file': path}
