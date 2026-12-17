"""One local, explicitly approved working-tree experiment. Never submit it to a worker."""
from copy import deepcopy
import os

from . import builds, dependencies, environments, plan, run_limits, snapshot, store


def _sources(project, target, variables):
    definitions = project._documents(removed=False)
    try:
        code = snapshot.prepare(builds._code_root(project), home=None, scratch=True)
        files, _ = dependencies.capture(definitions[target], definitions, code, runtime_env=variables)
        return files
    except snapshot.SnapshotError as exc:
        raise store.ProjectError(str(exc), exc.code, files=exc.files) from None


def _review(project, step, variables, runtime):
    target = step['target']
    made = plan.review(project, [target], working_files=True, runtime=runtime)
    plan.require_unblocked(made)
    missing = [row['reference'] for row in made['steps'] if row['action'] == 'build' and row['reference'] != target]
    if missing:
        raise store.ProjectError(f'Saved {target}. Review and build prerequisites first: ' + ', '.join(missing)
                                 + '. Then build the saved step with --scratch.', 'not-ready', references=missing)
    if made['counts']['build'] != 1 or project.definition_record(target)['document'] != step['definition']:
        raise store.ProjectError(f'{target} changed. Review the saved definition and runs.', 'stale')
    return made, _sources(project, target, variables)


def execute(directory, step, *, interpreter, variables, confirm, dsn, on_event, variant=None):
    target = step['target']
    with builds.opened(directory, dsn) as project:
        runtime = environments.ensure_connected(project, step['environment'], interpreter)
        made, sources = _review(project, step, variables, runtime)
    run = step['definition']['run']
    limits, = (row['limits'] for row in made['steps'] if row['action'] == 'build')
    review = dict(target=target, plan=made, sources=sorted(sources['files']), variables=sorted(variables),
                  interpreter=runtime['interpreter'], python=runtime['python'], packages=runtime['packages'],
                  outputs=run['outputs'], seconds=limits['wall_seconds'],
                  disk_gb=limits['disk_bytes'] / run_limits.GB, scratch=True)
    if variant is not None:
        review['variant'] = variant

    def approve(_):
        if confirm(deepcopy(review)) is not True:
            return False
        with builds.opened(directory, dsn) as project:
            current, files = _review(project, step, variables, runtime)
            if (current.review != made.review or files != sources
                    or environments.show(project, step['environment'])['interpreter'] != runtime['interpreter']):
                raise store.ProjectError('Trial inputs changed during review. Check the saved step first.', 'stale')
        return True

    done = builds.execute(directory, made, confirm=approve, extra_env=variables, scratch=True, dsn=dsn,
                          on_event=on_event)
    if not done['confirmed']:
        return dict(target=target, state='declined', run=None, seconds=None, problem=None,
                    outputs={}, stdout=None, stderr=None)
    item, = done['steps']
    with builds.opened(directory, dsn) as project:
        row = builds.run_details(project, item['run_id'])
    product = row['product']
    outputs = {name: os.path.join(product['directory'], spec['path'])
               for name, spec in product['outputs'].items()} if product else {}
    return dict(target=target, state=row['state'], run=row['id'], seconds=row['seconds'],
                problem=row['problem'], outputs=outputs,
                stdout=builds.read_log(row['directory'], 'stdout', 0, final=True),
                stderr=builds.read_log(row['directory'], 'stderr', 0, final=True))
