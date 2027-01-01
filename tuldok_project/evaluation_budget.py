"""Forecast a full benchmark repeat from the recorded runs of one build."""
from datetime import timedelta
import json
from statistics import median

from . import builds, documents
from .errors import ProjectError

MAX_SUBJECTS = 4096
MICROSECOND = timedelta(microseconds=1)


def group_durations(times, jobs):
    """cpu_jobs.run waits for each consecutive group, including the final short group."""
    return [max(times[i:i + jobs]) for i in range(0, len(times), jobs)]


def _panel(project, selector, jobs, pilot=None):
    run = builds.find_run(project, selector)
    baseline = pilot['run'] if pilot else run
    # Compare potentially large or private records in place. Only the revision
    # identity may vary in the launch environment of the second build.
    reference, plan, commit, raw, compatible, changed = project._execute(
        """SELECT r.reference, r.plan_id, r.commit, r.definition,
                  r.reference = p.reference AND r.definition = p.definition
                  AND r.environment = p.environment
                  AND r.env - 'TULDOK_SNAPSHOT_COMMIT' = p.env - 'TULDOK_SNAPSHOT_COMMIT',
                  r.dependencies <> p.dependencies
           FROM {schema}.runs r, {schema}.runs p WHERE r.id = %s AND p.id = %s""",
        (run, baseline)).fetchone()
    if not reference.startswith('benchmarks/') or not plan or not commit:
        raise ProjectError('Choose a benchmark run with a recorded plan and revision.', 'invalid')
    if pilot and plan == pilot['plan']:
        raise ProjectError('Choose another completed evaluation plan for the actual measurement.', 'invalid')
    if not compatible or changed is None:
        raise ProjectError('Use the same benchmark definition and recorded environment with source history.', 'invalid')
    try:
        document = json.loads(raw)
        if (not isinstance(document, dict) or document.get('kind') != 'benchmark'
                or not isinstance(document.get('run'), dict) or documents.schema_problems('benchmark', document)):
            raise ValueError
    except (ValueError, RecursionError):
        raise ProjectError('Invalid saved benchmark definition.', 'invalid') from None
    subjects = documents.benchmark_subjects(document)
    names = [s['name'] for s in subjects]
    by_name = dict(zip(names, subjects))
    if not 1 <= len(names) <= MAX_SUBJECTS or len(by_name) != len(names):
        raise ProjectError(f'Choose a panel of 1 to {MAX_SUBJECTS} distinct subjects.', 'invalid')
    if jobs > 1 and document['run'].get('resources', {}).get('gpu'):
        raise ProjectError('GPU evaluations run serially. Use one evaluation job.', 'invalid')
    rows = project._execute(
        """SELECT r.subject, r.started_at, r.finished_at, r.bytes, r.inputs,
                  r.state = 'succeeded' AND NOT r.scratch AND r.commit = s.commit
                  AND r.definition = s.definition AND r.environment = s.environment
                  AND r.env = s.env AND r.dependencies = s.dependencies
           FROM {schema}.runs s JOIN {schema}.runs r
             ON r.plan_id = s.plan_id AND r.reference = s.reference
           WHERE s.id = %s LIMIT %s""", (run, len(names) + 1)).fetchall()
    if len(rows) != len(names) or {row[0] for row in rows} != set(names):
        raise ProjectError('Choose one complete evaluation plan with every subject exactly once.', 'invalid')
    times = {}
    inputs = {}
    size = 0
    for name, start, end, count, links, valid in rows:
        if not valid or not start or not end or end <= start or count is None or count < 0:
            raise ProjectError('Each evaluation needs a successful committed run, timing and output size.', 'invalid')
        if not documents.recorded_inputs(dict(document, subjects=[by_name[name]]), name, links):
            raise ProjectError('Incomplete evaluation input records.', 'invalid')
        times[name] = (start, end)
        inputs[name] = links
        size += count
    if pilot and inputs != pilot['inputs']:
        raise ProjectError('Use the same recorded input runs for every evaluation subject.', 'invalid')
    ordered = [times[name] for name in names]
    start = min(a for a, _ in ordered)
    end = max(b for _, b in ordered)
    return dict(run=run, plan=plan, commit=commit, reference=reference, inputs=inputs, times=ordered,
                seconds=(end - start) // MICROSECOND / 1e6, bytes=size, sources_changed=changed)


def _matches_schedule(times, jobs):
    """Require observable overlap in each parallel group and none across groups."""
    previous = None
    for i in range(0, len(times), jobs):
        group = times[i:i + jobs]
        if previous and min(a for a, _ in group) < previous:
            return False
        if max(a for a, _ in group) >= min(b for _, b in group):
            return False
        previous = max(b for _, b in group)
    return True


def _summary(panel):
    return {key: panel[key] for key in ('run', 'plan', 'commit', 'seconds', 'bytes')}


def forecast(project, run, hours, jobs, actual):
    if type(jobs) is not int or not 1 <= jobs <= 4:
        raise ProjectError('Choose 1 to 4 evaluation jobs.', 'invalid')
    pilot = _panel(project, run, jobs)
    durations = [(end - start) // MICROSECOND for start, end in pilot['times']]
    groups = group_durations(durations, jobs)
    micros = sum(groups)
    spread = dict(count=len(groups), minimum=min(groups) / 1e6, median=median(groups) / 1e6,
                  maximum=max(groups) / 1e6)
    repeats = int(hours * 3_600_000_000) // micros
    estimate = dict(seconds=micros / 1e6, bytes=pilot['bytes'], repeats=repeats)
    report = dict(format='tuldok_evaluation_budget_v1', reference=pilot['reference'], hours=hours,
                  evaluation_jobs=jobs, subjects=len(durations), pilot=_summary(pilot), forecast=estimate,
                  group_seconds=spread, pilot_matches_schedule=_matches_schedule(pilot['times'], jobs))
    if actual is not None:
        observed = _panel(project, actual, jobs, pilot)
        if not _matches_schedule(observed['times'], jobs):
            raise ProjectError('Observed group timing does not match the requested evaluation jobs.', 'invalid')
        report['actual'] = dict(_summary(observed), sources_changed=observed['sources_changed'],
                                seconds_error=estimate['seconds'] - observed['seconds'],
                                bytes_error=estimate['bytes'] - observed['bytes'])
    return report
