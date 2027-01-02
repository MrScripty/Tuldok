"""Building a plan: running each step from a snapshot of the code, and the runs, products and states that follow.

Owns sections 4 to 6 of docs/plans/definition-first-projects/spec-m6.md. Three
tables of a project schema record what was built: plans (one row per build
that was confirmed), runs (one row per command started or refused, written
with state running before the command starts) and products (the output
directory of a succeeded run; at most one current per reference and subject).
status() derives from them, the definitions and the code root the states
built, out-of-date, running and failed, with the causes of each; store.py
reports them through graph.states(local=...) and plan.py turns them into
actions. execute() runs a plan: the project is opened to read what a step
needs and to write its run row, closed while the command runs under
launcher.run (so other commands can open it), and opened again to check the
outputs, import a benchmark's results and record the product. A run left
queued or running by a builder that is gone becomes unknown whenever builds
are looked at; nothing is ever restarted. Files are never deleted here,
except temporary estimate and retry inputs. A run in state adopted ran
nothing: adoption.py recorded files made elsewhere as its product, and
status checks its local availability. An assessed rebuild needs managed
inputs. A later build replaces it like any other. A dataset whose run
names a step Tuldok provides (spec-d4.md section 6) runs steps.py with
Tuldok's own interpreter and code, no environment; a freeze's run records the
line files of its tasks as it read them from the commit, and the product is
out of date when one of them differs at HEAD (_LineFiles). A generate is
given the machine's Pumas endpoint (local.pumas_endpoint; none set is a
problem before it runs), and its run keeps the address and the version the
endpoint reported, in the column endpoint, never in the project folder
(spec-d5.md section 3).

What a person needs while and after a build runs (sections 7 and 8): a run is
named by its id or an unambiguous prefix of it (find_run); run_details reads
its row, and its logs are read after the project is closed again (read_log,
launcher.progress), so looking works during a build in another process;
follow repeats that until the run ends; cancel writes a running run's cancel
file, which its builder's launcher acts on; stop kills what a
run whose builder is gone left running and marks it unknown. estimate runs
the build steps' estimate commands from the same snapshot a build would use,
each under the launcher with small limits in a throwaway directory, and
stores what they print in a fourth table, estimates, keyed by reference and
the SHA-256 of the definition text it was measured for; stored_estimates
gives plan.py the ones whose definition is unchanged.
"""
from contextlib import ExitStack, contextmanager, nullcontext
import datetime
import errno
import fcntl
from functools import cached_property
import hashlib
import json
import math
import os
import re
import shutil
import socket
import stat
import sys
import threading
import time
import uuid

from psycopg import sql
from psycopg.types.json import Jsonb

from . import annotations, check, dependencies, documents, environments, graph, integrity, launcher, local, local_inputs, result_rows, snapshot, store
from . import folder as folder_reader
from . import checkpoint_stop, continuation, definition_rows, definition_versions, gpu_guard, run_limits, work_budget
from . import steps as steps_module
from .definition_versions import digest as _sha256_text
from .run_states import ACTIVE, ADOPTED
from .documents import RECIPE_INPUT, benchmark_subjects as _subjects, declared_inputs as _declared_inputs, recorded_inputs

BUILT_KINDS = ('dataset', 'recipe', 'step', 'benchmark')
ENDED_BADLY = ('failed', 'timed-out', 'over-disk', 'unknown')
RUNS = 'runs'
OUTPUT = 'output'
SETTINGS_FILE = 'settings.json'
GPU_LOCK = 'gpu.lock'
GPU_WAIT = 'waiting-for-gpu'
BOOT_ID = '/proc/sys/kernel/random/boot_id'
PYTHON_DEFAULTS = {'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUNBUFFERED': '1'}
GPU_VARIABLE = 'CUDA_VISIBLE_DEVICES'
COMMIT_VARIABLE = 'TULDOK_SNAPSHOT_COMMIT'
PASSED_VARIABLES = ('PATH', 'HOME', 'USER', 'LOGNAME', 'LANG', 'LC_ALL', 'TZ')
OPEN_WAIT_SECONDS = 60      # how long execute waits for a project another command has open
PROBLEMS_SHOWN = 5
RUN_PREFIX_MINIMUM = 6      # a run may be named by at least this many of its first characters
FOLLOW_SECONDS = 2.0        # how often progress --follow looks again
ESTIMATES = 'estimates'     # <local home>/estimates/<id>/: an estimate's throwaway directory
ESTIMATE_LIMITS = {'wall_seconds': 300.0, 'disk_bytes': 100 * 1000 ** 2}
ESTIMATE_OUTPUT_LIMIT = 64 * 1024   # bytes of standard output an estimate may print
ESTIMATE_FIELDS = ('disk_bytes', 'wall_seconds', 'items')
_RUN_TEXT = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}')
# A step Tuldok provides (spec-d4.md section 6) runs this module with Tuldok's own interpreter, from Tuldok's root.
STEPS_MODULE = 'tuldok_project.steps'
TULDOK_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP_TASKS_FILE = 'tasks.json'          # <run>/tasks.json: what a freeze is told of its tasks
STEP_LINES = 'annotations'              # <run>/annotations/<name>.jsonl: the line files a freeze read
STEP_REPORT = 'endpoint.json'           # <run>/endpoint.json: the endpoint a generate asked, and its version
STEP_FACTS = 'embed.json'               # <run>/embed.json: what an embed is told (spec-t5.md section 5)
REPORT_LIMIT = 4096

TABLES = (
    '''CREATE TABLE IF NOT EXISTS {schema}.plans (
           id text PRIMARY KEY, created_at timestamptz NOT NULL,
           targets jsonb NOT NULL, steps jsonb NOT NULL, scratch boolean NOT NULL)''',
    '''CREATE TABLE IF NOT EXISTS {schema}.runs (
           id text PRIMARY KEY,
           reference text NOT NULL, subject text NOT NULL DEFAULT '',
           plan_id text NOT NULL,
           state text NOT NULL,
           scratch boolean NOT NULL, commit text NOT NULL,
           definition text NOT NULL, settings text,
           inputs jsonb NOT NULL, environment jsonb,
           argv jsonb NOT NULL, env jsonb NOT NULL,
           directory text NOT NULL,
           owner_pid integer, owner_boot text,
           queued_at timestamptz NOT NULL, started_at timestamptz, finished_at timestamptz,
           exit_status integer, seconds double precision, bytes bigint, strays integer,
           problem text)''',
    'CREATE INDEX IF NOT EXISTS runs_reference ON {schema}.runs (reference, subject, queued_at)',
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS owner_start_ticks bigint',
    # A freeze's run records each task's line file as it read it: {task: {file, sha256, blob}} (spec-d4.md section 6).
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS annotations jsonb',
    # A generate's run keeps the Pumas endpoint it asked: {address, version} (spec-d5.md section 3).
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS endpoint jsonb',
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS dependencies jsonb',
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS partial_sha256 text',
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS continuation jsonb',
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS restoration jsonb',
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS gpu_report jsonb',
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS work_report jsonb',
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS memory_report jsonb',
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS measurements_sha256 text',
    'ALTER TABLE {schema}.runs ADD COLUMN IF NOT EXISTS measurement_identity text',
    '''CREATE TABLE IF NOT EXISTS {schema}.products (
           run_id text PRIMARY KEY,
           reference text NOT NULL, subject text NOT NULL DEFAULT '',
           directory text NOT NULL, outputs jsonb NOT NULL,
           current boolean NOT NULL)''',
    'CREATE UNIQUE INDEX IF NOT EXISTS products_current ON {schema}.products (reference, subject) WHERE current',
    # The launcher counts logs and settings as well. A directory-only product
    # needs the size of just its output tree for future availability checks.
    'ALTER TABLE {schema}.products ADD COLUMN IF NOT EXISTS directory_bytes bigint',
    'ALTER TABLE {schema}.products ADD COLUMN IF NOT EXISTS content_sha256 text',
    'ALTER TABLE {schema}.products ADD COLUMN IF NOT EXISTS source_sha256 text',
    'ALTER TABLE {schema}.products ADD COLUMN IF NOT EXISTS saved_origin jsonb',
    '''CREATE TABLE IF NOT EXISTS {schema}.estimates (
           reference text PRIMARY KEY, definition_sha256 text NOT NULL,
           "values" jsonb NOT NULL, measured_at timestamptz NOT NULL)''',
    'ALTER TABLE {schema}.estimates ADD COLUMN IF NOT EXISTS dependencies jsonb',
)

_RUN_COLUMNS = ('id', 'reference', 'subject', 'plan_id', 'state', 'scratch', 'commit', 'inputs', 'environment',
                'argv', 'directory', 'owner_pid', 'owner_boot', 'queued_at', 'started_at', 'finished_at',
                'exit_status', 'seconds', 'bytes', 'strays', 'problem')
_RUN_SUMMARY = ('id', 'reference', 'subject', 'state', 'started_at', 'seconds', 'scratch', 'commit')
_DETAIL_COLUMNS = _RUN_COLUMNS + ('definition', 'settings', 'env', 'annotations', 'endpoint',
                                  'continuation', 'restoration', 'gpu_report', 'work_report', 'memory_report')


def _q(schema, template):
    return sql.SQL(template).format(schema=sql.Identifier(schema))


def _kind(reference):
    return documents.KINDS[documents.parse_reference(reference)[0]]


def _run_block(document):
    run = document.get('run') if isinstance(document, dict) else None
    return run if isinstance(run, dict) else {}


def _short(run_id):
    return run_id[:12]


# ----------------------------------------------------------- the store's hooks

def forget_estimate(connection, schema, reference):
    connection.execute(_q(schema, 'DELETE FROM {schema}.estimates WHERE reference = %s'), (reference,))


def forget_history(connection, schema, references):
    """Drop deleted definitions' records. Their files stay where they are."""
    connection.execute(_q(schema, 'DELETE FROM {schema}.products WHERE reference = ANY(%s)'), (references,))
    connection.execute(_q(schema, 'DELETE FROM {schema}.runs WHERE reference = ANY(%s)'), (references,))


def boot_id():
    try:
        with open(BOOT_ID, encoding='ascii') as handle:
            return handle.read().strip()
    except OSError:
        return ''


def owner_alive(pid, owner_boot, start_ticks, boot):
    """Treat an inaccessible process as live unless its exit can be established."""
    if not pid or (owner_boot and boot and owner_boot != boot):
        return False
    status = launcher.process_status(pid)
    if status is not None:
        started, exited = status
        return not exited and (start_ticks is None or start_ticks == started)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def reap_orphans(connection, schema):
    """Mark unknown every queued or running run whose builder process is gone (or ran before this boot)."""
    rows = connection.execute(_q(schema, 'SELECT id, owner_pid, owner_boot, owner_start_ticks FROM {schema}.runs '
                                         'WHERE state = ANY(%s)'), (list(ACTIVE),)).fetchall()
    if not rows:
        return []
    boot = boot_id()
    gone = [(run_id, pid) for run_id, pid, owner_boot, ticks in rows
            if not owner_alive(pid, owner_boot, ticks, boot)]
    for run_id, pid in gone:
        connection.execute(_q(schema, '''UPDATE {schema}.runs SET state = 'unknown', finished_at = now(),
                                             problem = %s WHERE id = %s AND state = ANY(%s)'''),
                           (f'The build that ran it (process {pid}) is gone, so how it ended is not known; '
                            f'it is never restarted. stop kills anything it left running.', run_id, list(ACTIVE)))
    return [run_id for run_id, _ in gone]


# -------------------------------------------------------------------- states

def _code_root(project, *, state=None):
    if state is None:
        state = project._state()
    return os.path.realpath(os.path.join(state['folder'], state['code_root']))


def _settings_file_text(code_root, path):
    try:
        with open(os.path.join(code_root, path), encoding='utf-8') as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return None


def runnable_subjects(document, held_states):
    """The subjects of a benchmark that would run: those whose recipe is not cannot-rebuild or needs-work."""
    return [subject for subject in _subjects(document)
            if held_states.get(subject.get('recipe')) not in ('cannot-rebuild', 'needs-work')]


def _uses(document, subject=None):
    """{inputs key: reference} a run of this definition (and subject) records: its inputs and the subject's recipe."""
    uses = {name: reference for name, (reference, _) in _declared_inputs(document).items()}
    if subject is not None and isinstance(subject.get('recipe'), str):
        uses[RECIPE_INPUT] = subject['recipe']
    return uses


def _input_words(key, reference):
    return f'the recipe {reference} of its subject' if key == RECIPE_INPUT else f'its input {key} ({reference})'


def _changes(code_root, commits, *, parent_commit=None):
    """Map each commit to changed paths or the reason the comparison is unknown."""
    found = {}
    tree = snapshot.WorkTree(code_root, commits=commits) if commits else None
    revisions = snapshot.RevisionChanges(code_root, parent_commit, commits) if parent_commit else None
    for commit in sorted(commits):
        try:
            if parent_commit:
                found[commit] = revisions.since(commit)
            else:
                found[commit] = snapshot.changed_since(code_root, commit, tree=tree)
        except snapshot.SnapshotError as exc:
            found[commit] = exc.code
    return found


def _under(path, source):
    source = source.rstrip('/')
    return path == source or path.startswith(source + '/')


def _same_execution(text, recorded, subject, exact, settings):
    if exact is not None and exact != settings:
        return False
    if text == recorded:
        return True
    name = subject['name'] if subject else None
    current, earlier = documents.decode(text), documents.decode(recorded)
    # A researcher may annotate a branch after a fit. Compare the two local
    # definitions without changing any historical measurement fingerprints.
    if current.get('kind') == earlier.get('kind') == 'recipe':
        for field in ('group', 'change', 'derived_from', 'compared_with', 'labels'):
            current.pop(field, None)
            earlier.pop(field, None)
    return (documents.execution_digest(current, name) == documents.execution_digest(earlier, name)
            and exact == _exact_settings(earlier, recorded))


def _source_problem(settings, expected, code=None):
    # Only revisit the settings of a previously approved import. A newly
    # edited path has no authority to trigger filesystem reads during planning.
    if not settings:
        return 'import freshness is unknown. Review the plan and rebuild the dataset'
    settings = json.loads(settings)
    external = os.path.isabs(settings['source'])
    if not external and (code is None or code.scratch):
        return None  # status checks the proposed snapshot separately
    source = 'external source' if external else 'snapshot source'
    try:
        current = (steps_module.external_import_digest(settings) if external else
                   steps_module.snapshot_import_digest(settings, code.code_root))
    except (OSError, steps_module.StepError):
        return f'its {source} cannot be verified. Check access and retry'
    if current != expected:
        return f'its {source} changed. Review the selected files and repeat the import'
    return None


def _shape_problem(product):
    """What the presence and sizes of a product's files already show, without reading them."""
    root = product['directory']
    # Names below are looked up from the opened directory, which spares walking the long path to it each time.
    try:
        place = os.open(root, _PLACE_FLAGS | os.O_NOFOLLOW) if root else None
    except OSError:
        place = None
    if place is None:
        return 'its local output directory is missing or inaccessible'
    try:
        return _output_problem(product, root, place)
    finally:
        os.close(place)


def _output_problem(product, root, place):
    if not product.get('outputs') and product.get('bytes') is not None:
        try:
            if _size(root, strict=True) != product['bytes']:
                return 'its output directory changed size'
        except OSError:
            return 'its output directory is inaccessible'
    parents = {'': '.'}    # the directories of these outputs that are there and are not links, below the root
    for output in (product['outputs'] or {}).values():
        try:
            directory, _, name = output['path'].rpartition('/')
            path = parents.get(directory)
            for part in (name,) if path is not None else output['path'].split('/'):
                path = f'{"." if path is None else path}/{part}'
                info = os.stat(path, dir_fd=place, follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode):
                    return f'its output {output["path"]} was replaced by a link'
            if directory not in parents:
                parents[directory] = os.path.dirname(path)
            if stat.S_ISREG(info.st_mode):
                size = info.st_size
            elif stat.S_ISDIR(info.st_mode):
                size = _size(f'{root}/{path}', strict=True)
            else:
                return f'its output {output["path"]} is not a regular file or directory'
        except OSError:
            return f'its output {output["path"]} is missing or inaccessible'
        if size != output['bytes']:
            return f'its output {output["path"]} changed size since run {_short(product["run_id"])}'
    return None


def _product_problem(product, code=None, *, capture=None, history=None, ahead=None):
    """Explain missing files first, then verify the complete product. ahead may read several products' files at once."""
    problem = _shape_problem(product)
    if problem:
        return problem
    root = product['directory']
    if not product['scratch'] and not product['adopted'] and (not product['source_sha256'] or not product['commit']):
        if _run_block(documents.decode(product['definition'])).get('step') == 'import':
            return 'import freshness is unknown. This earlier import lacks input evidence. Review the plan and rebuild'
    if product['source_sha256']:
        problem = _source_problem(product['settings'], product['source_sha256'], code)
        if problem:
            return problem
    if not product['content_sha256']:
        return 'this earlier product has no content digest. Rebuild or re-adopt it'
    try:
        if capture is not None and product['reference'] in capture.targets:
            capture.verify(product, history=history)
        elif integrity.tree_digest(root, ahead=ahead) != product['content_sha256']:
            return f'its output content changed since run {_short(product["run_id"])}'
    except integrity.ProductMismatch:
        return f'its output content changed since run {_short(product["run_id"])}'
    except (OSError, RecursionError):
        return 'its output content could not be verified. Check permissions, links and active writers'
    return None


def _own_causes(reference, product, current, changes, inspection, *, reproduce):
    """The out-of-date causes of one current product that do not depend on other definitions' states."""
    definitions, code_root = inspection.definitions, inspection.code_root
    document = definitions[reference]
    causes = []
    if not inspection.same_execution(reference, product['run_id'], product['definition'], product['settings'],
                                     product.get('subject_document')):
        causes.append(f'its definition changed since run {_short(product["run_id"])}')
    environment = _run_block(document).get('environment')
    runtime = product['environment'] or {}
    if environment:
        required = definitions.get(environment)
        if (runtime.get('reference') != environment or not required
                or not environments.compare(required, runtime.get('found') or {})[0]):
            causes.append(f'its recorded runtime no longer satisfies {environment}')
    settings_file = _run_block(document).get('settings_file')
    if (product['scratch'] and isinstance(settings_file, str)
            and _settings_file_text(code_root, settings_file) != product['settings']):
        causes.append(f'its settings file {settings_file} changed since run {_short(product["run_id"])}')
    recorded = product['inputs']
    if not recorded_inputs(document, product['subject'], recorded):
        causes.append('its input evidence is missing or inconsistent. Check the input links and rebuild')
    else:
        causes.extend(_input_causes(document, product.get('subject_document'), recorded, current))
    source = import_source(document)
    if not product['scratch'] and ('settings' in _run_block(document) or settings_file) and product['settings'] is None:
        causes.append('its settings evidence is missing. Review the plan and rebuild')
    if product['scratch']:
        if policy := dependencies.split_policy(document):
            evidence = product.get('dependencies')
            if not isinstance(evidence, dict) or evidence.get('split_policy') != policy:
                causes.append('its record placement or split policy changed or was not recorded. '
                              'Review the dataset and rebuild')
        if inspection.working_env is None or not _run_block(document).get('command'):
            if reproduce:
                causes.append('it was built from scratch code')
        elif not causes:
            problem = inspection.dependency_problem(reference, product)
            if isinstance(problem, list):
                causes.append('its working files changed: ' + _named(problem))
            elif problem:
                causes.append(problem)
        return causes
    if causes:
        return causes
    commit = product['commit']
    if not commit or not product['dependencies']:
        return ['dependency freshness is unknown. Earlier run lacks evidence. Review the plan and rebuild']
    changed = changes[commit]
    if isinstance(changed, str):
        return [f'code freshness is unknown because Git could not compare {commit[:12]} '
                f'({changed}). Check the checkout and retry']
    try:
        problem = inspection.dependency_problem(reference, product)
        if isinstance(problem, list):
            if settings_file in problem:
                causes.append(f'its settings file {settings_file} changed since run {_short(product["run_id"])}')
            else:
                causes.append(f'its code changed since commit {commit[:12]}: {_named(problem)}')
        elif problem:
            causes.append(problem)
        if source:
            code, edits = inspection.proposal()
            settings = document['run']['settings']
            hits = steps_module.dirty_import_paths(settings, *edits) if edits else []
            if steps_module.snapshot_import_digest(settings, code.code_root) != product['source_sha256']:
                hits = sorted(path for path in changed if _under(path, source)) or [source]
            if hits:
                causes.append(f'its source {source} changed since commit {commit[:12]}: {_named(hits)}')
    except (OSError, snapshot.SnapshotError, steps_module.StepError, local.SettingsError) as exc:
        what = f'source {source}' if source else 'code'
        causes.append(f'freshness of {what} is unknown. Check the Git inputs and retry. {exc}')
    return causes


def _input_causes(document, subject, recorded, current):
    for key, reference in _uses(document, subject).items():
        now = current.get((reference, ''))
        if now is None:
            yield f'{_input_words(key, reference)} has no current product'
        elif recorded[key]['run_id'] != now['run_id']:
            yield f'{_input_words(key, reference)} was rebuilt since (now run {_short(now["run_id"])})'


def _named(paths):
    return ', '.join(paths[:3]) + (f' and {len(paths) - 3} more' if len(paths) > 3 else '')


def import_source(document):
    """The source of an import step when it is relative to the code root (read from the commit), else None."""
    run = _run_block(document)
    settings = run.get('settings') if isinstance(run.get('settings'), dict) else {}
    source = settings.get('source')
    if run.get('step') == 'import' and isinstance(source, str) and source and not source.startswith('/'):
        return source
    return None


def step_tasks(document):
    """The tasks a freeze step names in run.annotations (references, in order); empty for any other run."""
    run = _run_block(document)
    tasks = run.get('annotations') if run.get('step') == 'freeze' else None
    return [task for task in (tasks if isinstance(tasks, list) else ()) if isinstance(task, str)]


_LINE_HASHES = {}           # File identity and change times -> SHA-256 for scratch annotations
_LINE_HASHES_KEPT = 256


class _LineFiles:
    """The tasks' line files as a build would read them now, for the out-of-date state of a frozen dataset.

    A product built from a commit is compared with the code root's HEAD (the
    commit a build would use), a scratch product with the working tree.
    Verify each recorded file against the producing commit before comparing
    it with HEAD. Share lookups within a status or restoration pass.
    """
    _UNKNOWN = object()

    def __init__(self, folder, code_root=None, *, commit=None):
        self._files = {}
        self.folder, self.code_root = folder, code_root
        self._head = commit
        self._looked = commit is not None

    def head(self):
        if not self._looked:
            self._looked = True
            try:
                top, _, commit = snapshot.located(self.code_root)
                if snapshot._repository(self.folder)[0] == top:
                    self._head = commit
            except snapshot.SnapshotError:
                self._head = None
        return self._head

    def committed(self, commit, file):
        key = commit, file
        if key not in self._files:
            try:
                self._files[key] = snapshot.file_identity_at(self.folder, commit, file, annotations.FILE_LIMIT)
            except (snapshot.SnapshotError, OSError):
                self._files[key] = self._UNKNOWN
        return self._files[key]

    def record_problem(self, document, records, commit, *, scratch=False):
        """Even an explicit absence must match the file at the time of the freeze."""
        tasks = step_tasks(document)
        if records is None and not tasks:
            return None
        if not isinstance(records, dict) or records.keys() != set(tasks):
            return 'annotation evidence is missing or inconsistent with the selected tasks'
        for task, item in records.items():
            parsed = documents.parse_reference(task)
            if not parsed or not isinstance(item, dict) or not {'file', 'blob', 'sha256'} <= item.keys():
                return f'annotation evidence for {task} is incomplete'
            file = f'{folder_reader.ANNOTATIONS}/{parsed[1]}{folder_reader.LINES_SUFFIX}'
            if item['file'] != file:
                return f'annotation evidence for {task} names the wrong file'
            blob, digest = item['blob'], item['sha256']
            if scratch:
                if blob is not None or (digest is not None and
                                        (not isinstance(digest, str) or not re.fullmatch('[a-f0-9]{64}', digest))):
                    return f'annotation evidence for {task} is invalid'
                continue
            pair = self.committed(commit, file)
            if pair is self._UNKNOWN:
                return f'annotation evidence for {file} cannot be checked at the producing commit'
            if pair != (blob, digest):
                return f'annotation evidence for {file} disagrees with commit {commit[:12]}'
        return None

    def now(self, file, scratch):
        """The SHA-256 of the file now, None when there is none, or _UNKNOWN when it cannot be told."""
        if scratch:
            path = os.path.join(self.folder, file)
            try:
                info = os.stat(path)
            except FileNotFoundError:
                return None
            except OSError:
                return self._UNKNOWN
            key = (path, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            if key not in _LINE_HASHES:
                try:
                    with open(path, 'rb') as handle:
                        _LINE_HASHES[key] = hashlib.sha256(handle.read()).hexdigest()
                except OSError:
                    return self._UNKNOWN
                while len(_LINE_HASHES) > _LINE_HASHES_KEPT:
                    _LINE_HASHES.pop(next(iter(_LINE_HASHES)))
            return _LINE_HASHES[key]
        head = self.head()
        if head is None:
            return self._UNKNOWN
        pair = self.committed(head, file)
        return self._UNKNOWN if pair is self._UNKNOWN else pair[1]

    def causes(self, document, product):
        records = product['annotations']
        problem = self.record_problem(document, records, product['commit'], scratch=product['scratch'])
        if problem:
            return [problem + '. Review the tasks and rebuild']
        found = []
        for reference, item in sorted((records or {}).items()):
            now = self.now(item['file'], product['scratch'])
            if now is self._UNKNOWN:
                found.append(f'annotation freshness is unknown for {reference} ({item["file"]}). Check access and retry')
                continue
            if now == item.get('sha256'):
                continue
            was = 'are gone' if now is None else 'changed'
            found.append(f'the annotations of {reference} ({item["file"]}) {was} since run {_short(product["run_id"])}')
        return found


def _input_receipt(document, evidence, lines, source):
    """Portable execution inputs, excluding local run IDs, storage paths and output metadata."""
    return dependencies.fingerprint([documents.execution_digest(document), evidence, lines, source])


def _measurement_identity(project, prepared, line_files, *, known=None):
    """Bind only the product edges actually consumed, using their immutable run records."""
    document = documents.decode(prepared['definition'])
    identity = documents.execution_digest(document, prepared['subject'])
    if (prepared.get('scratch') or not prepared.get('dependencies')
            or not recorded_inputs(document, prepared['subject'], prepared['inputs'])):
        return identity  # A partial chain can only identify a local subject.
    receipts = {prepared['reference']: prepared['dependencies']}
    pending = {value['run_id'] for value in prepared['inputs'].values()}
    visited = set()
    while pending:
        visited.update(pending)
        if known is None:
            rows = project._execute("""SELECT r.reference, r.definition, r.dependencies, r.inputs,
                                              r.annotations, p.source_sha256, r.commit
                  FROM {schema}.runs r JOIN {schema}.products p ON p.run_id = r.id
                  WHERE r.id = ANY(%s) AND r.state = 'succeeded' AND NOT r.scratch""", (sorted(pending),)).fetchall()
        else:
            rows = [known[key] for key in pending if key in known]
        if len(rows) != len(pending):
            return identity  # A local exploratory input cannot attest a portable build.
        pending = set()
        for ref, raw, evidence, inputs, annotations_read, source, commit in rows:
            dependency = documents.decode(raw)
            if (not evidence or not recorded_inputs(dependency, None, inputs)
                    or line_files.record_problem(dependency, annotations_read, commit)
                    or (_run_block(dependency).get('step') == 'import' and not source)):
                return identity
            lines = {key: value['sha256'] for key, value in (annotations_read or {}).items()}
            receipts[ref] = _input_receipt(dependency, evidence, lines, source)
            pending.update(value['run_id'] for value in inputs.values() if value['run_id'] not in visited)
    return identity + ':' + dependencies.fingerprint(receipts)


def restore_measurement_identities(project, folder):
    """Upgrade only linked managed observations. Never infer past inputs from today's project."""
    rows = project._execute("""SELECT r.id, r.reference, r.subject, r.definition, r.dependencies, r.inputs,
                                      r.measurements_sha256
          FROM {schema}.runs r JOIN {schema}.products p ON p.run_id = r.id
          WHERE p.current AND r.subject <> '' AND r.measurement_identity IS NULL
            AND r.measurements_sha256 IS NOT NULL AND r.state = 'succeeded' AND NOT r.scratch""").fetchall()
    line_files = _LineFiles(folder)
    for run_id, reference, subject, raw, evidence, inputs, measurements in rows:
        if measurements != result_rows.Measurements(project).digest(reference.split('/', 1)[1], subject):
            continue
        prepared = dict(reference=reference, subject=subject, definition=raw, dependencies=evidence, inputs=inputs)
        identity = _measurement_identity(project, prepared, line_files)
        if ':' in identity:
            project._execute("UPDATE {schema}.runs SET measurement_identity = %s WHERE id = %s", (identity, run_id))


_UNKNOWN_INPUTS = (OSError, snapshot.SnapshotError, steps_module.StepError, local.SettingsError,
                   documents.DocumentError, RecursionError)


def citation_problem(project, commit, expected):
    """Check identified subjects against the cited inputs and name the first unverifiable dependency."""
    root = project._state()['folder']
    definitions = {}
    settings = {}

    class InvalidExecution(ValueError):
        pass

    def require_valid(severity, path, pointer, message):
        if severity == 'error':
            raise InvalidExecution(f'Cannot verify the cited inputs in {path} at {pointer}. {message}')

    def load(path, kind, limit):
        found = snapshot.file_at(root, commit, path, limit)
        if found:
            value = documents.decode(found[1])
            if documents.validator(kind).is_valid(value):
                if kind != 'project':
                    check.check_execution(value, kind, path, require_valid)
                    settings[path.removesuffix('.json')] = _exact_settings(value, found[1])
                return value
        raise documents.DocumentError(f'Cannot verify the cited {path}.')

    def definition(ref):
        if ref not in definitions:
            parsed = documents.parse_reference(ref)
            if not parsed:
                raise documents.DocumentError('Invalid historical input reference.')
            definitions[ref] = load(ref + '.json', documents.KINDS[parsed[0]], folder_reader.DEFINITION_LIMIT)
        return definitions[ref]

    try:
        manifest = load(folder_reader.PROJECT_FILE, 'project', folder_reader.PROJECT_LIMIT)
        if manifest['id'] != project.project_id:
            return 'The cited inputs belong to a different project.'
        code = snapshot.cited(root, commit, manifest.get('code_root', '.'), manifest.get('code_paths'),
                              local.home(project.project_id))
        lines = _LineFiles(root, code.code_root, commit=commit)
        changed = _changed_inputs(definition, code, lines, expected, settings.get, historical=True)
    except InvalidExecution as exc:
        return str(exc)
    except _UNKNOWN_INPUTS:
        return f'Cannot verify the project inputs at the cited revision {commit[:12]}.'
    if changed:
        subject = min(changed)[1]
        return f'The measured inputs for {subject} differ from the cited revision {commit[:12]} or lack evidence.'
    return None


def changed_measurements(project, expected, *, inspection=None):
    """Recheck saved measurements against this read's proposed source, without requiring local products."""
    inspection = inspection or Inspection(project)
    try:
        code, edits = inspection.proposal()
    except _UNKNOWN_INPUTS:
        return set(expected)
    lines = _LineFiles(inspection.state['folder'], inspection.code_root)
    return _changed_inputs(inspection.definitions.get, code, lines, expected, inspection.exact_settings, edits=edits)


def _changed_inputs(definition, code, lines, expected, settings_for, *, edits=None, historical=False):
    """Compare a subject's selected dependency closure in either a proposed or a cited archive."""
    cache = {}

    def capture(ref, document):
        if ref in cache:
            return cache[ref]
        related = {ref: definition(ref) for ref in dependencies.references(document)}
        evidence, dirty = dependencies.capture(document, related, code, edits=edits, exact_settings=settings_for(ref))
        # A legacy citation cannot attest to the author's private endpoint choices.
        if dirty or (historical and evidence['machine'] is not None):
            return None
        if document['kind'] == 'benchmark':
            cache[ref] = evidence
            return evidence
        frozen = {}
        for task in step_tasks(document):
            name = documents.parse_reference(task)[1]
            file = f'{folder_reader.ANNOTATIONS}/{name}{folder_reader.LINES_SUFFIX}'
            frozen[task] = lines.now(file, False)
            if frozen[task] is lines._UNKNOWN:
                return None
        source = None
        if _run_block(document).get('step') == 'import':
            settings = document['run']['settings']
            # No permission to read private external paths on a recipient.
            if not import_source(document) or (edits and steps_module.dirty_import_paths(settings, *edits)):
                return None
            source = steps_module.snapshot_import_digest(settings, code.code_root)
        cache[ref] = _input_receipt(document, evidence, frozen, source)
        return cache[ref]

    changed = set()
    for (name, subject), digest in expected.items():
        ref = 'benchmarks/' + name
        try:
            document = definition(ref)
            item = next((s for s in _subjects(document) if s['name'] == subject), None)
            if not item:
                changed.add((name, subject))
                continue
            receipts = {ref: capture(ref, document)}
            pending = list(_uses(document, item).values())
            while pending:
                used = pending.pop()
                if used in receipts:
                    continue
                dependency = definition(used)
                if not dependency:
                    receipts[used] = None
                    break
                receipts[used] = capture(used, dependency)
                pending.extend(_uses(dependency).values())
            if None in receipts.values() or dependencies.fingerprint(receipts) != digest:
                changed.add((name, subject))
        except _UNKNOWN_INPUTS:
            changed.add((name, subject))
    return changed


def _reproduction_inputs(definitions, targets, recover):
    """Select the chains of assessed targets or explicit recovery requests, leaving independent exploratory work alone."""
    requested = [definitions.get(ref, {}).get('benchmark', ref) for ref in targets]
    pending = [ref for ref in requested if recover or 'assessment' in definitions.get(ref, {})]
    return _input_chain(definitions, pending)


def _input_chain(definitions, targets, *, include_definitions=False):
    """Follow build inputs. Acceptance also needs their definitions, excluding comparison and ancestry links."""
    seen, pending = set(), list(targets)
    while pending:
        reference = pending.pop()
        if reference in seen:
            continue
        seen.add(reference)
        for use in graph.uses(definitions.get(reference)):
            if (use.role.startswith(('input:', 'subject:')) or use.role in ('benchmark', 'dataset')
                    or include_definitions and use.role not in ('derived', 'compared')):
                pending.append(use.target)
    return seen


def _exact_settings(document, text):
    if 'settings' in _run_block(document):
        return documents.exact_settings(text)
    return None


class Inspection:
    """Facts shared by one locked project read. Never attach this object to a plan or a session."""

    def __init__(self, project, *, files=None, executed=None, from_plans=(), working_env=None, parent_commit=None):
        self.project = project
        self.parent_commit = parent_commit
        self.working_env = working_env
        self._working = {}
        self.executed = executed
        self.files = files
        self._proposal = None
        self._sources = {}
        self._execution = {}
        self._settings = {}
        self._verified = {}
        self._verified_definitions = None
        self._changes = {}
        self._dependencies = {}
        self.from_plans = from_plans
        self.measurements = result_rows.Measurements(project, historical=bool(from_plans))
        self.products = {}
        self.product_problems = {}
        self.reproduction = {}
        self.ahead = None   # an integrity.ReadAhead over the products one status is about to verify

    def next_history(self, plans):
        """Reuse verified products in one transaction. Changed subjects replace their own temporary rows."""
        if not self.from_plans or not plans:
            raise ValueError('Two historical selections are required.')
        self.from_plans = plans
        self.products = {}
        self.product_problems = {}
        self.reproduction = {}

    def product_problem(self, product):
        run = product['run_id']
        if self.from_plans and self._verified.get(run) == product:
            return None
        reason = _product_problem(product, capture=self.files, history=self if self.from_plans else None,
                                  ahead=self.ahead)
        if self.from_plans and not reason:
            self._verified[run] = product
        return reason

    def changes(self, commits):
        missing = commits.difference(self._changes)
        if missing:
            self._changes.update(_changes(self.code_root, missing, parent_commit=self.parent_commit))
        return self._changes

    def case_changes(self, commits):
        """Compare producers to the exact checkout used for this case request's dependency checks."""
        if not commits:
            return {}
        try:
            code, edits = self.proposal()
        except (snapshot.SnapshotError, OSError, local.SettingsError) as error:
            # Never retry a failed read against a second checkout within this comparison.
            return dict.fromkeys(commits, getattr(error, 'code', 'unavailable'))
        dirty = edits[1].edits if edits else set()
        revisions = snapshot.RevisionChanges(self.code_root, code.commit, commits)
        changes = {}
        for commit in commits:
            try:
                changes[commit] = dirty if commit == code.commit else revisions.since(commit) | dirty
            except snapshot.SnapshotError as error:
                changes[commit] = error.code
        return changes

    def exact_settings(self, ref):
        if ref not in self._settings:
            self._settings[ref] = _exact_settings(self.definitions[ref], self.texts[ref])
        return self._settings[ref]

    def same_execution(self, ref, run, recorded, settings, subject=None):
        if run not in self._execution:
            self._execution[run] = _same_execution(self.texts[ref], recorded, subject, self.exact_settings(ref), settings)
        return self._execution[run]

    @cached_property
    def rows(self):
        return definition_rows.read(self.project._connection, self.project.schema)

    @cached_property
    def definitions(self):
        return self.rows.definitions(removed=False)

    @cached_property
    def texts(self):
        return {row.reference: row.text for row in self.rows.rows if not row.removed}

    @cached_property
    def state(self):
        return self.project._state()

    @cached_property
    def code_root(self):
        return _code_root(self.project, state=self.state)

    @cached_property
    def working_code(self):
        # HEAD is run metadata only. Fingerprinting working files needs no Git access.
        return snapshot.Snapshot('', True, self.code_root, None, '')

    def working_inputs(self, reference):
        """One command's live inputs, shared only within this locked working-file review."""
        if self.working_env is None:
            raise ValueError('Working-file inspection required.')
        if reference not in self._working:
            document = self.definitions[reference]
            runtime = {**(_run_block(document).get('env') or {}), **self.working_env}
            try:
                evidence, _ = dependencies.capture(document, self.definitions, self.working_code, runtime_env=runtime,
                                                   exact_settings=self.exact_settings(reference))
            except snapshot.SnapshotError as exc:
                raise _snapshot_error(exc) from None
            evidence['working'] = dependencies.fingerprint([self.code_root, self.working_env])
            self._working[reference] = evidence
        return self._working[reference]

    def proposal(self):
        if self._proposal is None:
            paths = self.state['project'].get('code_paths')
            code, edits = snapshot.proposed(self.code_root, paths, local.home(self.project.project_id),
                                            inspection=True, executed=self.executed, parent_commit=self.parent_commit)
            snapshot.verify_route(self.state['folder'], self.state['code_root'], self.code_root, code.commit)
            self._proposal = code, edits
        return self._proposal

    def dependency_problem(self, reference, recorded):
        """Compare the selected command inputs with what the run used."""
        if recorded.get('scratch'):
            return dependencies.difference(recorded['dependencies'], self.working_inputs(reference), set())
        run = recorded['run_id'] if self.from_plans else None
        if run in self._dependencies:
            return self._dependencies[run]
        code, edits = self.proposal()
        env = recorded.get('env') or {}
        if _run_block(self.definitions[reference]).get('step') == 'annotate':
            env = {key: env.get('TULDOK_ANNOTATE_' + key) for key in ('PYTHONPATH', 'PYTHONSAFEPATH')}
        now, dirty = self.capture(reference, code, edits=edits, runtime_env=env)
        problem = dependencies.difference(recorded['dependencies'], now, dirty)
        if self.from_plans:
            self._dependencies[run] = problem
        return problem

    def capture(self, reference, code, *, edits=None, runtime_env=None):
        """Check every recorded runtime. A successful check also supplies the declared command's sources."""
        if edits is None and runtime_env is None and reference in self._sources:
            archive, evidence = self._sources[reference]
            if archive is code:
                return evidence, set()
        evidence, dirty = dependencies.capture(self.definitions[reference], self.definitions, code,
                                               edits=edits, runtime_env=runtime_env,
                                               exact_settings=self.exact_settings(reference))
        if edits is None and not dirty:
            self._sources[reference] = code, evidence
        return evidence, dirty

    def verify_definitions(self, commit, hashes):
        """Read a given committed manifest and set of definition digests once per inspection."""
        if self._verified_definitions == (commit, hashes):
            return
        state = self.state
        root = state['folder']
        limits = {folder_reader.PROJECT_FILE: folder_reader.PROJECT_LIMIT}
        limits.update({ref + '.json': folder_reader.DEFINITION_LIMIT for ref in hashes})
        entries = snapshot.files_at(root, commit, limits)
        manifest = next(entries)
        if not manifest or documents.decode(manifest[1]) != state['project']:
            raise store.ProjectError('Commit the current project manifest first.', 'stale')
        for ref, digest in hashes.items():
            entry = next(entries)
            if not entry or hashlib.sha256(entry[1]).hexdigest() != digest:
                raise store.ProjectError(f'Save and commit {ref} before reviewing the handoff.', 'stale')
        self._verified_definitions = commit, dict(hashes)

    def committed(self):
        """Replay requires a clean checkout even when status tolerated unrelated edits."""
        paths = self.state['project'].get('code_paths')
        if self._proposal is None or self._proposal[1] is not None:
            code = snapshot.prepare(self.code_root, paths, home=local.home(self.project.project_id),
                                    inspection=True)
        else:
            code, _ = self._proposal
            if self.code_root != _code_root(self.project) or snapshot.head(self.code_root) != code.commit:
                raise snapshot.SnapshotError('Source changed during review. Review the project again.', 'stale')
            snapshot.require_clean(self.code_root, code.prefix, paths)
        snapshot.verify_route(self.state['folder'], self.state['code_root'], self.code_root, code.commit)
        return code


def _target_runs(project, targets, plans=None):
    """Only successful committed runs for the named targets. No dependency or file checks."""
    query = """SELECT r.id, r.plan_id, r.reference, r.subject, r.commit, r.finished_at, p.current
               FROM {schema}.runs r LEFT JOIN {schema}.products p ON p.run_id = r.id
               WHERE r.reference = ANY(%s) AND r.state = 'succeeded' AND NOT r.scratch"""
    if plans is not None:
        return project._execute(query + ' AND r.plan_id = ANY(%s)', (targets, plans)).fetchall()
    return project._execute(query + ' ORDER BY r.finished_at DESC NULLS LAST, r.id', (targets,))


def build_history(project, targets):
    """Group candidates by plan in order of latest completion. A plan may cover only part of a study."""
    plans = {}
    for run, plan, ref, subject, commit, finished, current in _target_runs(project, targets):
        if plan not in plans:
            stamp = finished.astimezone(datetime.timezone.utc).isoformat() if finished else None
            plans[plan] = dict(plan_id=plan, finished_at=stamp, commit=commit, runs=[])
        plans[plan]['runs'].append(dict(run=run, reference=ref, subject=subject, current=current))
    return list(plans.values())


def _product_rows(inspection, scope, targets):
    """Current products, or explicit local target runs and their exact recorded inputs."""
    project = inspection.project
    query = """SELECT p.run_id, p.reference, p.subject, p.outputs, r.scratch, r.commit, r.definition,
                      r.settings, r.inputs, r.state, r.annotations, p.directory, r.environment,
                      CASE WHEN r.state = 'adopted' THEN r.bytes ELSE p.directory_bytes END,
                      p.content_sha256, p.source_sha256, r.dependencies, r.measurements_sha256,
                      r.measurement_identity, r.env, r.finished_at, p.current
               FROM {schema}.products p JOIN {schema}.runs r ON r.id = p.run_id"""
    if not inspection.from_plans:
        return definition_rows.kept(
            project._connection, project.schema, ('products', 'runs'), ('current products', frozenset(scope)),
            lambda: project._execute(query + ' WHERE p.current AND p.reference = ANY(%s)', (list(scope),)).fetchall())
    # Select roots only for the requested panels. Follow input IDs, never the
    # most recent run of a prerequisite, even if it has the same definition.
    roots = _target_runs(project, targets, inspection.from_plans)
    if ({row[1] for row in roots} != set(inspection.from_plans)
            or {row[2] for row in roots} != set(targets)):
        raise store.ProjectError('Choose local plans with committed runs for the selected targets. '
                                 'Check plan_id in tu runs PROJECT --json.', 'not-found')
    chain = """WITH RECURSIVE selected(id) AS (
                   SELECT unnest(%s::text[])
                   UNION
                   SELECT item.value ->> 'run_id' FROM selected s
                   JOIN {schema}.runs parent ON parent.id = s.id
                   CROSS JOIN LATERAL jsonb_each(CASE WHEN jsonb_typeof(parent.inputs) = 'object'
                                                      THEN parent.inputs ELSE '{{}}'::jsonb END) item
                   WHERE parent.reference = ANY(%s)
               ) """
    return project._execute(chain + query + ' JOIN selected ON selected.id = r.id WHERE p.reference = ANY(%s)',
                            ([row[0] for row in roots], list(scope), list(scope)))


def status(project, *, reproduction_targets=(), recover=False, focus=(), inspection=None, case_subjects=()):
    """{reference: {state, causes, scratch, adopted, subjects}} for every dataset, recipe, step and benchmark with runs or products.

    With targets, verify just their input chains. Use focus for ordinary
    status and reproduction_targets for a plan or a comparison.

    state is running, built, out-of-date or failed (section 5); a definition
    absent from the result has none of them. causes are sentences saying why
    it is out of date or failed. For a benchmark, subjects maps each subject
    that would run to its own {state, causes, run_id}. A definition whose
    intact current product was adopted (adoption.py) is built and adopted.
    A subject whose recipe has a
    current product would run even when the recipe's label holds it. In
    assessed and recovery target chains a scratch or adopted input cannot prove a rebuild.

    Only case inspection requests a subset of one benchmark. Its result
    describes those subjects and cannot certify the whole benchmark.
    """
    connection, schema = project._connection, project.schema
    if connection.execute(_q(schema, 'SELECT NOT EXISTS (SELECT 1 FROM {schema}.runs)')).fetchone()[0]:
        return {}
    reap_orphans(connection, schema)
    inspection = inspection or Inspection(project)
    definitions = inspection.definitions
    # Restrict graph traversal only. Keep the complete definitions on the
    # inspection for code, settings and measured input identity checks.
    if case_subjects:
        benchmark, = reproduction_targets
        document = definitions[benchmark]
        selected = [item for item in _subjects(document) if item['name'] in case_subjects]
        definitions = {**definitions, benchmark: dict(document, subjects=selected)}
    targets = [*focus, *reproduction_targets]
    scope = _input_chain(definitions, targets) if targets else definitions
    reproduce = _reproduction_inputs(definitions, reproduction_targets, recover)
    current = {}
    recorded = {}
    for (run_id, reference, subject, outputs, scratch, commit, definition, settings, inputs, state,
         read, directory, environment, size, digest, source_digest, evidence, measurements, identity,
         env, finished_at, is_current) in _product_rows(inspection, scope, targets):
        if case_subjects and reference == benchmark and subject not in case_subjects:
            continue
        if inspection.from_plans:
            if (reference, subject) in current:
                raise store.ProjectError(f'Multiple runs for {reference}. Select unambiguous local plans.', 'invalid')
            if state != 'succeeded' or scratch or not commit:
                raise store.ProjectError(f'Choose a successful committed build of {reference}.', 'stale')
        if state == 'succeeded' and not scratch:
            recorded[run_id] = reference, definition, evidence, inputs, read, source_digest, commit
        current[reference, subject] = {'run_id': run_id, 'reference': reference, 'subject': subject, 'identity': identity,
                                       'current': is_current, 'state': state,
                                       'outputs': outputs, 'scratch': scratch, 'commit': commit,
                                       'definition': definition, 'settings': settings, 'inputs': inputs,
                                       'adopted': state == ADOPTED, 'annotations': read,
                                       'directory': directory, 'environment': environment, 'bytes': size,
                                       'content_sha256': digest, 'source_sha256': source_digest, 'dependencies': evidence,
                                       'measurements': measurements, 'env': env, 'finished_at': finished_at}
    latest = {reference: (run_id, state, problem) for reference, run_id, state, problem in connection.execute(_q(
        schema, '''SELECT DISTINCT ON (reference) reference, id, state, problem FROM {schema}.runs
                   ORDER BY reference, queued_at DESC, id''')).fetchall()}
    active = {reference for (reference,) in connection.execute(_q(
        schema, 'SELECT DISTINCT reference FROM {schema}.runs WHERE state = ANY(%s)'), (list(ACTIVE),))}
    commits = {p['commit'] for p in current.values() if not p['scratch'] and p['commit']}
    if not case_subjects:
        changes = inspection.changes(commits)
    # A product whose sizes are already wrong is refused unread, so its files are not read ahead either.
    inspection.ahead = integrity.ReadAhead(product['directory'] for product in current.values()
                                           if product['content_sha256'] and not _shape_problem(product))
    missing = {key: reason for key, product in current.items() if (reason := inspection.product_problem(product))}
    if case_subjects:
        changes = inspection.case_changes(commits)
    inspection.products = current
    inspection.product_problems = missing
    held = graph.states(definitions, {ref: 'built' for (ref, subject), product in current.items()
                                      if not subject and (ref, subject) not in missing
                                      and not (ref in reproduce and product['adopted'])})
    line_files = _LineFiles(inspection.state['folder'], inspection.code_root) if current else None

    found = {}
    out_of_date = set()

    def judge(reference, document, subject=None):
        key = reference, subject['name'] if subject else ''
        product = current.get(key)
        if product is None:
            return None
        causes = [missing[key]] if key in missing else []
        if product['adopted'] or causes:
            if reference in reproduce and product['adopted']:
                causes.append('it was adopted from external files')
            state = 'out-of-date' if causes else 'built'
            if causes and held[reference] in ('cannot-rebuild', 'needs-work'):
                state = 'failed'  # graph.states preserves the original blocking reason
            return {'state': state, 'causes': causes, 'run_id': product['run_id'],
                    'scratch': product['scratch'], 'adopted': product['adopted']}
        product = {**product, 'subject_document': subject}
        causes = _own_causes(reference, product, current, changes, inspection, reproduce=reference in reproduce)
        if reference in reproduce and not product['outputs'] and product['bytes'] is None:
            causes.append('the output directory size was not recorded by this earlier build')
        if subject and ('assessment' in document or product['measurements'] or (recover and reference in reproduce)):
            benchmark = documents.parse_reference(reference)[1]
            if (not product['measurements'] or product['measurements'] !=
                    inspection.measurements.digest(benchmark, subject['name'])):
                causes.append('its local measurements changed or are not linked to this run. Rebuild this subject')
            elif not causes and not product['scratch']:
                identity = _measurement_identity(project, product, line_files, known=recorded)
                if product['identity'] != identity or (reference in reproduce and ':' not in identity):
                    causes.append('its measured input evidence is missing or inconsistent. Rebuild this subject')
        if product['annotations'] is not None or step_tasks(document):
            causes += line_files.causes(document, product)
        for key, used in _uses(document, subject).items():
            if used in out_of_date and not any(cause.startswith(_input_words(key, used)) for cause in causes):
                causes.append(f'{_input_words(key, used)} is out of date')
        return {'state': 'out-of-date' if causes else 'built', 'causes': causes, 'run_id': product['run_id'],
                'scratch': product['scratch'], 'adopted': False}

    for reference in graph.order(definitions):
        if reference not in scope or _kind(reference) not in BUILT_KINDS:
            continue
        document = definitions[reference]
        if _kind(reference) == 'benchmark':
            subjects = {subject['name']: judge(reference, document, subject)
                        for subject in runnable_subjects(document, held)}
            judged = {name: item for name, item in subjects.items() if item is not None}
            entry = {'subjects': {name: item or {'state': 'not-built', 'causes': [], 'run_id': None, 'scratch': False}
                                  for name, item in subjects.items()},
                     'scratch': any(item['scratch'] for item in judged.values()), 'adopted': False}
            if not subjects or not judged:
                entry.update(state=None, causes=[])
            elif len(judged) == len(subjects) and all(item['state'] == 'built' for item in judged.values()):
                entry.update(state='built', causes=[])
            else:
                causes = [f'subject {name} is not built' if item is None else f'subject {name}: {cause}'
                          for name, item in subjects.items() if item is None or item['state'] != 'built'
                          for cause in ([None] if item is None else item['causes'])]
                entry.update(state='out-of-date', causes=causes)
        else:
            judged = judge(reference, document)
            entry = {'subjects': None, 'run_id': judged and judged['run_id'], 'scratch': bool(judged and judged['scratch']),
                     'adopted': bool(judged and judged['adopted']),
                     'state': judged and judged['state'], 'causes': judged['causes'] if judged else []}
            # Activity can change below without erasing a previously published product.
            if judged and _kind(reference) == 'recipe':
                finished = current[reference, '']['finished_at']
                if finished is not None and not judged['adopted']:
                    entry['product_finished_at'] = finished.astimezone(datetime.timezone.utc).isoformat()
        if entry['state'] is None and reference in latest and latest[reference][1] in ENDED_BADLY:
            run_id, state, problem = latest[reference]
            if _kind(reference) == 'recipe' and reference not in active:
                entry['failed_run'] = run_id
            entry.update(state='failed', causes=[f'its last run {_short(run_id)} ended {state}'
                                                 + (f': {problem}' if problem else '')])
        if reference in active:
            entry['state'] = 'running'
            entry['causes'] = ['it is being built now']
        if entry['state'] in ('out-of-date', 'failed') or (reference in reproduce and entry['state'] == 'running'):
            out_of_date.add(reference)
        if entry['state'] is not None:
            found[reference] = entry
    if reproduction_targets:
        inspection.reproduction = found
    return found


def local_states(project, focus=(), *, checked=None):
    """Project the build state into graph labels, optionally from this same locked read."""
    entries = status(project, focus=focus) if checked is None else checked
    return {reference: entry['state'] for reference, entry in entries.items()}


# ------------------------------------------------------------------ listings

def _listing_filter(project, reference, column):
    """Use one visibility decision before limiting runs or selecting current products."""
    if reference is None:
        return f'{column} {store._NOT_REMOVED_SQL}', ()
    if not documents.is_name(reference):
        return f'{column} = %s AND {column} {store._NOT_REMOVED_SQL}', (reference,)
    # A bare name already excludes pending removals during resolution.
    rows = project._execute(f'SELECT {store._REFERENCE_SQL} FROM {{schema}}.definitions '
                            'WHERE name = %s AND NOT removed ORDER BY directory', (reference,)).fetchall()
    if len(rows) > 1:
        choices = [row[0] for row in rows]
        raise store.ProjectError(f'Use a full reference for {reference}. Choose from ' + ', '.join(choices) + '.',
                                 'ambiguous', references=choices)
    return (f'{column} = %s', (rows[0][0],)) if rows else (None, ())


def runs(project, reference=None, *, limit=None, summary=False):
    """The runs, newest first, as dicts (after marking orphaned ones unknown)."""
    reap_orphans(project._connection, project.schema)
    columns = _RUN_SUMMARY if summary else _RUN_COLUMNS
    selection, parameters = _listing_filter(project, reference, 'reference')
    if not selection:
        return []
    query = 'SELECT ' + ', '.join(columns) + ' FROM {schema}.runs WHERE ' + selection
    query += ' ORDER BY queued_at DESC, id'
    if limit is not None:
        query += ' LIMIT %s'
        parameters += (limit,)
    return [dict(zip(columns, row)) for row in project._execute(query, parameters).fetchall()]


def products(project, reference=None):
    """The current products, by reference and subject: run, size (of the declared outputs, or of the whole directory when none is declared), directory, scratch, adopted."""
    return _products(project, reference, with_digest=False)


def run_products(project, run, *, with_inputs=False, with_digest=False):
    """Start at a specific product, independent of which runs are current."""
    rid = find_run(project, run)
    rows = _products(project, None, with_digest=with_digest, run_ids=[rid])
    if not rows:
        raise store.ProjectError(f'Run {rid} has no saved product. Inspect its state with tu run.', 'not-found')
    return _including_inputs(project, rows, with_digest) if with_inputs else rows


def _including_inputs(project, rows, with_digest):
    from . import run_lineage

    sources = run_lineage.recorded_sources(project, rows)
    if not sources:
        return rows
    by_id = {p['run_id']: p for p in _products(project, None, with_digest=with_digest, run_ids=sources)}
    seen = {(row['reference'], row['subject']) for row in rows}
    result = list(rows)
    for rid, source in sources.items():
        item = by_id.get(rid)
        if not item or any(item[k] != source[k] for k in ('reference', 'subject', 'commit')):
            raise store.ProjectError(f'Cannot find the recorded product of {rid}.', 'unavailable')
        key = item['reference'], item['subject']
        if key in seen:
            raise store.ProjectError(f"Multiple runs of {item['reference']} need separate exports.", 'invalid')
        seen.add(key)
        result.append(item)
    return result


def benchmark_products(project, reference, *, matching=False, from_plan=None):
    """One named benchmark with the exact recorded dependencies of every selected evaluation."""
    parsed = documents.parse_reference(reference)
    if not parsed or parsed[0] != 'benchmarks':
        raise store.ProjectError('Give a benchmark reference such as benchmarks/score or use --from-run.', 'invalid')
    if matching or from_plan is not None:
        from . import replay
        rows = replay.matching_evaluations(project, reference, from_plan=from_plan)['products']
    else:
        rows = _products(project, reference, with_digest=True)
    if not rows:
        raise store.ProjectError(f'No products for {reference}.', 'not-found')
    return _including_inputs(project, rows, True)


def products_for_copy(project, reference, *, matching=False, from_plan=None, with_lineage=False,
                      from_run=None, with_inputs=False):
    """Capture the run IDs, locations and expected digests together before releasing the project."""
    if from_run is not None:
        products = run_products(project, from_run, with_inputs=with_inputs, with_digest=True)
    elif with_inputs:
        products = benchmark_products(project, reference, matching=matching, from_plan=from_plan)
    elif matching or from_plan is not None:
        from . import replay
        products = replay.matching_evaluations(project, reference, from_plan=from_plan)['products']
    else:
        products = _products(project, reference, with_digest=True)
    selection = project.project_id, _code_root(project), products
    if with_lineage or with_inputs:
        from . import run_lineage
        return *selection, run_lineage.export_inputs(project, products)
    return selection


def _products(project, reference, *, with_digest, run_ids=None):
    if run_ids is None:
        reap_orphans(project._connection, project.schema)
        selection, parameters = _listing_filter(project, reference, 'p.reference')
        if not selection:
            return []
        selection = 'p.current AND ' + selection
    else:
        selection, parameters = 'p.run_id = ANY(%s)', (list(run_ids),)
    query = '''SELECT p.reference, p.subject, p.run_id, p.directory, p.outputs, r.scratch, r.commit, r.finished_at,
                      r.state, r.bytes, p.content_sha256
               FROM {schema}.products p JOIN {schema}.runs r ON r.id = p.run_id
               WHERE ''' + selection
    query += ' ORDER BY p.reference, p.subject'
    found = []
    for (reference_, subject, run_id, directory, outputs, scratch, commit, finished, state,
         run_bytes, digest) in project._execute(query, parameters).fetchall():
        # A product with no declared outputs is its directory as a whole: its size is what the run recorded.
        size = sum(item.get('bytes') or 0 for item in outputs.values()) if outputs else (run_bytes or 0)
        found.append({'reference': reference_, 'subject': subject, 'run_id': run_id, 'directory': directory,
                      'outputs': outputs, 'bytes': size,
                      'scratch': scratch, 'commit': commit, 'finished_at': finished, 'adopted': state == ADOPTED})
        if with_digest:
            found[-1]['content_sha256'] = digest
    return found


# --------------------------------------------------------------- placeholders

class StepProblem(Exception):
    """A step that cannot be started as its definition stands; it fails before anything runs."""


class MissingInput(StepProblem):
    """An estimate command (or the env) names an input that has no current product: the estimate is skipped."""


def fill(text, values):
    """text with every {name} replaced from values; '{{' and '}}' become literal braces.

    The text must follow documents.placeholders' rules (ValueError otherwise);
    a name missing from values raises KeyError with that name.
    """
    documents.placeholders(text)  # the same rules as the checker; raises ValueError on a stray brace
    out, index = [], 0
    while index < len(text):
        char = text[index]
        if char == '{':
            if text.startswith('{{', index):
                out.append('{')
                index += 2
                continue
            end = text.index('}', index + 1)
            out.append(values[text[index + 1:end]])
            index = end + 1
        elif char == '}':
            out.append('}')
            index += 2
        else:
            out.append(char)
            index += 1
    return ''.join(out)


def _fill(text, values, missing, where):
    try:
        return fill(text, values)
    except KeyError as exc:
        name = exc.args[0]
        if name in missing and name.startswith('inputs.'):
            raise MissingInput(f'It needs {{{name}}}, but {missing[name]}.') from None
        if name in missing:
            raise StepProblem(f'{where} uses {{{name}}}, but {missing[name]}.') from None
        raise StepProblem(f'{where} uses {{{name}}}, but {{{name}}} cannot be filled here.') from None
    except ValueError as exc:
        raise StepProblem(f'{where} {exc}.') from None


# -------------------------------------------------------------------- execute

def opened(folder, dsn=None, *, rebind=False, on_conflict=None, wait=None):
    """Admit the folder, importing checked changes before a new operation."""
    return _locked(lambda: store.open_project(folder, dsn=dsn, rebind=rebind, on_conflict=on_conflict), wait)


def finishing(project_id, dsn):
    """Record an existing operation on its original project even if new drafts cannot be opened."""
    return _locked(lambda: store.lock_project(project_id, dsn), None)


@contextmanager
def _locked(acquire, wait):
    deadline = time.monotonic() + (OPEN_WAIT_SECONDS if wait is None else wait)
    while True:
        try:
            project = acquire()
            break
        except store.ProjectError as exc:
            if exc.code != 'busy' or time.monotonic() > deadline:
                raise
            time.sleep(0.2)
    try:
        yield project
    finally:
        project.close()


def _try_gpu_slot(descriptor, account):
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    try:
        # Linux abstract names disappear when the last holder closes. Never listen.
        account.bind(b'\0tuldok-gpu-v1-' + str(os.geteuid()).encode('ascii'))
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        return False
    return True


@contextmanager
def gpu_slot(needed, *, cancel_file=None):
    """Yield both reservation descriptors for the custodian, or None for CPU work."""
    if not needed:
        yield
        return
    home = local.projects_home()
    os.makedirs(home, exist_ok=True)
    descriptor = os.open(os.path.join(home, GPU_LOCK), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW, 0o644)
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as account:
            with ExitStack() as waiting:
                marker = None
                while True:
                    launcher.check_cancel(cancel_file)
                    if _try_gpu_slot(descriptor, account):
                        break
                    if not cancel_file:
                        raise store.ProjectError('The GPU is busy. Wait for the running build or estimate to finish '
                                                 'or stop the serving session, then retry.', 'busy')
                    if marker is None:
                        marker = os.path.join(os.path.dirname(cancel_file), GPU_WAIT)
                        os.close(os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600))
                        waiting.callback(os.unlink, marker)
                    time.sleep(0.1)
            yield descriptor, account.fileno()
    finally:
        os.close(descriptor)


_PLACE_FLAGS = os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC       # a directory to look names up from


def _size(path, *, strict=False):
    if os.path.isfile(path) and not os.path.islink(path):
        return os.lstat(path).st_size
    try:
        place = os.open(path, _PLACE_FLAGS)
    except OSError:
        if strict:
            raise
        return 0
    try:
        return _directory_size(place, strict)
    finally:
        os.close(place)


def _directory_size(place, strict):
    total = 0
    directories = ['.']
    while directories:
        directory = directories.pop()
        try:
            current = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC, dir_fd=place)
        except OSError:
            if strict:
                raise
            continue
        try:
            with os.scandir(current) as listing:
                entries = list(listing)
            for entry in entries:
                try:
                    is_directory = entry.is_dir()
                except OSError:
                    is_directory = False        # such as a link to itself: counted as the link it is
                if not is_directory:
                    try:
                        total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        if strict:
                            raise
                elif not entry.is_symlink():    # a link to a directory is neither entered nor counted
                    directories.append(f'{directory}/{entry.name}')
        except OSError:
            if strict:
                raise
        finally:
            os.close(current)
    return total


def _current_product(project, reference, subject='', *, code=None):
    row = project._execute("SELECT p.run_id, p.directory, p.outputs, CASE WHEN r.state = 'adopted' THEN r.bytes "
                           'ELSE p.directory_bytes END, p.content_sha256, p.source_sha256, r.settings, '
                           'r.definition, r.scratch, r.commit, r.state '
                           'FROM {schema}.products p '
                           'JOIN {schema}.runs r ON r.id = p.run_id '
                           'WHERE p.reference = %s AND p.subject = %s AND p.current', (reference, subject)).fetchone()
    if row is None:
        return None
    product = {'run_id': row[0], 'directory': row[1], 'outputs': row[2]}
    if code is not None:
        problem = _product_problem(dict(product, bytes=row[3], content_sha256=row[4],
                                        source_sha256=row[5], settings=row[6], definition=row[7],
                                        scratch=row[8], commit=row[9], adopted=row[10] == ADOPTED), code)
        if problem:
            raise StepProblem(f'Cannot use {reference} because {problem}. Check the plan and rebuild it.')
    return product


class _Build:
    """One execute(): the snapshot, the environments checked so far, and what each step did."""

    def __init__(self, folder, plan, *, extra_env, scratch, dsn, on_event, expect=None, checkpoint_on_interrupt=False):
        self.folder = folder
        self.plan = plan
        if any(scope is not None and scope.get('scratch', False) != scratch
               for scope in (getattr(plan, 'review', None), expect)):
            raise store.ProjectError('The build mode changed. Review a fresh plan.', 'stale')
        self.extra_env = dict(extra_env or {})
        self.scratch = scratch
        self.checkpoint_on_interrupt = checkpoint_on_interrupt
        self.dsn = dsn
        self.on_event = on_event or (lambda kind, item: None)
        self.expect = expect if expect is not None else getattr(plan, 'review', None)
        self.continuation = continuation.approved(plan, self.expect, scratch=scratch, extra_env=extra_env)
        self.parent_commit = (self.continuation or {}).get('parent_commit')
        self.interpreters = dict(getattr(plan, 'interpreters', {}))
        self.code = None
        self.environments = {}   # reference -> runtime, rechecked under the slot for CUDA jobs
        self.gpu_problem = None
        self.plan_id = uuid.uuid4().hex
        self.boot = boot_id()
        self.done = []

    def check_selection(self, project):
        from . import build_requests
        if self.expect is None:
            raise store.ProjectError('Approval evidence is missing. Review a fresh plan.', 'stale')
        if self.continuation != self.expect.get('continuation') or self.continuation != self.plan.get('continuation'):
            raise store.ProjectError('The checkpoint selection changed. Review a fresh plan.', 'stale')
        if self.expect.get('selection') != build_requests.selection(project):
            raise store.ProjectError('The code root or selection changed. Review a fresh plan.', 'stale')
        if not self.scratch and self.code and self.expect.get('commit') and self.code.commit != self.expect['commit']:
            raise store.ProjectError('The approved commit changed. Review a fresh plan.', 'stale')

    def record_plan(self, project):
        approved = self.expect.get('definitions')
        if not isinstance(approved, dict):
            raise store.ProjectError('Definition approval evidence is missing. Review a fresh plan.', 'stale')
        definition_versions.record_plan(project, self.plan_id, self.plan, self.scratch, approved)

    def bind_direct(self, project):
        # Keep the plan reusable. A queued worker already has the owner's
        # original digests and must never replace them with a later reading.
        from . import build_requests
        self.check_selection(project)
        if self.plan.get('gpu_steps'):
            self._gpu_policy()
        self.expect = build_requests.bind_external(project, dict(self.expect))

    def _verify_inputs(self, project, prepared, *, estimate=False, accepting=False):
        """Recheck selected code and the transitive inputs at launch and acceptance."""
        reference = prepared['reference']
        self.check_selection(project)
        verify_archive = self.parent_commit or (accepting and not self.scratch)
        inspection = Inspection(project, executed=self.code if verify_archive else None, parent_commit=self.parent_commit,
                                working_env=self.extra_env if self.scratch and not estimate else None)
        definitions = inspection.definitions
        if accepting:
            chain = _input_chain(definitions, [reference], include_definitions=True)
            project.verify_run_files(self.folder, inspection.state, chain,
                                     working_annotations=prepared['annotations'] if self.scratch else None)
        document = definitions.get(reference)
        if (document is None or inspection.texts[reference] != prepared['definition']
                or dependencies.fingerprint(document) != prepared['document_digest']):
            raise StepProblem(f'{reference} changed. Review a fresh plan and rebuild.')
        if not estimate and (pins := _run_block(document).get('local_inputs')):
            local_inputs.verify(pins, self.extra_env)
        if prepared['environment']:
            runtime = prepared['environment']
            current = environments.show(project, runtime['reference'])
            if any(current.get(field) != runtime[field] for field in ('interpreter', 'found')) or not current['ok']:
                raise StepProblem(f'The environment for {reference} changed. Check it and rebuild.')
        if 'resume' in prepared:
            path, expected = prepared['resume']
            try:
                valid = integrity.tree_digest(path) == expected
            except (OSError, RecursionError):
                valid = False
            if not valid:
                raise StepProblem(f'The partial result for {reference} changed. Retry without the damaged data.')
        if prepared['inline_settings']:
            path = os.path.join(prepared['directory'], SETTINGS_FILE)
            with open(path, 'rb') as handle:
                if handle.read() != prepared['settings'].encode('utf-8'):
                    raise StepProblem(f'The settings used for {reference} changed. Review and rebuild.')
        for path, data in prepared['files'].items():
            with open(path, 'rb') as handle:
                if handle.read() != data:
                    raise StepProblem(f'The inputs staged for {reference} changed. Review and rebuild.')
        if self.scratch:
            problem = inspection.dependency_problem(reference, prepared) if prepared.get('dependencies') else None
        else:
            state = inspection.state
            root = inspection.code_root
            snapshot.verify_route(state['folder'], state['code_root'], root, self.code.commit)
            run = _run_block(document)
            declared_command = (document['kind'] in ('step', 'recipe', 'dataset', 'benchmark')
                                and not run.get('step') and run.get('command') and run.get('sources'))
            if self.parent_commit or (accepting and declared_command):
                # Only a reviewed parent commit allows launch independently of the checkout.
                problem = inspection.dependency_problem(reference, prepared)
            else:
                snapshot.verify_cache(self.code, local.home(project.project_id))
                if snapshot.head(root) != self.code.commit:
                    raise StepProblem(f'The commit of {reference} changed. Review a fresh plan and rebuild.')
                paths = state['project'].get('code_paths')
                dirty = snapshot._changed_tracked(root, paths or ['.'])
                if dirty:
                    raise StepProblem(f'Uncommitted changes to {_named(dirty)}. Review the plan and rebuild.')
                now, _ = dependencies.capture(document, definitions, self.code, estimate=estimate,
                                              exact_settings=inspection.exact_settings(reference))
                problem = dependencies.difference(prepared['dependencies'], now, set())
            if prepared['dependencies']['machine'] != self.expect.get('routing', {}).get(reference):
                raise StepProblem(f'The endpoint settings for {reference} changed. Review a fresh plan.')
        if problem:
            detail = _named(problem) if isinstance(problem, list) else problem
            raise StepProblem(f'{reference} dependencies changed: {detail}. Review a fresh plan.')
        approved_source = self.expect.get('external', {}).get(reference)
        if approved_source and prepared.get('source_sha256') != approved_source:
            raise StepProblem(f'The external source of {reference} changed. Review a fresh plan.')
        if prepared.get('source_sha256'):
            problem = _source_problem(prepared['settings'], prepared['source_sha256'], self.code)
            if problem:
                raise StepProblem(problem)
        inputs = {item['reference']: item['run_id'] for item in prepared['inputs'].values()}
        if inputs:
            states = status(project, focus=list(inputs), inspection=inspection)
            for ref, run_id in inputs.items():
                product = _current_product(project, ref)
                approved = self.expect.get('products', {}).get(ref, run_id)
                entry = states.get(ref, {})
                if not product or product['run_id'] != run_id or approved != run_id or entry.get('state') != 'built':
                    reason = next(iter(entry.get('causes', [])), 'the input changed')
                    raise StepProblem(f'Cannot use {ref} because {reason}. Check the plan and rebuild it.')

    # ------------------------------------------------------------ environment

    def environment(self, project, reference):
        """Check CPU runtimes once. CUDA commands recheck each launch after any GPU wait."""
        if reference in self.environments:
            return self.environments[reference]
        current = environments.show(project, reference)
        if reference in self.interpreters and current['interpreter'] != self.interpreters[reference]:
            raise store.ProjectError(f'The interpreter for {reference} changed after review. Check it again.', 'stale')
        try:
            if current['device'] == 'cuda' and current['ok']:
                # Only commands scheduled now need a check. A reused GPU fit may feed a CPU evaluator.
                if any(not step['resources'].get('gpu') for step in self.plan['steps']
                       if step.get('environment') == reference and step['action'] == 'build'):
                    environments.verify_cpu_metadata(current)
                shown = current  # Every GPU command still verifies the device under its reservation.
            else:
                shown = environments.check(project, reference)
        except store.ProjectError as exc:
            if current['device'] == 'cuda':
                self.gpu_problem = str(exc)
            if exc.code != 'not-set-up':
                raise
            raise store.ProjectError(f'{reference} is not set up on this machine; set it up or connect an '
                                     'interpreter, then build again.', 'not-ready', references=[reference]) from None
        if not shown['ok']:
            if current['device'] == 'cuda':
                self.gpu_problem = 'CUDA environment check failed. ' + ' '.join(shown['problems'])
            raise store.ProjectError(f'{reference} is not ready: its check found '
                                     + '; '.join(shown['problems']) + ' Set it up or connect an interpreter '
                                     'that matches it, then build again.', 'not-ready', references=[reference])
        self.environments[reference] = shown
        return shown

    def _check_cuda(self, prepared):
        if prepared['gpu'] and prepared['environment']:
            runtime = self.environments[prepared['environment']['reference']]
            selected = getattr(self.plan, 'cuda_selection', None)
            if selected and selected != (runtime['reference'], runtime['found'], prepared['env'].get(GPU_VARIABLE)):
                raise StepProblem('The CUDA selection changed after approval. Review the new environment.')
            if runtime['device'] == 'cuda':
                environments.verify_cuda(runtime, prepared['env'])

    def _gpu_policy(self):
        selected = gpu_guard.policy()
        if selected != self.expect.get('gpu_policy'):
            raise store.ProjectError('The local GPU memory policy changed. Review a fresh plan.', 'stale')
        return selected

    def _launch(self, prepared, project_id=None, *, estimate=False, fast_cancel=False, group=None):
        """Check the device under the slot and recheck the exact inputs before starting."""
        cancel = None if estimate else os.path.join(prepared['directory'], launcher.CANCEL_FILE)
        launcher.check_cancel(cancel)
        arguments = dict(argv=prepared['argv'], cwd=self.code.code_root, env=prepared['env'],
                         run_id=prepared['id'], directory=prepared['directory'], limits=prepared['limits'])
        if group is not None:
            if prepared['gpu']:
                raise StepProblem('GPU commands cannot join a parallel CPU group.')
            arguments['on_tick'] = group.tick
        if fast_cancel:
            arguments['fast_cancel'] = True
        if not estimate:
            directory = prepared['directory']
            arguments['env'] = {**prepared['env'], work_budget.VARIABLE: os.path.join(directory, work_budget.FILENAME),
                                work_budget.MEMORY_VARIABLE: os.path.join(directory, work_budget.MEMORY_FILENAME)}
            if not self.scratch and prepared['kind'] == 'recipe':
                arguments['env'][checkpoint_stop.protocol.VARIABLE] = directory
                if self.checkpoint_on_interrupt:
                    arguments.update(checkpoint_on_interrupt=True, fast_cancel=True)
        with gpu_slot(prepared['gpu'], cancel_file=cancel) as reservation, ExitStack() as stack:
            monitor = None
            if prepared['gpu']:
                arguments['reservation_fd'] = reservation
                try:
                    budget = self._gpu_policy()
                except store.ProjectError as error:
                    self.gpu_problem = str(error)
                    raise
                if budget:
                    monitor = gpu_guard.Monitor(budget, prepared['id'])
                    prepared['gpu_report'] = monitor.report
            try:
                if monitor:
                    probe = stack.enter_context(gpu_guard.Probe())
                    monitor.sample(probe, running=False)
                try:
                    self._check_cuda(prepared)
                except (store.ProjectError, StepProblem) as error:
                    self.gpu_problem = str(error)
                    if monitor:
                        monitor.report['stop'] = 'cuda'
                    raise
                if monitor:
                    monitor.sample(probe, running=False)

                def verify():
                    launcher.check_cancel(cancel)
                    with group.lock if group else nullcontext(), opened(self.folder, self.dsn) as project:
                        if project_id is not None and project.project_id != project_id:
                            raise store.ProjectError('The project identity changed before launch. Review a fresh plan.', 'stale')
                        self._verify_inputs(project, prepared, estimate=estimate)

                if monitor:
                    monitor.verify_inputs(probe, verify)
                else:
                    verify()
                launcher.check_cancel(cancel)
                if group and group.interrupted:
                    return launcher.Outcome('cancelled', None, 0.0, 0, _size(prepared['directory']),
                                            problem='Command interrupted before launch.')
                progress = prepared.get('progress')
                if progress:
                    arguments['on_tick'] = progress.observe
                outcome = monitor.run(probe, arguments) if monitor else launcher.run(**arguments)
                if progress:
                    progress.observe()  # The last log may arrive between ticks or before the first one.
            except gpu_guard.Stop as error:
                monitor.report['stop'] = error.code
                self.gpu_problem = str(error)
                raise
            if monitor and monitor.report['stop']:
                self.gpu_problem = str(gpu_guard.Stop(monitor.report['stop']))
            elif prepared['gpu'] and outcome.state == 'failed' and gpu_guard.reported_oom(prepared['directory']):
                self.gpu_problem = gpu_guard.ERRORS['oom']
                if monitor:
                    monitor.report['stop'] = 'oom'
            return outcome

    # ---------------------------------------------------------------- prepare

    def _resolve(self, project, reference, subject, *, estimate=False):
        """Everything a run needs, with the project open: (row values, argv, env, cwd, limits, gpu).

        With estimate, the command is run.estimate.command, the directory is a
        throwaway one under <local home>/estimates/, {output} names a path that
        does not exist, the limits are ESTIMATE_LIMITS, and an input with no
        current product is a problem only when a placeholder names it
        (prepared['skipped'] is then true).
        """
        directory_name, name = documents.parse_reference(reference)
        row = project._execute('SELECT text, document FROM {schema}.definitions '
                               'WHERE directory = %s AND name = %s AND NOT removed', (directory_name, name)).fetchone()
        if row is None:
            raise store.ProjectError(f'There is no definition {reference}.', 'not-found', references=[reference])
        text, document = row
        source = documents.decode(text)
        digest = dependencies.fingerprint(document)
        if digest != dependencies.fingerprint(source):
            # JSONB expands positive exponents. Only a discrepancy needs a storage round trip.
            normalized, = project._execute('SELECT %s::jsonb', (Jsonb(source),)).fetchone()
            if digest != dependencies.fingerprint(normalized):
                raise store.ProjectError(f'{reference} differs from its saved text. Check the definition and rebuild.',
                                         'stale', references=[reference])
        run = _run_block(document)
        if self.expect is not None:
            self._check_expected(project, reference, text, source, subject)
        run_id = uuid.uuid4().hex
        run_directory = os.path.join(local.home(project.project_id), ESTIMATES if estimate else RUNS, run_id)
        output = os.path.join(run_directory, OUTPUT)
        estimate_block = run.get('estimate') if isinstance(run.get('estimate'), dict) else {}
        command = list(estimate_block.get('command') or []) if estimate else list(run.get('command') or [])
        step = None if estimate or not isinstance(run.get('step'), str) else run['step']
        if step is not None:
            command = ['tuldok', step]   # replaced by the step's own argv below
        values, missing, recorded = {'output': output}, {}, {}
        if directory_name == 'benchmarks':
            values[documents.BENCHMARK_NAME] = name

        environment_record = None
        if isinstance(run.get('environment'), str):
            shown = self.environment(project, run['environment'])
            environment_record = {'reference': run['environment'], 'interpreter': shown['interpreter'],
                                  'found': shown['found']}

        prepared = {'id': run_id, 'reference': reference, 'subject': subject['name'] if subject else '',
                    'definition': text, 'document_digest': digest, 'scratch': self.scratch,
                    'settings': None, 'environment': environment_record,
                    'directory': run_directory, 'argv': list(command), 'env': {},
                    'problem': None, 'inputs': recorded, 'skipped': False, 'annotations': None, 'endpoint': None, 'files': {}}
        try:
            if not command:
                raise StepProblem(f'{reference} has no run.estimate.command.' if estimate else
                                  f'{reference} has no run.command, so it cannot be built.')
            for input_name, (used, output_name) in _declared_inputs(document).items():
                product = _current_product(project, used, code=self.code)
                if product is None:
                    missing[f'inputs.{input_name}'] = f'its input {input_name} ({used}) has no current product'
                    if estimate:
                        continue
                    raise StepProblem(f'Its input {input_name} ({used}) has no current product; build it first.')
                path = product['directory']
                if output_name is not None:
                    declared = (product['outputs'] or {}).get(output_name)
                    if declared is None:
                        raise StepProblem(f'Its input {input_name} names the output {output_name} of {used}, '
                                          f'which run {_short(product["run_id"])} did not record.')
                    path = os.path.join(path, declared['path'])
                values[f'inputs.{input_name}'] = path
                recorded[input_name] = {'reference': used, 'run_id': product['run_id'], 'output': output_name}
            if subject is not None:
                values['subject.name'] = subject['name']
                argument = subject.get('argument')
                recipe_values = {}
                if isinstance(subject.get('recipe'), str):
                    product = _current_product(project, subject['recipe'], code=self.code)
                    if product is None:
                        raise StepProblem(f'The recipe {subject["recipe"]} of subject {subject["name"]} has no '
                                          'current product; build it first.')
                    recipe_values['recipe'] = product['directory']
                    recorded[RECIPE_INPUT] = {'reference': subject['recipe'], 'run_id': product['run_id'],
                                              'output': None}
                values['subject'] = (_fill(argument, recipe_values, {}, f'The argument of subject {subject["name"]}')
                                     if isinstance(argument, str) else subject['name'])
            elif estimate:
                for name in ('subject', 'subject.name'):
                    missing[name] = "an estimate is made once for the whole benchmark, not per subject"
            exact = _exact_settings(document, text)
            if 'settings' in run:
                values['settings'] = os.path.join(run_directory, SETTINGS_FILE)
                prepared['settings'] = exact or documents.render_copy(run['settings'])
            elif isinstance(run.get('settings_file'), str):
                values['settings'] = os.path.join(self.code.code_root, run['settings_file'])
                prepared['settings'] = _settings_file_text(self.code.code_root, run['settings_file'])
                if prepared['settings'] is None:
                    raise StepProblem(f'Its settings file {run["settings_file"]} cannot be read in the code '
                                      f'at commit {self.code.commit[:12] or "(none)"}.')
            if self.scratch and not estimate and step is None:
                prepared['dependencies'] = self._working_sources(reference, document, exact)
            elif self.scratch and not estimate and dependencies.split_policy(document):
                prepared['dependencies'] = Inspection(project, working_env=self.extra_env).working_inputs(reference)
            elif not self.scratch:
                prepared['dependencies'], _ = dependencies.capture(
                    document, project._documents(removed=False), self.code, estimate=estimate,
                    runtime_env={**(run.get('env') or {}), **self.extra_env}, exact_settings=exact)
            if step is not None:
                argv = self._step_argv(project, reference, run, step, values, prepared)
            else:
                if not estimate:
                    for key in run.get('local_inputs', {}):
                        if key in self.extra_env:
                            values['env.' + key] = self.extra_env[key]
                argv = [_fill(part, values, missing, f'The command word {part!r}') for part in command]
                argv[0] = self._program(command, argv, environment_record)
            prepared['argv'] = argv
            resources = run.get('resources') if isinstance(run.get('resources'), dict) else {}
            gpu = resources.get('gpu') is True
            env = {key: os.environ[key] for key in PASSED_VARIABLES if key in os.environ}
            env.update(PYTHON_DEFAULTS)
            if not gpu:
                env[GPU_VARIABLE] = ''
            inherited_mask = os.environ.get(GPU_VARIABLE)
            if gpu and inherited_mask is not None:
                env[GPU_VARIABLE] = inherited_mask
            for key, value in (run.get('env') or {}).items():
                env[key] = _fill(value, values, missing, f'The value of env {key}')
            env.update(self.extra_env)
            if gpu and environment_record and environments.cuda_backend(shown['packages']) == 'jax':
                for key, value in environments.JAX_CUDA_ENV.items():
                    if env.setdefault(key, value) != value:
                        raise StepProblem(f'JAX CUDA requires {key}={value}. Remove the override.')
                for key in ('JAX_PLATFORM_NAME', 'JAX_CUDA_VISIBLE_DEVICES', 'JAX_DEFAULT_DEVICE'):
                    if key in env:
                        raise StepProblem(f'Remove {key} and select CUDA_VISIBLE_DEVICES before starting Tuldok.')
            if checkpoint_stop.protocol.VARIABLE in env:
                raise StepProblem(f'{checkpoint_stop.protocol.VARIABLE} is reserved for checkpoint stops.')
            for key in (work_budget.VARIABLE, work_budget.MEMORY_VARIABLE):
                if key in env:
                    raise StepProblem(f'{key} is reserved for private work measurements.')
            if not gpu and env.get(GPU_VARIABLE) not in ('', '-1'):
                raise StepProblem('CUDA_VISIBLE_DEVICES cannot expose a GPU to a CPU step. Remove the override '
                                  'or declare resources.gpu true and review a new plan.')
            if gpu and inherited_mask is not None and env[GPU_VARIABLE] != inherited_mask:
                raise StepProblem('CUDA_VISIBLE_DEVICES differs from the device selection inherited by Tuldok. '
                                  'Remove the step or command-line override and select devices before starting Tuldok.')
            # git archive carries no .git. Only the snapshot owner can supply this identity.
            if self.code.scratch:
                env.pop(COMMIT_VARIABLE, None)
            else:
                env[COMMIT_VARIABLE] = self.code.commit
            if step == 'annotate':
                # The annotator gets its own search options back after the isolated step starts.
                for key in ('PYTHONPATH', 'PYTHONSAFEPATH'):
                    env.pop('TULDOK_ANNOTATE_' + key, None)
                    if key in env:
                        env['TULDOK_ANNOTATE_' + key] = env[key]
            if step is not None:
                # Tuldok's own code first; the snapshot's code (the working directory) never importable.
                env.update(PYTHONSAFEPATH='1', PYTHONPATH=TULDOK_ROOT)
            prepared['env'] = env
            prepared['limits'] = dict(ESTIMATE_LIMITS) if estimate else run_limits.for_run(resources)
            prepared['gpu'] = gpu
        except (StepProblem, snapshot.SnapshotError, local.SettingsError) as exc:
            prepared['problem'] = str(exc)
            prepared['skipped'] = isinstance(exc, MissingInput)
        prepared['outputs'] = run.get('outputs') if isinstance(run.get('outputs'), dict) else {}
        prepared['kind'] = _kind(reference)
        prepared['inline_settings'] = 'settings' in run
        return prepared

    def _working_sources(self, reference, document, exact):
        # The sweep scheduler binds each generated definition before launch.
        # Its approved base recipe supplies the same command, with new inline settings.
        parent = reference
        if self.plan.get('sweep') and document.get('sweep', {}).get('definition') == self.plan['sweep']:
            parent = document['derived_from']
        inputs = self.plan.working_sources.get(parent)
        if not inputs or dependencies.fingerprint(inputs) != self.expect.get('working', {}).get(parent):
            raise StepProblem(f'Working inputs for {reference} lack approval. Review a fresh plan.')
        if parent != reference:
            return dependencies.with_settings(inputs, exact)
        return inputs

    def _program(self, command, argv, environment_record):
        """The program a command runs: the environment's interpreter for python, a file in the code, or one on PATH."""
        if command[0] == 'python':
            if environment_record is None:
                raise StepProblem('The command starts with python but the run names no environment.')
            return environment_record['interpreter']
        if '/' in argv[0]:
            program = os.path.join(self.code.code_root, argv[0])
            if not (os.path.isfile(program) and os.access(program, os.X_OK)):
                raise StepProblem(f'The program {argv[0]} is not an executable file in the code.')
            return program
        program = shutil.which(argv[0], path=os.environ.get('PATH', os.defpath))
        if program is None:
            raise StepProblem(f'The program {argv[0]} was not found on PATH.')
        return program

    def _step_argv(self, project, reference, run, step, values, prepared):
        """The argv of a step Tuldok provides; for a freeze, the line files read and what the step is told of them."""
        if 'settings' not in values:
            raise StepProblem(f'{reference} runs the step {step}, which needs run.settings.')
        argv = [sys.executable, '-m', STEPS_MODULE, step, values['settings'], values['output']]
        if step == 'import':
            settings = run['settings']
            try:
                if os.path.isabs(settings['source']):
                    approved = self.expect.get('external', {}).get(reference)
                    if not approved:
                        raise StepProblem(f'The external source of {reference} lacks approval. Review a fresh plan.')
                    prepared['source_sha256'] = approved
                elif not self.scratch:
                    prepared['source_sha256'] = steps_module.snapshot_import_digest(settings, self.code.code_root)
            except (OSError, steps_module.StepError) as exc:
                raise StepProblem(f'Cannot verify the import source. Check access and retry. {exc}') from exc
            return argv + ['--code', self.code.code_root]
        if step == 'generate':
            return argv + self._generate_argv(project, run, values, prepared)
        if step == 'embed':
            return argv + self._embed_argv(project, reference, run, values, prepared)
        if step == 'select':
            self._records_input(project, run, values, step)
            return argv + ['--records', values['inputs.records']]
        if step == 'annotate':
            return argv + self._annotate_argv(project, reference, run, values, prepared)
        if step != 'freeze':
            raise StepProblem(f'Tuldok provides no step {step!r}; use import, freeze, generate, embed, select or annotate.')
        inputs = _declared_inputs({'run': run})
        used = inputs.get('records', (None, None))[0]
        if 'inputs.records' not in values or used is None:
            raise StepProblem('A freeze reads the records of its input records; declare run.inputs.records.')
        tasks = step_tasks({'run': run})
        if not tasks:
            raise StepProblem('A freeze needs one or more tasks in run.annotations.')
        documents_ = {row[0]: row[1] for row in project._execute(
            f'SELECT {store._REFERENCE_SQL}, document FROM {{schema}}.definitions '
            f'WHERE NOT removed AND {store._REFERENCE_SQL} = ANY(%s)', ([*tasks, used],)).fetchall()}
        described, read = [], {}
        for task in tasks:
            document = documents_.get(task)
            if document is None:
                raise StepProblem(f'Its task {task} does not exist.')
            if document.get('dataset') != used:
                raise StepProblem(f'Its task {task} annotates {document.get("dataset")}, not its input {used}.')
            name = documents.parse_reference(task)[1]
            file = f'{folder_reader.ANNOTATIONS}/{name}{folder_reader.LINES_SUFFIX}'
            blob, data = self._line_file(project, file)
            digest = None if data is None else hashlib.sha256(data).hexdigest()
            read[task] = {'file': file, 'sha256': digest, 'blob': blob}
            copy = None
            if data is not None:
                copy = os.path.join(prepared['directory'], STEP_LINES, f'{name}{folder_reader.LINES_SUFFIX}')
                prepared['files'][copy] = data
            described.append({'reference': task, 'task': document.get('task'),
                              'vocabulary': document.get('vocabulary') or [], 'lines': copy, 'sha256': digest})
        view = (documents_.get(used) or {}).get('view')
        tasks_file = os.path.join(prepared['directory'], STEP_TASKS_FILE)
        prepared['files'][tasks_file] = (json.dumps({'tasks': described, 'view': view}, ensure_ascii=False,
                                                    indent=2) + '\n').encode('utf-8')
        prepared['annotations'] = read
        return argv + ['--records', values['inputs.records'], '--tasks', tasks_file]

    def _endpoint_argv(self, prepared, doing='generated'):
        """--endpoint and --report: the machine's Pumas endpoint, which the run's record keeps."""
        try:
            address = local.pumas_endpoint()
        except local.SettingsError as exc:
            raise StepProblem(str(exc)) from None
        if address is None:
            raise StepProblem(f'No Pumas endpoint is set on this machine, so nothing can be {doing}; the owner sets '
                              'one, then build again.')
        prepared['endpoint'] = {'address': address, 'version': None}
        return ['--endpoint', address, '--report', os.path.join(prepared['directory'], STEP_REPORT)]

    def _records_input(self, project, run, values, step):
        """The reference of a step's input records, which must have a product that is not shown through a view."""
        used = _declared_inputs({'run': run}).get('records', (None, None))[0]
        if 'inputs.records' not in values or used is None:
            raise StepProblem(f'A {step} reads the records of its input records; declare run.inputs.records.')
        row = project._execute(f'SELECT document FROM {{schema}}.definitions WHERE NOT removed AND '
                               f'{store._REFERENCE_SQL} = %s', (used,)).fetchone()
        if row is not None and isinstance(row[0], dict) and row[0].get('view') is not None:
            raise StepProblem(f'Its input records ({used}) is shown through a view, and {step} reads only a '
                              "product's records.jsonl or its files.")
        return used

    def _embed_argv(self, project, reference, run, values, prepared):
        """The arguments of an embed: the endpoint, its input, and the facts file (spec-t5.md section 5): the
        input's reference and run, the machine's embedder, and the output of the last run when it failed."""
        argv = self._endpoint_argv(prepared, 'embedded')
        used = self._records_input(project, run, values, 'embed')
        source = _current_product(project, used)
        try:
            machine = local.embedder_settings()
        except local.SettingsError as exc:
            raise StepProblem(str(exc)) from None
        resume = self._resume(project, prepared)
        facts = {'source': {'dataset': used, 'run': source['run_id'] if source else None},
                 'name': documents.parse_reference(used)[1][:64], 'model': machine['model'],
                 'profile': machine['profile'], 'prefix': machine['prefix'], 'resume': resume}
        file = os.path.join(prepared['directory'], STEP_FACTS)
        prepared['files'][file] = (json.dumps(facts, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        return argv + ['--records', values['inputs.records'], '--facts', file]

    def _generate_argv(self, project, run, values, prepared):
        """The arguments of a generate after its settings and output: the machine's endpoint, the report, the input."""
        argv = self._endpoint_argv(prepared)
        used = _declared_inputs({'run': run}).get('prompts', (None, None))[0]
        if used is not None:
            row = project._execute(f'SELECT document FROM {{schema}}.definitions WHERE NOT removed AND '
                                   f'{store._REFERENCE_SQL} = %s', (used,)).fetchone()
            if row is not None and isinstance(row[0], dict) and row[0].get('view') is not None:
                raise StepProblem(f'Its input prompts ({used}) is shown through a view, and generate reads only a '
                                  "product's records.jsonl or its files.")
            argv += ['--records', values['inputs.prompts']]
        return argv

    def _annotate_argv(self, project, reference, run, values, prepared):
        """The arguments of an annotate (spec-t4.md section 4): its input, task, command or endpoint, and resume."""
        used = _declared_inputs({'run': run}).get('records', (None, None))[0]
        tasks = run.get('annotations') if isinstance(run.get('annotations'), list) else []
        if 'inputs.records' not in values or used is None or len(tasks) != 1:
            raise StepProblem('An annotate reads the records of its input records for one task; declare '
                              'run.inputs.records and one task in run.annotations.')
        row = project._execute(f'SELECT document FROM {{schema}}.definitions WHERE NOT removed AND '
                               f'{store._REFERENCE_SQL} = %s', (tasks[0],)).fetchone()
        if row is None or not isinstance(row[0], dict):
            raise StepProblem(f'Its task {tasks[0]} does not exist.')
        if row[0].get('dataset') != used:
            raise StepProblem(f'Its task {tasks[0]} annotates {row[0].get("dataset")}, not its input {used}.')
        task_file = os.path.join(prepared['directory'], STEP_TASKS_FILE)
        prepared['files'][task_file] = (json.dumps({'reference': tasks[0], 'document': row[0]}, ensure_ascii=False,
                                                   indent=2) + '\n').encode('utf-8')
        argv = ['--records', values['inputs.records'], '--task', task_file, '--run-directory', prepared['directory'],
                '--code', self.code.code_root]
        command = list(run.get('command') or [])
        if command:
            filled = [_fill(part, values, {}, f'The command word {part!r}') for part in command]
            filled[0] = self._program(command, filled, prepared['environment'])
            argv += ['--command-json', json.dumps(filled, ensure_ascii=False)]
        else:
            try:
                address = local.pumas_endpoint()
            except local.SettingsError as exc:
                raise StepProblem(str(exc)) from None
            if address is None:
                raise StepProblem('No Pumas endpoint is set on this machine, so the model cannot be asked; the owner '
                                  'sets one, then build again.')
            prepared['endpoint'] = {'address': address, 'version': None}
            argv += ['--endpoint', address]
        resume = self._resume(project, prepared)
        if resume and os.path.isfile(os.path.join(resume, steps_module.ANNOTATED)):
            argv += ['--resume', resume]
        return argv

    def _resume(self, project, prepared):
        if self.scratch:
            return None
        last = project._execute('''SELECT state, directory, definition, dependencies, inputs, partial_sha256
                                   FROM {schema}.runs WHERE reference = %s ORDER BY queued_at DESC LIMIT 1''',
                                (prepared['reference'],)).fetchone()
        if last and last[0] == 'failed' and last[5] and last[2:5] == (
                prepared['definition'], prepared['dependencies'], prepared['inputs']):
            output = os.path.join(last[1], OUTPUT)
            # No live path into another run is handed to a worker. A change
            # while copying invalidates the staged tree, including sidecars.
            staged = os.path.join(prepared['directory'], 'resume')
            try:
                if integrity.tree_digest(output) != last[5]:
                    return None
                shutil.copytree(output, staged, symlinks=True)
                if integrity.tree_digest(staged) == last[5]:
                    prepared['resume'] = staged, last[5]
                    return staged
            except (OSError, RecursionError):
                pass
            shutil.rmtree(staged, ignore_errors=True)
        return None

    def _line_file(self, project, file):
        """(Git blob id or None, bytes or None) of a line file, relative to the project folder, as this build reads it.

        From the build's commit (annotations not committed are not frozen, as
        code is not); a scratch build reads the working tree.
        """
        folder = project._state()['folder']
        if self.code.scratch:
            path = os.path.join(folder, file)
            if not os.path.isfile(path):
                return None, None
            with open(path, 'rb') as handle:
                data = handle.read(annotations.FILE_LIMIT + 1)
            if len(data) > annotations.FILE_LIMIT:
                raise StepProblem(f'{file} is over {annotations.FILE_LIMIT} bytes.')
            return None, data
        try:
            same = snapshot._repository(folder)[0] == snapshot._repository(_code_root(project))[0]
        except snapshot.SnapshotError:
            same = False
        if not same:
            raise StepProblem(f'The project folder is not in the Git repository of the code, so {file} cannot be '
                              f'read from commit {self.code.commit[:12]}; commit it there, or build with scratch.')
        try:
            found = snapshot.file_at(folder, self.code.commit, file, annotations.FILE_LIMIT)
        except snapshot.SnapshotError as exc:
            raise StepProblem(str(exc)) from None
        return found if found is not None else (None, None)

    def _check_expected(self, project, reference, text, source, subject):
        """Refuse (stale) a step when a definition it reads to run is not the text whose SHA-256 expect holds.

        Those are the step's own definition (text, just read), its
        environment and, for a benchmark subject, the subject's recipe.
        """
        run = _run_block(source)
        others = [used for used in (run.get('environment'), (subject or {}).get('recipe')) if isinstance(used, str)]
        others.extend(dependencies.references(source))
        texts = dict(project._execute(f'SELECT {store._REFERENCE_SQL}, text FROM {{schema}}.definitions '
                                      f'WHERE NOT removed AND {store._REFERENCE_SQL} = ANY(%s)', (others,)).fetchall())
        texts[reference] = text
        expected = self.expect.get('definitions') or {}
        for used in [reference, *others]:
            if texts.get(used) is None or _sha256_text(texts[used]) != expected.get(used):
                step = reference + (f' (subject {subject["name"]})' if subject else '')
                raise store.ProjectError(f'{used} is not what the build was approved with, so {step} was not '
                                         'started; ask for the build again.', 'stale', references=[used])

    def _insert(self, project, prepared, state):
        project._execute('''INSERT INTO {schema}.runs (id, reference, subject, plan_id, state, scratch, commit,
                                definition, settings, inputs, environment, argv, env, directory, owner_pid,
                                owner_boot, owner_start_ticks, queued_at, started_at, finished_at, problem, annotations, endpoint,
                                dependencies, continuation)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now(),
                                    CASE WHEN %s = 'running' THEN now() END,
                                    CASE WHEN %s = 'running' THEN NULL ELSE now() END, %s, %s, %s, %s, %s)''',
                         (prepared['id'], prepared['reference'], prepared['subject'], self.plan_id, state,
                          self.code.scratch, self.code.commit, prepared['definition'], prepared['settings'],
                          Jsonb(prepared['inputs']), Jsonb(prepared['environment']) if prepared['environment'] else None,
                          Jsonb(prepared['argv']), Jsonb(prepared['env']), prepared['directory'], os.getpid(),
                          self.boot, launcher.owner_start_ticks(), state, state, prepared['problem'],
                          Jsonb(prepared['annotations']) if prepared['annotations'] is not None else None,
                          Jsonb(prepared['endpoint']) if prepared['endpoint'] is not None else None,
                          Jsonb(prepared['dependencies']) if prepared.get('dependencies') else None,
                          Jsonb(self.continuation) if self.continuation is not None else None))

    # ------------------------------------------------------------------- run

    def run_one(self, reference, subject=None, *, fast_cancel=False, group=None):
        """Run one step (one subject of a benchmark); return the item reported for it."""
        access = group.lock if group else nullcontext()
        with access, opened(self.folder, self.dsn) as project:
            project_id = project.project_id
            prepared = self._resolve(project, reference, subject)
            item = {'reference': reference, 'subject': prepared['subject'], 'run_id': prepared['id'],
                    'directory': prepared['directory']}
            if prepared['problem'] is not None:
                self._insert(project, prepared, 'failed')
                item.update(state='failed', problem=prepared['problem'], seconds=None)
                return item
            if self.continuation is not None:
                continuation.prepare(project, prepared, self.continuation)
            os.makedirs(os.path.join(prepared['directory'], OUTPUT))
            if prepared['inline_settings']:
                with open(os.path.join(prepared['directory'], SETTINGS_FILE), 'w', encoding='utf-8') as handle:
                    handle.write(prepared['settings'])
            for path, data in prepared['files'].items():
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, 'xb') as handle:
                    handle.write(data)
            self._insert(project, prepared, 'running')
        try:
            self.on_event('start', item)
            if group:
                group.prepared()
            if 'checkpoint' in prepared:
                continuation.stage(prepared, os.path.join(prepared['directory'], OUTPUT))
            outcome = self._launch(prepared, project_id, fast_cancel=fast_cancel, group=group)
        except launcher.CancelledBeforeLaunch:
            outcome = launcher.Outcome('cancelled', None, 0.0, 0, _size(prepared['directory']),
                                       problem='No command started.')
            started_problem = None
        except Exception as exc:  # launcher.run raises only before the command has started
            outcome = launcher.Outcome('failed', None, 0.0, 0, _size(prepared['directory']))
            started_problem = str(exc) or f'The command could not be started ({type(exc).__name__}).'
        except BaseException:
            with access, finishing(project_id, self.dsn) as project:
                project._execute("UPDATE {schema}.runs SET state = 'unknown', finished_at = now(), "
                                 "problem = 'The build was interrupted while the command ran.' "
                                 "WHERE id = %s AND plan_id = %s AND state = 'running'",
                                 (prepared['id'], self.plan_id))
            raise
        else:
            started_problem = self.gpu_problem if outcome.state == 'failed' else None
            if not started_problem and not self.scratch and prepared['kind'] == 'recipe':
                directory = prepared['directory']
                outcome = checkpoint_stop.check_exit(outcome, directory, os.path.join(directory, OUTPUT), prepared['id'],
                                                     disk_bytes=prepared['limits']['disk_bytes'])
            if 'checkpoint' in prepared:
                try:
                    continuation.verify_stage(prepared)
                except store.ProjectError as exc:
                    if outcome.state == 'succeeded':
                        started_problem = str(exc)
        try:
            with access, finishing(project_id, self.dsn) as project:
                state, problem = self._finish(project, prepared, outcome, started_problem)
        finally:
            if 'resume' in prepared:
                shutil.rmtree(prepared['resume'][0], ignore_errors=True)
            if 'staged_checkpoint' in prepared:
                shutil.rmtree(prepared['staged_checkpoint'], ignore_errors=True)
        item.update(state=state, problem=problem, seconds=outcome.seconds)
        return item

    def _finish(self, project, prepared, outcome, problem):
        """Check the outputs, import results, record the run's end and its product; (state, problem)."""
        if not project._execute("SELECT 1 FROM {schema}.runs WHERE id = %s AND plan_id = %s AND state = 'running'",
                                (prepared['id'], self.plan_id)).fetchone():
            raise store.ProjectError('This run is no longer active. Check its history.', 'stale')
        state = 'failed' if problem else outcome.state
        output = os.path.join(prepared['directory'], OUTPUT)
        outputs, results_text = {}, None
        if problem is None:
            own = _outcome_problem(outcome, prepared)
            problem = ' '.join(part for part in (outcome.problem, own) if part) or None
        source_digest = prepared.get('source_sha256')
        partial = None
        if (state == 'failed' and not self.scratch
                and documents.decode(prepared['definition'])['run'].get('step') in ('annotate', 'embed')):
            try:
                self._verify_inputs(project, prepared, accepting=True)
                partial = integrity.tree_digest(output)
            except (StepProblem, snapshot.SnapshotError, local.SettingsError, store.ProjectError, OSError, RecursionError):
                pass  # Never offer an unverifiable partial result to a later command.
        if state == 'succeeded':
            try:
                self._verify_inputs(project, prepared, accepting=True)
            except (StepProblem, snapshot.SnapshotError, local.SettingsError, store.ProjectError, OSError) as exc:
                state, problem = 'failed', str(exc)
        if 'checkpoint' in prepared:
            try:
                if not prepared.get('stage_checked'):
                    raise store.ProjectError('The staged checkpoint was not verified.', 'stale')
                continuation.record_confirmation(prepared, output)
            except store.ProjectError as exc:
                # Preserve a cancellation, timeout or command error in the run's own status.
                if state == 'succeeded':
                    state, problem = 'failed', str(exc)
        if state == 'succeeded':
            try:
                digest = integrity.tree_digest(output)
            except (OSError, RecursionError):
                state, problem = 'failed', 'Cannot verify output content. Check permissions, links and active writers.'
        if state == 'succeeded':
            for name, declared in prepared['outputs'].items():
                path = os.path.join(output, declared['path'])
                if not os.path.exists(path):
                    state, problem = 'failed', f'The declared output {name} ({declared["path"]}) was not written.'
                    break
                outputs[name] = {'path': declared['path'], 'role': declared['role'], 'bytes': _size(path)}
                if declared['role'] == 'results' and prepared['kind'] == 'benchmark':
                    with open(path, 'rb') as handle:
                        results_text = handle.read(result_rows.VALUES_LIMIT + 1)
        if state == 'succeeded' and results_text is not None:
            values, problem = checked_results(project, results_text, prepared, outputs)
            if problem is not None:
                state = 'failed'
        work_report = None
        memory_report = work_budget.capture_memory(prepared['directory']) if outcome.exit_status is not None else None
        if state == 'succeeded':
            work_report = work_budget.capture(prepared['directory'], outcome.seconds, prepared['gpu'],
                                              lambda: _size(output, strict=True))
        with project._connection.transaction():
            if state == 'succeeded':
                if results_text is not None:
                    result_rows.record_managed(project._connection, project.schema, values, prepared['id'])
                    measurements = result_rows.Measurements(project).digest(values.benchmark, values.subject)
                    identity = _measurement_identity(project, prepared, _LineFiles(project._state()['folder']))
                    project._execute('UPDATE {schema}.runs SET measurements_sha256 = %s, measurement_identity = %s '
                                     'WHERE id = %s', (measurements, identity, prepared['id']))
                if self.parent_commit:
                    publish = _current_product(project, prepared['reference'], prepared['subject']) is None
                else:
                    project._execute('UPDATE {schema}.products SET current = false '
                                     'WHERE reference = %s AND subject = %s AND current',
                                     (prepared['reference'], prepared['subject']))
                    publish = True
                project._execute('INSERT INTO {schema}.products (run_id, reference, subject, directory, outputs, '
                                 'directory_bytes, content_sha256, source_sha256, current) '
                                 'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)',
                                 (prepared['id'], prepared['reference'], prepared['subject'], output, Jsonb(outputs),
                                  None if outputs else _size(output), digest, source_digest, publish))
            project._execute('''UPDATE {schema}.runs SET state = %s, finished_at = now(), exit_status = %s,
                                    seconds = %s, bytes = %s, strays = %s, problem = %s, partial_sha256 = %s,
                                    work_report = %s, memory_report = %s WHERE id = %s''',
                             (state, outcome.exit_status, outcome.seconds, outcome.bytes, outcome.strays, problem, partial,
                              Jsonb(work_report) if work_report else None, Jsonb(memory_report) if memory_report else None,
                              prepared['id']))
            if prepared.get('endpoint') is not None:
                project._execute('UPDATE {schema}.runs SET endpoint = %s WHERE id = %s',
                                 (Jsonb(_endpoint_report(prepared)), prepared['id']))
            if 'gpu_report' in prepared:
                project._execute('UPDATE {schema}.runs SET gpu_report = %s WHERE id = %s',
                                 (Jsonb(prepared['gpu_report']), prepared['id']))
            if 'restoration' in prepared:
                project._execute('UPDATE {schema}.runs SET restoration = %s WHERE id = %s',
                                 (Jsonb(prepared['restoration']), prepared['id']))
        return state, problem


def _endpoint_report(prepared):
    """{address, version} of the endpoint a generate asked: the version as its report file says, when it does."""
    found = dict(prepared['endpoint'])
    try:
        with open(os.path.join(prepared['directory'], STEP_REPORT), 'rb') as handle:
            reported = json.loads(handle.read(REPORT_LIMIT + 1)[:REPORT_LIMIT])
    except (OSError, ValueError):
        return found
    version = reported.get('version') if isinstance(reported, dict) else None
    if isinstance(version, str) and 0 < len(version) <= 128 and version.isprintable():
        found['version'] = version
    return found


def outputs_path(outputs):
    return next((item['path'] for item in outputs.values() if item['role'] == 'results'), '')


def checked_results(project, text, prepared, outputs, *, definitions=None):
    """Check a managed values file against its actual benchmark and subject."""
    path = outputs_path(outputs)
    found, problems = project._check_values(text, path=path, definitions=definitions)
    messages = [f'{problem.pointer or "-"}: {problem.message}' for problem in problems]
    if found is not None:
        name = documents.parse_reference(prepared['reference'])[1]
        if found.benchmark != name:
            messages.append(f'/benchmark: the file is for benchmark {found.benchmark!r}, not {name!r}.')
        if found.subject != prepared['subject']:
            messages.append(f'/subject: the file is for subject {found.subject!r}, not {prepared["subject"]!r}.')
    if not messages:
        return found, None
    shown = '; '.join(messages[:PROBLEMS_SHOWN]) + (f'; and {len(messages) - PROBLEMS_SHOWN} more'
                                                     if len(messages) > PROBLEMS_SHOWN else '')
    return None, f'The results file {path} was refused: {shown}'


def _outcome_problem(outcome, prepared):
    logs = os.path.join(prepared['directory'], 'stderr.log')
    if outcome.state == 'succeeded':
        return None
    if outcome.state == 'failed':
        return f'The command exited with status {outcome.exit_status}; see {logs}.'
    if outcome.state == 'timed-out':
        text = f'It ran past its wall-time limit of {prepared["limits"]["wall_seconds"] / 3600:.3g} h and was stopped.'
        if run_limits.CHECKPOINT_MARGIN in prepared['limits']:
            text += (' The scheduled checkpoint stop did not finish in time. Verify available checkpoints, '
                     'check trainer support and allow more time for the next save.')
        return text
    if outcome.state == 'over-disk':
        return f'Its run directory grew past its disk limit of {prepared["limits"]["disk_bytes"] / run_limits.GB:.3g} GB.'
    if outcome.state == 'cancelled':
        if outcome.exit_status == 0 and os.path.lexists(os.path.join(prepared['directory'], checkpoint_stop.protocol.REQUEST)):
            return 'The trainer exited without confirming the requested checkpoint. It was cancelled.'
        return 'It was cancelled.'
    return None if outcome.problem else 'The command outcome is unknown.'


def _snapshot_error(exc):
    return store.ProjectError(str(exc), exc.code, files=exc.files)


def _reserve_code(project, scratch, *, parent_commit=None):
    state = project._state()
    paths = (store._read_project_file(state['folder']) or {}).get('code_paths')
    root = _code_root(project, state=state)
    home = local.home(project.project_id, create=True)
    try:
        materialize = snapshot.reserve(root, paths, home=home, scratch=scratch, parent_commit=parent_commit)
    except snapshot.SnapshotError as exc:
        raise _snapshot_error(exc) from None

    def verified():
        try:
            return materialize()
        except snapshot.SnapshotError as exc:
            raise _snapshot_error(exc) from None
    return verified


def execute(project_folder, plan, *, confirm, extra_env=None, scratch=False, dsn=None, on_event=None, expect=None,
            stop=None, evaluation_jobs=1, recipe_jobs=1, with_products=False, checkpoint_on_interrupt=False):
    """Run the build steps of plan (plan.build_plan's result) in order; return what was done.

    Refuses (ProjectError, before confirm is called) a plan with a blocked
    target (code blocked), with a step another build is running (running), or
    whose code cannot be prepared (the SnapshotError's code, with its files:
    dirty, not-in-git, ...). confirm(plan) must return true to go on;
    otherwise nothing is run or written and confirmed is false. The build
    stops at the first step that does not succeed, and at an environment that
    is not ready (ProjectError not-ready). on_event(kind, item) is called with
    'start' before each command and 'end' after each step.

    For a build request (spec-m7.md section 4): expect is the request's
    covers. After the code is prepared, a commit other than expect['commit']
    (when that is not None) is refused (stale) before confirm is called; before
    each step, a definition it reads to run (its own, its environment, a
    benchmark subject's recipe) whose text does not have the SHA-256 in
    expect['definitions'] stops the build with ProjectError stale, naming it.
    stop() is called before each step (each subject of a benchmark); when it
    returns true the build ends there with ok false. Without them nothing
    differs.

    A direct committed build can request concurrent CPU recipes or evaluations. Each group
    drains before the next one. Start callbacks may run on worker threads.

    checkpoint_on_interrupt gives an active, registered foreground recipe
    up to ten seconds to save after SIGINT. Another interrupt cancels it.

    A launched sweep also returns sweep_run, the ID for inspecting its trial outcomes.
    With with_products=True a successful ordinary foreground build includes
    the products by the exact run IDs selected or produced, even on reuse.
    Returns {plan_id, confirmed, ok, steps: [{reference, subject, run_id,
    state, problem, seconds}], skipped: [references already built]}.
    """
    folder = os.fspath(project_folder)
    from . import plan as planning
    if with_products and not isinstance(plan, planning.ReviewedPlan):
        raise store.ProjectError('Use a local reviewed plan to return build products.', 'invalid')
    if type(evaluation_jobs) is not int or not 1 <= evaluation_jobs <= 4:
        raise store.ProjectError('Choose 1 to 4 CPU evaluation jobs.', 'invalid')
    from . import cpu_jobs
    if type(recipe_jobs) is not int or not 1 <= recipe_jobs <= 4:
        raise store.ProjectError('Choose 1 to 4 CPU recipe jobs.', 'invalid')
    if type(checkpoint_on_interrupt) is not bool:
        raise store.ProjectError('Choose true or false for checkpoint on interrupt.', 'invalid')
    if checkpoint_on_interrupt and (scratch or recipe_jobs != 1 or plan.get('sweep') or stop is not None
                                    or threading.current_thread() is not threading.main_thread()):
        raise store.ProjectError('Use checkpoint on interrupt for a committed foreground build with one recipe '
                                 'job and no sweep.', 'invalid')
    if recipe_jobs > 1 and plan.get('continuation'):
        raise store.ProjectError('Use one recipe job for checkpoint continuation.', 'invalid')
    if evaluation_jobs > 1 or recipe_jobs > 1:
        if scratch or expect is not None or stop is not None or plan.get('sweep'):
            raise store.ProjectError('Use parallel CPU jobs only for direct committed builds without sweeps.', 'invalid')
        cpu_jobs.require_foreground()
    planning.require_build_mode(recover=plan.get('recover', False), scratch=scratch)
    planning.require_unblocked(plan)
    to_build = [step for step in plan['steps'] if step['action'] == 'build']
    running = [step['reference'] for step in to_build if step['state'] == 'running']
    if running:
        raise store.ProjectError('Another build is running ' + ', '.join(running) + '; wait for it to end.',
                                 'running', references=running)
    build = _Build(folder, plan, extra_env=extra_env, scratch=scratch, dsn=dsn, on_event=on_event, expect=expect,
                   checkpoint_on_interrupt=checkpoint_on_interrupt)
    if plan.get('sweep'):
        from . import sweeps
        if build.expect is not None and not build.expect.get('commit') and not scratch:
            with opened(folder, dsn) as project:
                build.expect['commit'] = snapshot.head(_code_root(project))
        if not confirm(plan):
            return {'plan_id': build.plan_id, 'confirmed': False, 'ok': False, 'steps': [], 'skipped': []}
        if expect is None:
            with opened(folder, dsn) as project:
                build.bind_direct(project)
        return sweeps.execute(folder, plan, extra_env=extra_env, scratch=scratch, dsn=dsn,
                              on_event=on_event, expect=build.expect, stop=stop)
    if to_build:
        with opened(folder, dsn) as project:
            if build.parent_commit:
                continuation.parent_checkpoint(project, to_build[0]['reference'], build.continuation)
            materialize = _reserve_code(project, scratch, parent_commit=build.parent_commit)
        build.code = materialize()
        approved = (build.expect or {}).get('commit') if not scratch else None
        if approved is not None and build.code.commit != approved:
            raise store.ProjectError(f'The code is at commit {build.code.commit[:12] or "(none)"}, not at '
                                     f'{approved[:12]} as approved; ask for the build again.', 'stale')
    result = {'plan_id': build.plan_id, 'confirmed': False, 'ok': False, 'steps': build.done, 'skipped': []}
    if not confirm(plan):
        return result
    result['confirmed'] = True
    local_inputs.verify_selection(plan['steps'], build.extra_env)
    with opened(folder, dsn) as project:
        if not to_build:
            current = planning.build_plan(project, plan['targets'], recover=plan.get('recover', False),
                                          working_files=scratch, extra_env=extra_env)
            if (current['counts']['build'] or current['blocked_targets']
                    or (scratch and current.review['products'] != build.expect['products'])):
                raise store.ProjectError('Dependencies changed. Review a fresh plan before building.', 'stale')
        if expect is None:
            build.bind_direct(project)
        else:
            build.check_selection(project)
        build.record_plan(project)
        if with_products:
            selected = plan if to_build else current
            project_id = project.project_id
            reused = {run for key, run in selected.review['products'].items() if '#' not in key}
            for ids in selected.reused_subjects.values():
                reused.update(ids)
    needed_environments = {step['environment'] for step in to_build if step['environment']}
    for group in cpu_jobs.groups(plan['steps'], recipe_jobs):
        if len(group) > 1:
            commands = [(step['reference'], None) for step in group]
            if not cpu_jobs.run(build, commands, recipe_jobs):
                return result
            continue
        step, = group
        reference = step['reference']
        if step['kind'] == 'environment':
            if reference in needed_environments:
                with opened(folder, dsn) as project:
                    build.environment(project, reference)
            continue
        if step['action'] != 'build':
            result['skipped'].append(reference)
            continue
        if step['kind'] == 'benchmark':
            with opened(folder, dsn) as project:
                document = project.definition_record(reference)['document']
                inspection = Inspection(project, working_env=build.extra_env if scratch else None)
                entry = status(project, reproduction_targets=[reference], inspection=inspection,
                               recover=plan.get('recover', False)).get(reference) or {}
            built = {name for name, item in (entry.get('subjects') or {}).items() if item['state'] == 'built'}
            if with_products:
                reused.update(entry['subjects'][name]['run_id'] for name in built)
            if scratch:
                for name in built:
                    original = build.expect['products'].get(reference + '#' + name)
                    if original != entry['subjects'][name]['run_id']:
                        raise store.ProjectError(f'{reference} has a new subject run. Review a fresh plan.', 'stale')
            unapproved = {s['name'] for s in _subjects(document)} - built - set(step['subjects']['run'])
            if unapproved & set(entry.get('subjects', {})):
                raise store.ProjectError(f'{reference} needs additional subjects. Review a fresh plan.', 'stale')
            subjects = [subject for subject in _subjects(document)
                        if subject['name'] in step['subjects']['run'] and subject['name'] not in built]
            if evaluation_jobs > 1 and len(subjects) > 1 and not step['resources']['gpu']:
                if not cpu_jobs.run(build, [(reference, subject) for subject in subjects], evaluation_jobs):
                    return result
                continue
        else:
            subjects = [None]
        for subject in subjects:
            if stop is not None and stop():
                return result
            item = build.run_one(reference, subject)
            build.done.append(item)
            build.on_event('end', item)
            if item['state'] != 'succeeded':
                return result
    if with_products:
        chosen = reused | {item['run_id'] for item in build.done}
        # Do not reopen a potentially edited checkout or select current products.
        with finishing(project_id, dsn) as project:
            rows = _products(project, None, with_digest=True, run_ids=chosen)
        if {row['run_id'] for row in rows} != chosen:
            raise store.ProjectError('The build finished but its product records changed. Inspect the run history.',
                                     'stale')
        result['products'] = [dict(row, reused=row['run_id'] in reused) for row in rows]
    result['ok'] = True
    return result


# --------------------------------------------------------- one run, by name

def find_run(project, text):
    """The id of the run named by text: its id, or an unambiguous prefix of at least RUN_PREFIX_MINIMUM characters.

    Raises ProjectError: not-found when nothing matches (or the prefix is too
    short), ambiguous when a prefix matches several runs, with them listed.
    """
    if not isinstance(text, str) or not _RUN_TEXT.fullmatch(text):
        raise store.ProjectError(f'{text!r} is not a run id.', 'not-found')
    if project._execute('SELECT 1 FROM {schema}.runs WHERE id = %s', (text,)).fetchone() is not None:
        return text
    if len(text) < RUN_PREFIX_MINIMUM:
        raise store.ProjectError(f'There is no run {text}; name a run by its id or at least its first '
                           f'{RUN_PREFIX_MINIMUM} characters.', 'not-found')
    rows = project._execute('SELECT id, reference, subject, state FROM {schema}.runs '
                            'WHERE left(id, %s) = %s ORDER BY queued_at DESC, id', (len(text), text)).fetchall()
    if not rows:
        raise store.ProjectError(f'There is no run {text}.', 'not-found')
    if len(rows) > 1:
        listed = '\n'.join(f'  {run_id}  {reference}  {subject or "-"}  {state}'
                           for run_id, reference, subject, state in rows)
        raise store.ProjectError(f'{text} is the start of {len(rows)} runs; give more of the id:\n{listed}', 'ambiguous',
                           references=[run_id for run_id, *_ in rows])
    return rows[0][0]


def _row(project, run_id):
    fields = project._execute('SELECT ' + ', '.join(_DETAIL_COLUMNS) +
                              ', owner_start_ticks FROM {schema}.runs WHERE id = %s', (run_id,)).fetchone()
    row = dict(zip(_DETAIL_COLUMNS, fields[:-1]))
    row['builder_alive'] = row['state'] in ACTIVE and owner_alive(
        row['owner_pid'], row['owner_boot'], fields[-1], boot_id())
    return row


def inspection_product(project, text):
    """Resolve a finished run for inspection without touching unrelated jobs or fetching the environment."""
    return _inspection_product(project, find_run(project, text))


def trial_product(project, selector):
    """A named step can replace a run ID only when its successful trial is unique."""
    parsed = documents.parse_reference(selector)
    if not parsed or parsed[0] != 'steps':
        return inspection_product(project, selector)
    rows = project._execute("""SELECT id FROM {schema}.runs
                                WHERE reference = %s AND scratch AND state = 'succeeded'
                                ORDER BY queued_at DESC, id LIMIT 2""", (selector,)).fetchall()
    if not rows:
        raise store.ProjectError(f'No successful working-file run for {selector}. '
                                 'Use the run ID for a committed control.', 'not-found')
    if len(rows) > 1:
        raise store.ProjectError(f'Multiple trials for {selector}. Inspect runs and choose an original run ID.',
                                 'ambiguous', references=[row[0] for row in rows])
    return _inspection_product(project, rows[0][0])


def step_product(project, selector):
    """Resolve steps/name to the current product and keep a run ID pinned to its producer."""
    parsed = documents.parse_reference(selector)
    if not parsed or parsed[0] != 'steps':
        return inspection_product(project, selector)
    return _inspection_product(project, selector, current_step=True)


def _inspection_product(project, selector, *, current_step=False):
    if current_step:
        # The unique current product for a step has no benchmark subject.
        visible, parameters = _listing_filter(project, selector, 'p.reference')
        selection = "p.current AND p.subject = '' AND " + visible
    else:
        selection, parameters = 'r.id = %s', (selector,)
    row = project._execute(
        """SELECT r.id, r.state, r.directory, r.reference, r.scratch, r.commit, p.outputs, p.current, p.content_sha256
             FROM {schema}.runs r LEFT JOIN {schema}.products p ON p.run_id = r.id
            WHERE """ + selection, parameters).fetchone()
    if row is None:
        raise store.ProjectError(f'No current product for {selector}. Check the step and its build plan.', 'not-found')
    run_id, state, directory, reference, scratch, commit, outputs, current, digest = row
    if state not in ('succeeded', ADOPTED) or not directory:
        raise store.ProjectError(f'Run {run_id} is {state}; only a finished run has a product to look inside.',
                                 'not-found')
    return dict(id=run_id, reference=reference, scratch=scratch, commit=commit, adopted=state == ADOPTED,
                directory=os.path.join(directory, OUTPUT), outputs=outputs or {}, current=current, content_sha256=digest)


def trial_inputs(inspection, product):
    """Compare the launch declaration and return only extra variable names for local review."""
    ref = product['reference']
    recorded, settings, names = inspection.project._execute(
        """SELECT definition, settings, ARRAY(SELECT jsonb_object_keys(env))
             FROM {schema}.runs WHERE id = %s""", (product['id'],)).fetchone()
    if not inspection.same_execution(ref, product['id'], recorded, settings):
        raise store.ProjectError(f'The execution definition of {ref} changed since the selected run. '
                                 'Restore it or review the new method as a separate trial.', 'stale')
    return sorted(extra_variables(inspection.definitions, ref, names))


def extra_variables(definitions, ref, names):
    """Names beyond the declared command, inherited settings and runtime defaults."""
    run = definitions[ref]['run']
    runtime = definitions.get(run.get('environment'), {})
    extra = set(names).difference(PASSED_VARIABLES, run.get('env') or {}, PYTHON_DEFAULTS, (GPU_VARIABLE, COMMIT_VARIABLE))
    if run.get('resources', {}).get('gpu') and environments.cuda_backend(runtime.get('packages', {})) == 'jax':
        extra.difference_update(environments.JAX_CUDA_ENV)
    return extra


def run_details(project, text):
    """One run's row (every column), its product when it made one, and whether its builder is alive.

    Orphaned runs are marked unknown first. The logs are not read here: the
    caller reads them from row['directory'] after closing the project.
    """
    run_id = find_run(project, text)
    reap_orphans(project._connection, project.schema)
    row = _row(project, run_id)
    if row['state'] == 'unknown' and row['exit_status'] is None and row['seconds'] is None and row['directory']:
        if hint := launcher.termination_hint(row['directory']):
            row['problem'] = ' '.join(filter(None, (row['problem'], hint)))
    if row['continuation'] is None:
        del row['continuation']
    if row['restoration'] is None:
        del row['restoration']
    if row['gpu_report'] is None:
        del row['gpu_report']
    if row['work_report'] is None:
        del row['work_report']
    if row['memory_report'] is None:
        del row['memory_report']
    product = project._execute('SELECT directory, outputs, current, saved_origin FROM {schema}.products WHERE run_id = %s',
                               (run_id,)).fetchone()
    row['product'] = None
    if product:
        directory, outputs, current, origin = product
        row['product'] = dict(directory=directory, outputs=outputs, current=current, adopted=row['state'] == ADOPTED)
        if origin is not None:
            row['product']['saved_origin'] = origin
    return row


def read_log(directory, name, offset, *, final=False):
    """What a run's <name>.log holds from offset on: {text, offset, size, skipped}.

    At most launcher.LOG_TAIL bytes are read; when more were written since
    offset, the earlier ones are skipped (counted in skipped) and the first,
    cut line is dropped. Unless final, only complete lines are taken, so a
    line is never printed in two pieces. Links are not followed; a missing
    log reads as empty.
    """
    empty = {'text': '', 'offset': offset, 'size': None, 'skipped': 0}
    try:
        directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError:
        return empty
    try:
        try:
            descriptor = os.open(f'{name}.log', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                                 dir_fd=directory_fd)
        except OSError:
            return empty
        try:
            status = os.fstat(descriptor)
            if not stat.S_ISREG(status.st_mode):
                return empty
            size = status.st_size
            offset = min(offset, size)
            start = max(offset, size - launcher.LOG_TAIL)
            data = os.pread(descriptor, size - start, start)
        finally:
            os.close(descriptor)
    finally:
        os.close(directory_fd)
    if not final:
        data = data[:data.rfind(b'\n') + 1]
    end = start + len(data)
    if start > offset:
        cut = data.find(b'\n')
        data = data[cut + 1:] if cut >= 0 else b''
    text = launcher._CONTROL.sub('', data.decode('utf-8', errors='replace'))
    return {'text': text, 'offset': end, 'size': size, 'skipped': start - offset}


def waiting_for_gpu(row):
    """An orphaned builder may leave a marker behind. Only show it for live attempts."""
    return bool(row['state'] in ACTIVE and row['directory']
                and os.path.lexists(os.path.join(row['directory'], GPU_WAIT)))


def run_summary(row):
    """The few fields of a run's row that progress shows beside its logs."""
    summary = {name: row[name] for name in ('id', 'reference', 'subject', 'state', 'directory', 'started_at',
                                            'finished_at', 'seconds', 'problem')}
    if waiting_for_gpu(row):
        summary['waiting_for_gpu'] = True
    return summary


def follow(folder, text, *, dsn=None, interval=None, rebind=False, on_conflict=None):
    """Yield one pass every interval seconds (FOLLOW_SECONDS) until the run is no longer queued or running.

    Each pass opens the project only to read the run's row, then reads the
    logs with it closed: {run (id, reference, subject, state, ...), event (the
    latest progress event), new_event (true when it differs from the last
    pass), stdout, stderr (text written since the last pass), skipped_stdout,
    skipped_stderr (bytes not shown because more was written than one pass
    shows), ended}. The first pass shows the last part of each log.
    """
    interval = FOLLOW_SECONDS if interval is None else interval
    offsets = {name: 0 for name in launcher.LOGS}
    last_event, run_id = None, text
    while True:
        with opened(folder, dsn, rebind=rebind, on_conflict=on_conflict) as project:
            row = run_details(project, run_id)
        run_id = row['id']
        ended = row['state'] not in ACTIVE
        found = launcher.progress(row['directory'])
        item = {'run': run_summary(row), 'event': found['event'], 'new_event': found['event'] != last_event,
                'ended': ended}
        last_event = found['event']
        for name in launcher.LOGS:
            read = read_log(row['directory'], name, offsets[name], final=ended)
            offsets[name] = read['offset']
            item[name], item[f'skipped_{name}'] = read['text'], read['skipped']
        yield item
        if ended:
            return
        time.sleep(interval)


def cancel(project, text, *, checkpoint=False):
    """Ask a queued or running run to stop by creating its cancel file; its builder's launcher does the stopping.

    Raises ProjectError (not-active) for a run in any other state. Does not
    wait. With checkpoint=True, require an opted-in trainer and return
    checkpoint_requested instead of cancel_file. Never fall back to an immediate stop.
    """
    row = run_details(project, text)
    if row['state'] not in ACTIVE:
        hint = (' Its build is gone; stop kills anything it left running.' if row['state'] == 'unknown' else '')
        raise store.ProjectError(f'Run {row["id"]} ({row["reference"]}) is {row["state"]}; only a queued or running run '
                           f'can be cancelled.{hint}', 'not-active', references=[row['reference']])
    if checkpoint:
        return checkpoint_stop.request(row)
    os.makedirs(row['directory'], exist_ok=True)  # a queued run's directory may not be made yet
    path = os.path.join(row['directory'], launcher.CANCEL_FILE)
    already = os.path.lexists(path)
    if not already:
        try:
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o644))
        except FileExistsError:
            already = True
    return {'id': row['id'], 'reference': row['reference'], 'subject': row['subject'], 'state': row['state'],
            'cancel_file': path, 'already_asked': already}


def stop(folder, text, *, dsn=None, rebind=False, on_conflict=None):
    """For a run whose builder is gone: kill every process that carries its run id, and mark it unknown.

    Refused (ProjectError builder-alive) while the run is queued or running
    and the build process recorded in its row still runs on this boot: that
    run is stopped with cancel. The project is closed while the processes are
    stopped. Returns {id, reference, subject, was, state, killed, remaining,
    marked_unknown}; remaining lists the pids that could not be stopped.
    """
    with opened(folder, dsn, rebind=rebind, on_conflict=on_conflict) as project:
        row = _row(project, find_run(project, text))
    if row['builder_alive']:
        raise store.ProjectError(f'Run {row["id"]} ({row["reference"]}) is still being run by its build (process '
                           f'{row["owner_pid"]}); use cancel to stop it.', 'builder-alive',
                           references=[row['reference']])
    result = launcher.stop_strays(row['id'])
    marked = False
    with opened(folder, dsn, rebind=rebind, on_conflict=on_conflict) as project:
        if row['state'] in ACTIVE:
            problem = (f'Stopped with stop: the build that ran it (process {row["owner_pid"]}) was gone; '
                       f'{result["killed"]} stray process' + ('' if result['killed'] == 1 else 'es')
                       + ' killed.')
            marked = project._execute('''UPDATE {schema}.runs SET state = 'unknown', problem = %s,
                                             finished_at = coalesce(finished_at, now()),
                                             strays = coalesce(strays, 0) + %s
                                         WHERE id = %s AND state = ANY(%s) RETURNING id''',
                                      (problem, result['killed'], row['id'], list(ACTIVE))).fetchone() is not None
        reap_orphans(project._connection, project.schema)
        state = project._execute('SELECT state FROM {schema}.runs WHERE id = %s', (row['id'],)).fetchone()[0]
    return {'id': row['id'], 'reference': row['reference'], 'subject': row['subject'], 'was': row['state'],
            'state': state, 'killed': result['killed'], 'remaining': result['remaining'], 'marked_unknown': marked}


# ------------------------------------------------------------------ estimates

def stored_estimates(project, *, built=None, targets=None, inspection=None):
    """Only report estimates with matching definition, input products and estimator code."""
    rows = project._execute('''SELECT e.reference, e."values", e.measured_at, e.dependencies
                               FROM {schema}.estimates e JOIN {schema}.definitions d
                                 ON d.directory || '/' || d.name = e.reference AND NOT d.removed
                               WHERE e.definition_sha256 = encode(sha256(convert_to(d.text, 'UTF8')), 'hex')
                                 AND e.dependencies IS NOT NULL''').fetchall()
    if not rows:
        return {}
    inspection = inspection or Inspection(project)
    definitions = inspection.definitions
    scope = _input_chain(definitions, targets) if targets is not None else definitions
    found = {}
    for ref, values, measured_at, evidence in rows:
        if ref not in scope or not isinstance(evidence, dict) or not isinstance(evidence.get('inputs'), dict):
            continue
        inputs = evidence['inputs']
        if inputs and built is None:
            built = status(project, inspection=inspection)
        if any((built.get(key) or {}).get('state') != 'built' or built[key].get('run_id') != run
               for key, run in inputs.items()):
            continue
        try:
            code, edits = inspection.proposal()
            now, dirty = dependencies.capture(definitions[ref], definitions, code, edits=edits, estimate=True,
                                              exact_settings=inspection.exact_settings(ref))
            if dependencies.difference(evidence.get('sources'), now, dirty):
                continue
        except (snapshot.SnapshotError, local.SettingsError, OSError):
            continue
        found[ref] = {**{field: values.get(field) for field in ESTIMATE_FIELDS},
                      'measured_at': measured_at.astimezone(datetime.timezone.utc).isoformat(timespec='seconds')}
    return found


def _first_line(directory, name):
    text = read_log(directory, name, 0, final=True)['text'].strip()
    return text.splitlines()[-1][:400] if text else ''


def _estimate_values(outcome, directory):
    """(values, None) from what a finished estimate command printed, or (None, why it is not an estimate)."""
    if outcome.state != 'succeeded':
        said = _first_line(directory, 'stderr')
        reason = {'failed': f'The estimate command exited with status {outcome.exit_status}',
                  'timed-out': f'The estimate command ran past its limit of '
                               f'{ESTIMATE_LIMITS["wall_seconds"] / 60:g} minutes and was stopped',
                  'over-disk': f'The estimate command wrote more than '
                               f'{ESTIMATE_LIMITS["disk_bytes"] / 1000 ** 2:g} MB and was stopped',
                  'cancelled': 'The estimate command was stopped'}.get(
                      outcome.state, 'A process of the estimate command could not be stopped')
        return None, reason + (f'; its last error line: {said}' if said else '.')
    try:
        with open(os.path.join(directory, 'stdout.log'), 'rb') as handle:
            raw = handle.read(ESTIMATE_OUTPUT_LIMIT + 1)
    except OSError:
        raw = b''
    if len(raw) > ESTIMATE_OUTPUT_LIMIT:
        return None, f'It printed more than {ESTIMATE_OUTPUT_LIMIT // 1024} KiB; it must print one JSON object.'
    if not raw.strip():
        return None, 'It printed nothing; it must print one JSON object.'
    try:
        document = launcher._decode_json(raw.decode('utf-8'))
    except UnicodeDecodeError:
        return None, 'Its standard output is not UTF-8 text; it must print one JSON object.'
    except (ValueError, RecursionError) as exc:
        return None, f'Its standard output is not one JSON object ({exc}).'
    if not isinstance(document, dict):
        return None, f'Its standard output is a JSON {type(document).__name__}, not an object.'
    values = {}
    for field in ESTIMATE_FIELDS:
        if field not in document:
            continue
        value = document[field]
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            return None, f'Its {field} is {json.dumps(value)}; it must be a number of at least 0.'
        values[field] = value
    if not values:
        return None, 'Its object has none of ' + ', '.join(ESTIMATE_FIELDS) + '.'
    return values, None


def estimate(project_folder, targets, *, every=False, scratch=False, extra_env=None, dsn=None, on_event=None):
    """Run the estimate command of each build step in the plan for targets, and store what each prints (section 7).

    The code is the snapshot a build would use (ProjectError with the
    SnapshotError's code when it cannot be prepared: dirty, not-in-git, ...).
    Each command runs through launcher.run in <local home>/estimates/<id>/,
    removed afterwards, with ESTIMATE_LIMITS, the child environment a build
    step would get and {output} naming a path that does not exist. A step
    without an estimate command, or whose estimate command or env names an
    input with no current product, is skipped; one whose command fails or
    prints anything but one JSON object fails. A GPU problem skips the
    remaining estimates. Other failures allow the next step to run.
    on_event(item) is called after each step.

    Returns {targets, scratch, commit, steps: [{reference, result (measured,
    skipped or failed), reason, values, seconds, optional gpu_report}]}.
    """
    from . import plan as planning

    folder = os.fspath(project_folder)
    on_event = on_event or (lambda item: None)
    with opened(folder, dsn) as project:
        made = planning.build_plan(project, targets, every=every, working_files=scratch, extra_env=extra_env)
        documents_ = project._documents(removed=False)
        to_build = [step['reference'] for step in made['steps'] if step['action'] == 'build']
        with_command = [reference for reference in to_build
                        if (_run_block(documents_[reference]).get('estimate') or {}).get('command')]
        if with_command:
            materialize = _reserve_code(project, scratch)
    build = _Build(folder, made, extra_env=extra_env, scratch=scratch, dsn=dsn, on_event=None)
    result = {'targets': made['targets'], 'scratch': scratch, 'commit': None, 'steps': []}
    if with_command:
        build.code = materialize()
        result['commit'] = build.code.commit
    for reference in to_build:
        item = {'reference': reference, 'result': 'skipped', 'reason': None, 'values': None, 'seconds': None}
        if reference not in with_command:
            item['reason'] = 'It has no estimate command.'
        elif build.gpu_problem:
            item['reason'] = 'Estimates stopped after a GPU problem. ' + build.gpu_problem
        else:
            _estimate_one(build, reference, item)
        result['steps'].append(item)
        on_event(item)
    return result


def _estimate_one(build, reference, item):
    with opened(build.folder, build.dsn) as project:
        try:
            prepared = build._resolve(project, reference, None, estimate=True)
        except store.ProjectError as exc:
            if exc.code != 'not-ready':
                raise
            item.update(result='failed', reason=str(exc).replace('then build again', 'then estimate again'))
            return
    if prepared['problem'] is not None:
        item.update(result='skipped' if prepared['skipped'] else 'failed', reason=prepared['problem'])
        return
    directory = prepared['directory']
    os.makedirs(directory)
    try:
        if prepared['inline_settings']:
            with open(os.path.join(directory, SETTINGS_FILE), 'w', encoding='utf-8') as handle:
                handle.write(prepared['settings'])
        try:
            outcome = build._launch(prepared, estimate=True)
        except Exception as exc:  # launcher.run raises only before the command has started
            item.update(result='failed', reason=str(exc) or f'The command could not be started ({type(exc).__name__}).')
            return
        finally:
            if 'gpu_report' in prepared:
                item['gpu_report'] = prepared['gpu_report']
        item['seconds'] = outcome.seconds
        if build.gpu_problem:
            item.update(result='failed', reason=build.gpu_problem)
            return
        values, reason = _estimate_values(outcome, directory)
        if values is None:
            item.update(result='failed', reason=reason)
            return
        with opened(build.folder, build.dsn) as project:
            try:
                build._verify_inputs(project, prepared, estimate=True)
            except (StepProblem, snapshot.SnapshotError, local.SettingsError, store.ProjectError, OSError) as exc:
                item.update(result='failed', reason=str(exc))
                return
            if not build.scratch:
                inputs = {item['reference']: item['run_id'] for item in prepared['inputs'].values()}
                evidence = {'inputs': inputs, 'sources': prepared['dependencies']}
                project._execute('''INSERT INTO {schema}.estimates
                                    (reference, definition_sha256, "values", measured_at, dependencies)
                                    VALUES (%s, %s, %s, now(), %s)
                                    ON CONFLICT (reference) DO UPDATE SET definition_sha256 = EXCLUDED.definition_sha256,
                                        "values" = EXCLUDED."values", measured_at = EXCLUDED.measured_at,
                                        dependencies = EXCLUDED.dependencies''',
                                 (reference, _sha256_text(prepared['definition']), Jsonb(values), Jsonb(evidence)))
    finally:
        snapshot._remove(directory)
    item.update(result='measured', values=values)
