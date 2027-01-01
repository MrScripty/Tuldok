"""Compare dense, trainer-owned update logs without loading checkpoint state."""
from contextlib import ExitStack
import hashlib
import math
import os
from pathlib import Path

from . import continuation, documents, folder, integrity
from .errors import ProjectError

MAX_BYTES = 512 << 20
LINE_BYTES = 64 << 10


def attempts(project, selector):
    """Resolve the completed recipe's recorded chain in the project read, oldest first."""
    from . import builds, run_lineage

    fit = builds.inspection_product(project, selector)
    score = None
    if fit['reference'].startswith('benchmarks/'):
        fit, score = run_lineage.scored_fit(project, fit)
    if (fit['scratch'] or fit['adopted'] or not fit['commit'] or not fit['content_sha256']
            or not fit['reference'].startswith('recipes/')):
        raise ValueError('Choose a successful, committed recipe run with a saved product.')
    producer = dict(run=fit['id'], reference=fit['reference'])
    continuation.describe_history(project, [producer])
    history = producer.get('checkpoint_history', {})
    selections = history.get('selections', [])
    if (history.get('state') != 'complete' or not selections
            or any(item['restoration'] != 'confirmed' for item in selections)):
        raise ValueError('Choose a resumed run with a complete chain of confirmed checkpoint selections.')
    locations = dict(project._execute('SELECT id, directory FROM {schema}.runs WHERE id = ANY(%s)',
                                      ([item['run'] for item in selections],)).fetchall())
    chain = []
    for item in reversed(selections):
        run = item['run']
        if not locations.get(run):
            raise ValueError(f'Restore the output directory for {run}.')
        choice = {key: item[key] for key in ('run', 'step', 'identity')}
        chain.append((Path(locations[run])/builds.OUTPUT, dict(run=run, commit=item['commit'], selected=choice)))
    chain.append((Path(fit['directory']), dict(run=fit['id'], commit=fit['commit'], selected=None)))
    return fit['reference'], chain, score


def _limits(tolerances):
    if tolerances is None:
        return {}
    if not isinstance(tolerances, dict):
        raise ValueError('Supply a mapping from trace fields to absolute and relative tolerances.')
    result = {}
    for key, pair in tolerances.items():
        if (not isinstance(key, str) or key == 'step' or not isinstance(pair, (list, tuple)) or len(pair) != 2
                or any(type(v) not in (float, int) or not math.isfinite(v) or v < 0 for v in pair)):
            raise ValueError('Use finite nonnegative absolute and relative tolerances for each float field.')
        result[key] = list(pair)
    return result


class _Trace:
    def __init__(self, stack, path, label):
        self.path, self.label = path, label
        try:
            with folder.relative_parent(path.parent, path.name) as (parent, name):
                self.fd = stack.enter_context(folder.regular_file(parent, name, MAX_BYTES))
        except (FileNotFoundError, folder.Missing):
            raise ValueError(f'{label} is missing {path.name}. Supply the original training log.') from None
        self.identity = integrity._identity(os.fstat(self.fd))
        self.stream = stack.enter_context(os.fdopen(self.fd, 'rb', closefd=False))
        self.digest = hashlib.sha256()
        self.count = 0
        self.consumed = 0

    def line(self):
        line = self.stream.readline(LINE_BYTES + 1)
        if line:
            self.consumed += len(line)
            if self.consumed > self.identity[2]:
                raise ValueError(f'{self.label} grew during the check.')
            self.count += 1
            if len(line) > LINE_BYTES or not line.endswith(b'\n'):
                raise ValueError(f'{self.label} row {self.count} exceeds 64 KiB or lacks a final newline.')
            self.digest.update(line)
        return line

    def finish(self):
        if self.line():
            raise ValueError(f'{self.label} extends beyond the requested final step.')
        with folder.relative_parent(self.path.parent, self.path.name) as (parent, name):
            current = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if (self.stream.tell() != self.identity[2] or integrity._identity(os.fstat(self.fd)) != self.identity
                or integrity._identity(current) != self.identity):
            raise ValueError(f'{self.label} changed during the check.')
        return self.digest.hexdigest()


def _scalar(value):
    return type(value) in (int, float, bool, str)


def _row(decode, raw, label, step, fields, limits):
    try:
        row = decode(raw)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f'{label} has an invalid row at step {step}. {exc}') from None
    number = row.pop('step', None)
    if type(number) is not int or number != step:
        raise ValueError(f'{label} needs one consecutive row per update. Expected step {step}.')
    if fields is None:
        valid = 1 <= len(row) <= 64 and all(key.isprintable() and 1 <= len(key) <= 128 for key in row)
    else:
        valid = row.keys() == fields
    if not valid:
        raise ValueError(f'{label} needs the same 1–64 named measurements at every update. Check step {step}.')
    if any(not _scalar(v) and not (isinstance(v, list) and all(map(_scalar, v))) for v in row.values()):
        raise ValueError(f'{label} needs scalars or flat arrays of scalars at step {step}.')
    for field in limits:
        if type(row.get(field)) is not float:
            raise ValueError(f'Only float fields present at every step accept a tolerance. Check {field!r}.')
    return row


def _same(a, b):
    if type(a) is not type(b) or a != b:
        return False
    return not isinstance(a, list) or all(type(x) is type(y) for x, y in zip(a, b))


def _within(a, b, limits):
    if limits is None:
        return False
    absolute, relative = limits
    if math.isinf(a-b):
        # Opposite signs can overflow both the difference and the relative bound.
        return 1 + min(abs(a), abs(b))/max(abs(a), abs(b)) <= relative
    return math.isclose(a, b, abs_tol=absolute, rel_tol=relative)


def _confirmation(root, choice, run):
    try:
        _, snapshot = continuation.read_confirmation(root, choice)
        return snapshot
    except ProjectError as exc:
        raise ProjectError(f'Run {run}. {exc}', exc.code) from None


def compare(control, chain, through, tolerances=None):
    """Visit all attempts at each control step, including superseded observations."""
    if type(through) is not int or not 1 <= through < 2**63:
        raise ValueError('Provide a positive final step below 2**63.')
    limits = _limits(tolerances)
    reports = []
    with ExitStack() as stack:
        baseline = _Trace(stack, Path(control), 'Control')
        traces, confirmations = [], []
        previous = None
        for root, item in chain:
            if previous:
                snapshot = _confirmation(root, previous, item['run'])
                confirmations.append((root, previous, item['run'], snapshot))
            start = previous['step'] if previous else 0
            previous = item['selected']
            stop = previous['step'] if previous else through
            if not start < stop <= through or (previous and stop == through):
                raise ValueError('Expected increasing positive checkpoint steps before the final step.')
            traces.append(_Trace(stack, root/'trace.jsonl', item['run']))
            reports.append(dict(item, first_step=start+1, retained_through=stop, differing_rows=0, mismatched_rows=0))
        if len({trace.identity[:2] for trace in [baseline, *traces]}) != len(traces)+1:
            raise ValueError('Use distinct files for the control and each attempt.')
        if sum(trace.identity[2] for trace in [baseline, *traces]) > MAX_BYTES:
            raise ValueError('Use at most 512 MiB of traces combined.')
        decode = documents.object_reader()
        fields = first_difference = first_mismatch = None
        first_retained = None
        active = []
        next_index = 0
        for step in range(1, through+1):
            line = baseline.line()
            if not line:
                raise ValueError(f'Control trace ended before step {step}.')
            expected = _row(decode, line, baseline.label, step, fields, limits)
            if fields is None:
                fields = frozenset(expected)
            if next_index < len(reports) and reports[next_index]['first_step'] == step:
                active.append(next_index)
                next_index += 1
            for i in active.copy():
                trace, report = traces[i], reports[i]
                raw = trace.line()
                retained = step <= report['retained_through']
                if not raw:
                    if retained:
                        raise ValueError(f"{report['run']} ended before required step {step}.")
                    active.remove(i)
                    continue
                if raw == line:
                    continue
                actual = _row(decode, raw, trace.label, step, fields, limits)
                changed = sorted(key for key in expected if not _same(expected[key], actual[key]))
                if not changed:
                    continue
                report['differing_rows'] += 1
                point = dict(run=report['run'], step=step, fields=changed, retained=retained)
                first_difference = first_difference or point
                failed = [key for key in changed if not _within(expected[key], actual[key], limits.get(key))]
                if failed:
                    report['mismatched_rows'] += 1
                    mismatch = dict(point, fields=failed)
                    first_mismatch = first_mismatch or mismatch
                    if retained:
                        first_retained = first_retained or mismatch
        for trace, report in zip(traces, reports):
            report.update(sha256=trace.finish(), rows=trace.count)
        digest = baseline.finish()
        for root, choice, run, snapshot in confirmations:
            if _confirmation(root, choice, run) != snapshot:
                raise ProjectError(f'The trainer confirmation in continuation.json changed for {run}. '
                                   'Restore the original evidence and retry.', 'stale')
    status = 'different' if first_mismatch else 'within-tolerance' if first_difference else 'exact'
    return dict(format='tuldok_restart_trace_v1', status=status, control_sha256=digest, through=through,
                retained_match=first_retained is None, first_retained_mismatch=first_retained,
                first_difference=first_difference, first_mismatch=first_mismatch,
                tolerances=limits, attempts=reports, repeated=sum(r['rows'] for r in reports)-through,
                scope='Recorded trace fields only. This does not verify checkpoint payloads or unlogged state.')
