"""Bind one explicit checkpoint to a reviewed attempt. Only the trainer interprets state."""
from contextlib import ExitStack
import errno
import math
import os
import re
import stat
import time

from tuldok_log import checkpoints

from . import documents, folder, integrity, launcher, snapshot
from .errors import ProjectError

_FLAGS = ('--resume-from', '--step', '--identity')
MAX_SELECTIONS = 64


def _validate(choice):
    if (not isinstance(choice, dict) or choice.keys() - {'parent_commit'} != {'run', 'step', 'identity'}
            or not isinstance(choice['run'], str) or not re.fullmatch('[0-9a-f]{32}', choice['run'])
            or type(choice['step']) is not int or not 0 <= choice['step'] < 2 ** 63
            or not isinstance(choice['identity'], str) or not re.fullmatch('[0-9a-f]{64}', choice['identity'])):
        raise ProjectError('Choose the full run ID, step and checkpoint identity from tu run --json.', 'invalid')
    if 'parent_commit' in choice and (not isinstance(choice['parent_commit'], str)
                                      or not re.fullmatch('[0-9a-f]{40}(?:[0-9a-f]{24})?', choice['parent_commit'])):
        raise ProjectError('Choose the full commit ID of the interrupted run from tu run --json.', 'invalid')


def _recovery(step, report):
    """Expose observed timing only when the saved parent boundary is consistent."""
    observed = {}
    staging = _duration(report.get('staging_seconds'))
    if staging is not None:
        observed['staging_seconds'] = staging
    last, gap = report.get('last_logged_step'), report.get('logged_step_gap')
    if (type(last) is not int or not step <= last < 2**53
            or type(gap) is not int or gap != last - step):
        return observed
    observed.update(last_logged_step=last, logged_step_gap=gap)
    interval = _duration(report.get('logged_interval_seconds'))
    if interval is not None and (gap or interval == 0):
        observed['logged_interval_seconds'] = interval
    point = report.get('first_after_parent')
    if isinstance(point, dict):
        update, seconds = point.get('step'), _duration(point.get('seconds'))
        if (type(update) is int and last < update < 2**53
                and seconds is not None and (staging is None or seconds >= staging)):
            observed['first_after_parent'] = dict(step=update, seconds=seconds)
    return observed


def describe_history(project, producers):
    """Attach recorded restoration paths to scored fits, separately from their product inputs.

    The caller holds the project read. Look up one generation at a time, without
    reading checkpoint files or fetching a trainer's environment or output.
    """
    from . import builds

    pending = [(row, row['run']) for row in producers if row['reference'].startswith('recipes/')]
    remaining = MAX_SELECTIONS
    while pending:
        records = project._execute("""
            SELECT c.id, c.continuation, c.restoration ->> 'status', c.restoration IS NULL,
                   p.commit, p.state, p.continuation IS NOT NULL OR p.restoration IS NOT NULL,
                   jsonb_build_object('staging_seconds', c.restoration -> 'staging_seconds',
                                      'last_logged_step', c.restoration -> 'last_logged_step',
                                      'logged_step_gap', c.restoration -> 'logged_step_gap',
                                      'logged_interval_seconds', c.restoration -> 'logged_interval_seconds',
                                      'first_after_parent', c.restoration -> 'first_after_parent')
            FROM {schema}.runs c LEFT JOIN {schema}.runs p
              ON p.id = c.continuation ->> 'run' AND p.reference = c.reference
             AND p.subject = '' AND NOT p.scratch AND p.definition = c.definition AND p.inputs = c.inputs
             AND (c.restoration -> 'checkpoint_work' IS NULL
                  OR c.restoration -> 'checkpoint_work' @>
                     CASE WHEN jsonb_typeof(c.continuation) = 'object' THEN c.continuation - 'parent_commit' END)
            WHERE c.id = ANY(%s) AND (c.continuation IS NOT NULL OR c.restoration IS NOT NULL)""",
                                   (sorted({child for _, child in pending}),))
        by_child = {child: fields for child, *fields in records}
        layer, pending = pending, []
        for row, child in layer:
            if child not in by_child and child == row['run']:
                continue
            history = row.setdefault('checkpoint_history', dict(state='complete', selections=[]))
            path = history['selections']
            if child not in by_child:
                history['state'] = 'unavailable'
                continue
            if not remaining:
                history['state'] = 'truncated'
                continue
            remaining -= 1
            choice, status, absent, commit, state, more, report = by_child[child]
            try:
                _validate(choice)
            except ProjectError:
                history['state'] = 'unavailable'
                continue
            # An interrupted builder can lose its restoration report. A later
            # continuation can still be approved from the retained staged copy.
            if absent and path:
                status = 'unrecorded'
            elif status != 'confirmed':
                history['state'] = 'unavailable'
                continue
            if (not commit or choice.get('parent_commit', commit) != commit
                    or state not in (*builds.ENDED_BADLY, 'cancelled')
                    or choice['run'] == row['run'] or any(s['run'] == choice['run'] for s in path)
                    or (path and choice['step'] >= path[-1]['step'])):
                history['state'] = 'unavailable'
                continue
            path.append(dict(run=choice['run'], commit=commit, step=choice['step'],
                             identity=choice['identity'], restoration=status))
            if status == 'confirmed' and (observed := _recovery(choice['step'], report)):
                path[-1]['recovery'] = observed
            if more:
                pending.append((row, choice['run']))


def restore_sources(project, lineage):
    """Resolve selected state and trainer confirmation locations in one project read."""
    runs = set()
    for fit in lineage['runs']:
        selections = fit.get('checkpoint_history', {}).get('selections', [])
        if selections:
            runs.add(fit['run'])
            runs.update(item['run'] for item in selections)
    if not runs:
        return {}
    return dict(project._execute('SELECT id, directory FROM {schema}.runs WHERE id = ANY(%s)', (sorted(runs),)))


def _confirmation_snapshot(directories, check):
    """Bind the child's retained confirmation to this exact selected parent."""
    from . import builds

    directory = directories.get(check['child'])
    if not directory or check['restoration'] != 'confirmed':
        return None
    try:
        _, snapshot = read_confirmation(os.path.join(directory, builds.OUTPUT), check)
        return snapshot
    except ProjectError:
        return None


def verify_restores(run, lineage, directories):
    """Verify selected saves only after the recorded input and restoration graph is complete."""
    from . import builds

    issues, checks, jobs = [], [], []
    for fit in lineage['runs']:
        history = fit.get('checkpoint_history')
        if not history:
            continue
        if history['state'] != 'complete':
            issues.append(dict(fit=fit['run'], state=history['state']))
            continue
        child = fit['run']
        for item in history['selections']:
            checks.append(dict(fit=fit['run'], reference=fit['reference'], child=child,
                               **{k: item[k] for k in ('run', 'step', 'commit', 'identity', 'restoration')}))
            child = item['run']
    if issues or lineage['state'] != 'complete':
        checks = []
    for check in checks:
        directory = directories.get(check['run'])
        output = None
        if directory and not launcher.strays(check['run']):
            output = os.path.join(directory, builds.OUTPUT)
        jobs.append(dict(output=output, run=check['run'], step=check['step'], identity=check['identity']))
    from . import checkpoint_selections
    confirmations = [_confirmation_snapshot(directories, check) for check in checks]
    audit = checkpoint_selections.verify_selections(jobs)
    for row, result, before in zip(checks, audit['checks'], confirmations, strict=True):
        row.update(result)
        if before is None:
            row['confirmation'] = 'unavailable'
        elif _confirmation_snapshot(directories, row) != before:
            row['confirmation'] = 'changed'
        else:
            row['confirmation'] = 'matched'
    status = 'incomplete'
    if lineage['state'] == 'complete' and not issues:
        if not checks:
            status = 'empty'
        elif all(r['status'] == 'verified' and r['confirmation'] == 'matched' for r in checks):
            status = 'verified'
    return dict(format='tuldok_restore_check_v1', run=run, status=status, lineage_state=lineage['state'],
                issues=issues, byte_limit=audit['byte_limit'], checks=checks)


def _inspect(output, step):
    try:
        return checkpoints.inspect_checkpoint(output, step)
    except (OSError, checkpoints.CheckpointError) as exc:
        raise ProjectError(f'Cannot inspect the selected checkpoint. {exc}', 'stale') from None


def _stopped_output(row):
    """Read only a stopped recipe's files, after closing the project."""
    from . import builds

    if (not row['reference'].startswith('recipes/') or row['scratch'] or not row['commit']
            or row['state'] not in (*builds.ENDED_BADLY, 'cancelled') or not row['directory']
            or launcher.strays(row['id'])):
        raise ProjectError('Choose an interrupted committed recipe run with no processes left.', 'invalid')
    return os.path.join(row['directory'], builds.OUTPUT)


def verify_checkpoints(row):
    output = _stopped_output(row)
    try:
        report = checkpoints.verify_recent(output, row['id'])
        preview_gaps(report, output)
        return report
    except (OSError, checkpoints.CheckpointError) as exc:
        raise ProjectError('Cannot list the checkpoint slots. Check the run output and try again.', 'stale') from exc


def latest_checkpoint(row):
    """Check one payload under the same inventory lock used by the full audit."""
    output = _stopped_output(row)
    try:
        with checkpoints._inventory(output) as (root, steps, _):
            if not steps:
                raise ProjectError('This run has no published checkpoint. Check the interrupted run output.', 'stale')
            step = steps[-1]
            try:
                item = checkpoints._inspect(root, step)
                if item.run_id != row['id']:
                    raise checkpoints.CheckpointError('wrong run')
                if item.size > checkpoints._AUDIT_BYTES:
                    raise checkpoints.CheckpointError('exceeds the verification byte limit')
                checkpoints._audit_state(root, item)
            except (OSError, checkpoints.CheckpointError) as exc:
                raise ProjectError(f'Cannot verify the latest checkpoint at step {step}. {exc} '
                                   'Inspect other saves with tu run FOLDER RUN --verify-checkpoints.', 'stale') from exc
    except (OSError, checkpoints.CheckpointError) as exc:
        raise ProjectError('Cannot list the checkpoint slots. Check the run output and try again.', 'stale') from exc
    return dict(target=row['reference'], continuation=dict(run=row['id'], step=step, identity=item.identity))


def select_step(project, text, step):
    """Resolve a planning request. The normal review rechecks the exact returned identity."""
    from . import builds

    row = builds.run_details(project, text)
    if (not row['reference'].startswith('recipes/') or row['scratch'] or not row['commit']
            or row['state'] not in (*builds.ENDED_BADLY, 'cancelled') or not row['directory']):
        raise ProjectError('Choose an interrupted committed recipe run.', 'invalid')
    item = _inspect(os.path.join(row['directory'], builds.OUTPUT), step)
    if item.run_id != row['id']:
        raise ProjectError('The selected checkpoint belongs to a different run.', 'stale')
    return row['reference'], dict(run=row['id'], step=step, identity=item.identity)


def parent_checkpoint(project, reference, choice):
    from . import builds
    _validate(choice)
    fields = ('state', 'directory', 'definition', 'settings', 'dependencies', 'inputs', 'environment', 'env',
              'continuation', 'restoration', 'commit')
    row = project._execute('SELECT ' + ', '.join(fields) + ' FROM {schema}.runs '
                           "WHERE id = %s AND reference = %s AND subject = '' AND NOT scratch AND commit IS NOT NULL",
                           (choice['run'], reference)).fetchone()
    if not row or row[0] not in (*builds.ENDED_BADLY, 'cancelled') or launcher.strays(choice['run']):
        raise ProjectError('Choose an interrupted committed attempt of this recipe with no processes left.', 'stale')
    parent = dict(zip(fields, row))
    if choice.get('parent_commit', parent['commit']) != parent['commit']:
        raise ProjectError('The chosen commit differs from the interrupted run.', 'stale')
    parent['output'] = os.path.join(parent['directory'], builds.OUTPUT)
    if parent['continuation']:
        previous = parent['continuation']
        evidence = parent['restoration']
        if evidence is None:
            # If the builder disappeared, its independent copy may still be intact.
            # Read only metadata here. Payload verification belongs to stage().
            retained = os.path.join(parent['directory'], 'resume')
            try:
                saved = checkpoints.inspect_checkpoint(retained, previous['step'])
            except (OSError, checkpoints.CheckpointError):
                raise ProjectError('No record of a checked staged checkpoint and no intact copy remains. '
                                   'Choose an earlier verified attempt.', 'stale') from None
            if saved.run_id != previous['run'] or saved.identity != previous['identity']:
                raise ProjectError('The retained staged checkpoint differs from the original selection.', 'stale')
            parent['retained'] = retained, saved
        elif evidence.get('status') != 'confirmed':
            raise ProjectError('The staged checkpoint or the trainer confirmation in continuation.json '
                               'failed verification. Choose an earlier verified attempt.', 'stale')
        confirm(parent['output'], parent['continuation'])
        if choice['step'] <= parent['continuation']['step']:
            raise ProjectError('Choose a checkpoint after the step restored by this attempt.', 'invalid')
    item = _inspect(parent['output'], choice['step'])
    if item.run_id != choice['run'] or item.identity != choice['identity']:
        raise ProjectError('The selected checkpoint does not match that run and identity.', 'stale')
    return parent, item


def _inherited_changes(previous, current, overrides):
    """Describe only launcher-inherited names. Never render arbitrary keys or values."""
    from . import builds
    changes = []
    for name in builds.PASSED_VARIABLES:
        if name in overrides or previous.get(name) == current.get(name):
            continue
        action = 'added' if name not in previous else 'removed' if name not in current else 'changed'
        changes.append(f'{action} {name}')
    if changes:
        return ('Inherited runtime settings differ from the parent (' + ', '.join(changes) + '). '
                'Check the launch environment against the original run before continuing.')
    return ''


def bind(inspection, made, choice, selected):
    """Inspect metadata only. The copy and payload checks happen after approval."""
    from . import builds
    coverage = made.review
    reference, = made['targets']
    document = inspection.definitions[reference]
    run = document.get('run', {})
    if (coverage['steps'] != [dict(reference=reference, subjects=[])] or not made['buildable']
            or not run.get('command') or run.get('local_inputs')
            or any(s['scratch'] or s.get('adopted') for s in made['steps'])):
        raise ProjectError('Continue one pending recipe command with its committed inputs already built.', 'invalid')
    if any(word.split('=', 1)[0] in _FLAGS for word in run['command']):
        raise ProjectError('Reserve --resume-from, --step and --identity for checkpoint selection.', 'invalid')
    parent, item = selected
    if (parent['definition'] != inspection.texts[reference] or not parent['dependencies']
            or not builds.recorded_inputs(document, '', parent['inputs'])
            or any(coverage['products'].get(edge['reference']) != edge['run_id']
                   for edge in parent['inputs'].values())):
        raise ProjectError('The recipe or its input runs changed since the selected attempt.', 'stale')
    try:
        if inspection.dependency_problem(reference, parent):
            raise ProjectError('The selected attempt used different sources, settings or dependencies.', 'stale')
        code, _ = inspection.proposal()
    except snapshot.SnapshotError as exc:
        raise ProjectError(str(exc), 'stale') from None
    if choice.get('parent_commit'):
        if code.commit != parent['commit']:
            raise ProjectError('The selected archive differs from the interrupted run.', 'stale')
        made['notes'].append(f'Use the original trainer at commit {code.commit}. Leave the checkout untouched. '
                             'If a current product exists, keep it selected and save this result in run history.')
    if coverage['commit'] not in (None, code.commit):
        raise ProjectError('The checkout changed during checkpoint selection. Review a fresh plan.', 'stale')
    coverage['commit'] = code.commit
    made['continuation'] = dict(choice)
    coverage['continuation'] = dict(choice)
    made['notes'].append(f'Continue run {item.run_id} at step {item.step} from checkpoint {item.identity}. '
                         f'Allow {item.size} extra bytes in the disk budget for staging. The command receives '
                         '--resume-from, --step and --identity and must confirm restoration in continuation.json.')
    if warning := _inherited_changes(parent['env'], os.environ, run.get('env') or {}):
        made['notes'].append(warning)
    last, intervals = _logged_intervals(parent['output'], {item.step})
    gap = _logged_gap(last, item.step)
    if gap is None:
        made['notes'].append('Logged step gap unknown. No usable log entry at or after this checkpoint.')
    else:
        unit = 'step' if gap == 1 else 'steps'
        made['notes'].append(f'This checkpoint is {gap} {unit} behind the last logged step ({last}). '
                             'Sparse logs may miss later work.')
        if item.step in intervals:
            made['notes'].append(f'Logged interval {intervals[item.step]:.4g} s from the checkpoint step '
                                 'to the last metric. Includes time between records such as saving.')
    if 'retained' in parent:
        made['notes'].append('The previous builder left no verification result. The retained staged checkpoint '
                             'must also pass verification before training starts.')


def approved(plan, coverage, *, scratch, extra_env):
    """Keep a private copy of the reviewed choice across confirmation callbacks."""
    choice = (coverage or {}).get('continuation')
    if choice is None and 'continuation' not in plan:
        return None
    _validate(choice)
    selected = [s['reference'] for s in plan['steps'] if s['action'] == 'build']
    if (choice != plan.get('continuation') or scratch or extra_env or plan.get('sweep') or plan.get('recover')
            or choice.get('parent_commit', coverage.get('commit')) != coverage.get('commit')
            or len(selected) != 1 or not selected[0].startswith('recipes/')
            or selected != plan['targets'] or selected != coverage['targets']):
        raise ProjectError('The checkpoint selection changed. Review a fresh plan.', 'stale')
    return dict(choice)


def prepare(project, prepared, choice):
    """Compare the resolved runtime before creating an attempt or copying any state."""
    from . import builds
    parent, item = parent_checkpoint(project, prepared['reference'], choice)

    def runtime(record):
        return {key: value for key, value in record['env'].items() if key != builds.COMMIT_VARIABLE}

    if (any(parent[key] != prepared[key] for key in ('definition', 'settings', 'dependencies', 'inputs', 'environment'))
            or runtime(parent) != runtime(prepared)):
        if message := _inherited_changes(parent['env'], prepared['env'], ()):
            raise ProjectError(message, 'stale')
        raise ProjectError('The recipe, input runs, sources, settings or runtime differ from the parent.', 'stale')
    staged = os.path.join(prepared['directory'], 'resume')
    prepared['argv'].extend(['--resume-from', staged, '--step', str(item.step), '--identity', item.identity])
    prepared['continuation'] = dict(choice)
    prepared['checkpoint'] = parent['output'], staged, item
    if 'retained' in parent:
        prepared['retained'] = parent['retained']


def confirm(output, choice):
    """The trainer attests to restoration. This cannot prove the semantics of arbitrary Python."""
    timings, _ = read_confirmation(output, choice)
    return timings


def read_confirmation(output, choice):
    """Return validated timings and a private snapshot for checking a long read."""
    limit = 4096
    try:
        with folder.relative_parent(output, 'continuation.json') as (directory, name), \
                folder.regular_file(directory, name, limit) as fd, os.fdopen(fd, 'rb', closefd=False) as stream:
            stamp = integrity._identity(os.fstat(fd))
            raw = stream.read(limit + 1)
            if len(raw) > limit or len(raw) != stamp[2] or integrity._identity(os.fstat(fd)) != stamp:
                raise ValueError('The file changed during the read.')
        report = documents.decode(raw)
    except (OSError, folder.Unsafe, ValueError, RecursionError) as exc:
        raise ProjectError(f'Cannot verify the trainer confirmation in continuation.json. {exc}', 'stale') from None
    if (report.get('parent_run') != choice['run'] or report.get('parent_checkpoint') != choice['identity']
            or type(report.get('restored_step')) is not int or report['restored_step'] != choice['step']):
        raise ProjectError('The trainer reported a different checkpoint in continuation.json.', 'stale')
    timings = {'restore_seconds': _duration(report.get('restore_seconds'))}
    if 'construction_seconds' in report:
        timings['construction_seconds'] = _duration(report['construction_seconds'])
    return timings, (stamp, raw)


def _duration(elapsed):
    if type(elapsed) in (int, float) and 0 <= elapsed <= 2**53 - 1 and math.isfinite(elapsed):
        return elapsed
    return None


def _metric_block(output, *, prefix=False):
    """Use one bounded read of the regular log file. Never join across a missing prefix."""
    from .training import DIRECTORY, LINE_BYTES, METRICS

    with ExitStack() as stack:
        try:
            directory = os.open(output, folder.DIRECTORY_FLAGS)
            stack.callback(os.close, directory)
            logs = os.open(DIRECTORY, folder.DIRECTORY_FLAGS, dir_fd=directory)
            stack.callback(os.close, logs)
            fd = os.open(METRICS, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=logs)
            stack.callback(os.close, fd)
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                return None
            size = min(info.st_size, 2 * LINE_BYTES if prefix else 2 * LINE_BYTES + 2)
            offset = 0 if prefix else info.st_size - size
            raw = os.pread(fd, size, offset)
            if len(raw) != size:
                return None
            if prefix:
                return raw
            if offset:
                raw = raw.partition(b'\n')[2]
            return raw.rpartition(b'\n')[0]
        except OSError:
            return None


def _observation(line):
    from .training import LINE_BYTES

    if not line or len(line) > LINE_BYTES:
        return None
    try:
        row = documents.decode(line)
    except (ValueError, RecursionError):
        return None
    step, elapsed = row.get('step'), row.get('time')
    if (type(step) is int and 0 <= step < 2**53
            and type(elapsed) in (float, int) and 0 <= elapsed < 2**53):
        return step, elapsed
    return None


def _last_logged_step(output):
    # Live observation polls frequently. Decode only the final complete record.
    raw = _metric_block(output)
    latest = raw and _observation(raw.rpartition(b'\n')[2])
    return latest[0] if latest else None


def _logged_intervals(output, steps):
    """Measure only between exact records on a monotone suffix of this attempt."""
    raw = _metric_block(output)
    if not raw:
        return None, {}
    lines = raw.split(b'\n')
    latest = _observation(lines.pop())
    if latest is None:
        return None, {}
    last, end = latest
    intervals = {last: 0.0} if last in steps else {}
    earliest = min(steps)
    later, clock = latest
    for line in reversed(lines):
        if later < earliest:
            break
        point = _observation(line)
        if point is None:
            break
        step, elapsed = point
        if step >= later or elapsed > clock:
            intervals.pop(later, None)
            break
        if step in steps:
            intervals[step] = end - elapsed
        later, clock = point
    return last, intervals


def _logged_gap(last, step):
    return last - step if last is not None and last >= step else None


def preview_gaps(report, output):
    """Use the same log observation for every listed or verified option."""
    options = [item for item in report['checkpoints'] if 'identity' in item]
    if options:
        last, intervals = _logged_intervals(output, {item['step'] for item in options})
        if last is not None:
            report['last_logged_step'] = last
            for item in options:
                item['logged_step_gap'] = _logged_gap(last, item['step'])
                item['logged_interval_seconds'] = intervals.get(item['step'])


class Progress:
    """Sample the log tail from the launcher. A single tick can cross both thresholds."""

    def __init__(self, output, started, checkpoint, parent):
        self.output = output
        self.started = started
        self.checkpoint = checkpoint
        self.parent = parent
        self.first_after_checkpoint = None
        self.first_after_parent = None

    def first_logged(self):
        """Read the first metric past each threshold on the trainer clock, after the command exits."""
        raw = _metric_block(self.output, prefix=True)
        if not raw:
            return None, None
        first = None
        previous, clock = -1, 0
        # The final piece is either an incomplete line or beyond the record budget.
        for line in raw.split(b'\n', 1024)[:-1]:
            point = _observation(line)
            if point is None:
                break
            step, elapsed = point
            if step <= previous or elapsed < clock:
                break
            previous, clock = point
            if step <= self.checkpoint:
                continue
            if first is None:
                first = dict(step=step, log_seconds=elapsed)
                if self.parent is None:
                    break
            if step > self.parent:
                return first, dict(step=step, log_seconds=elapsed)
        return first, None

    def observe(self, _elapsed=None):
        if self.first_after_checkpoint and (self.parent is None or self.first_after_parent):
            return
        step = _last_logged_step(self.output)
        if step is None or step <= self.checkpoint:
            return
        observation = dict(step=step, seconds=time.monotonic() - self.started)
        if self.first_after_checkpoint is None:
            self.first_after_checkpoint = observation
        if self.parent is not None and step > self.parent:
            self.first_after_parent = observation


def stage(prepared, output):
    source, staged, item = prepared['checkpoint']
    last, intervals = _logged_intervals(source, {item.step})
    gap = _logged_gap(last, item.step)
    report = prepared['restoration'] = dict(status='not-staged', checkpoint_bytes=item.size,
                                          last_logged_step=last, logged_step_gap=gap,
                                          logged_interval_seconds=intervals.get(item.step),
                                          restore_seconds=None, verification_seconds=None)
    start = time.monotonic()
    try:
        cancel = os.path.join(prepared['directory'], launcher.CANCEL_FILE)
        launcher.check_cancel(cancel)
        if item.size >= prepared['limits']['disk_bytes']:
            raise ProjectError('The checkpoint alone would exhaust the run disk budget.', 'over-disk')
        if 'retained' in prepared:
            _check_copy(*prepared['retained'])
            launcher.check_cancel(cancel)
        os.mkdir(staged, 0o700)
        prepared['staged_checkpoint'] = staged
        checkpoints.stage_checkpoint(source, staged, item)
        prepared['progress'] = Progress(output, start, item.step, last if gap is not None else None)
        report['status'] = 'unconfirmed'
    except OSError as exc:
        if exc.errno not in (errno.ENOSPC, errno.EDQUOT):
            raise
        raise ProjectError(f'Could not stage the checkpoint [Errno {exc.errno}]. No trainer started. '
                           f'Check free space and quota for the {item.size}-byte payload plus metadata, '
                           'then retry from the original run.', 'over-disk') from None
    finally:
        report['staging_seconds'] = time.monotonic() - start


def _check_copy(staged, item):
    try:
        with checkpoints.open_checkpoint(staged, item.step, identity=item.identity, compatibility=item.compatibility):
            pass
    except (OSError, checkpoints.CheckpointError) as exc:
        raise ProjectError(f'Cannot verify the staged checkpoint. {exc}', 'stale') from None


def verify_stage(prepared):
    """Recheck even a failed command's input before removing the independent copy."""
    _, staged, item = prepared['checkpoint']
    report = prepared['restoration']
    start = time.monotonic()
    try:
        _check_copy(staged, item)
    except ProjectError:
        report['status'] = 'damaged'
        raise
    finally:
        report['verification_seconds'] = time.monotonic() - start
    prepared['stage_checked'] = True


def record_confirmation(prepared, output):
    report = prepared['restoration']
    report.update(confirm(output, prepared['continuation']))
    report['status'] = 'confirmed'
    progress = prepared['progress']
    checkpoint, parent = progress.first_logged()
    report.update(first_logged_after_checkpoint=checkpoint, first_logged_after_parent=parent,
                  first_after_checkpoint=progress.first_after_checkpoint,
                  first_after_parent=progress.first_after_parent)
    _, _, item = prepared['checkpoint']
    if (window := item.window) is not None:
        report['checkpoint_work'] = dict(run=item.run_id, step=item.step, identity=item.identity, window=window)
