"""A short view of one complete local plan. No launch authority travels with this view."""
from collections import Counter, defaultdict

from . import plan


def _example(step):
    reasons = step['reasons']
    causes = step['blocked_by']
    return dict(reference=step['reference'], state=step['state'], action=step['action'],
                reasons=reasons[:2], more_reasons=max(0, len(reasons)-2),
                causes=causes[:2], more_causes=step['blocked_by_more']+max(0, len(causes)-2))


def summarize(made):
    """Count all scheduled work before selecting examples. Preserve advisory notes verbatim."""
    steps = made['steps']
    by_kind = defaultdict(Counter)
    attention = defaultdict(list)
    evaluations = skipped = trials = 0
    for step in steps:
        action, kind = step['action'], step['kind']
        by_kind[kind][action] += 1
        if action in ('blocked', 'set-up', 'build'):
            attention[action].append(step)
        if kind == 'benchmark':
            skipped += len(step['subjects']['skipped'])
            if action == 'build':
                evaluations += len(step['subjects']['run'])
        if kind == 'sweep' and action == 'build':
            trials += step['trials']
    pending = attention['blocked'] + attention['set-up'] + attention['build']
    examples = [_example(step) for step in pending[:8]]
    return dict(format='tuldok_plan_impact_v1', targets=made['targets'], every=made['every'],
                buildable=made['buildable'], blocked_targets=made['blocked_targets'],
                counts=made['counts'], by_kind=dict(by_kind), gpu_steps=made['gpu_steps'],
                limits=plan.launch_totals(steps), evaluations=evaluations, skipped=skipped, trial_cap=trials,
                scratch=made.get('scratch', False), exploratory_reuse=plan.reuses_exploratory_work(made),
                recovery=made.get('recover', False), continuation='continuation' in made,
                request_problem=made.get('request_problem'), notes=made['notes'],
                examples=examples, more_definitions=len(pending)-len(examples),
                scope='Preview only. Use the full plan for commands, dependencies and review. '
                      'Launch limits describe pending work. Sweeps may stop early.')


def lines(view):
    yield 'Selected targets · ' + ', '.join(view['targets'])
    if not view['buildable']:
        yield 'Blocked targets · ' + ', '.join(view['blocked_targets'])
    for kind, counts in sorted(view['by_kind'].items()):
        yield kind + ' · ' + ' · '.join(f'{action} {count}' for action, count in sorted(counts.items()))
    yield (f"Pending evaluations {view['evaluations']} · skipped subjects {view['skipped']} · "
           f"up to {view['trial_cap']} sweep trials · GPU steps {view['gpu_steps']}")
    limits = view['limits']
    yield (f"Up to {limits['launches']} launches · declared {limits['disk_gb']:.6g} GB "
           f"({limits['disk_unknown']} undeclared) · {limits['wall_hours']:.6g} run hours "
           f"({limits['wall_unknown']} undeclared)")
    for key, message in [('scratch', 'Working files'), ('exploratory_reuse', 'Includes exploratory reuse'),
                         ('recovery', 'Recovery plan'), ('continuation', 'Checkpoint continuation')]:
        if view[key]:
            yield message
    if view['request_problem']:
        yield view['request_problem']
    for row in view['examples']:
        yield f"{row['action']} {row['reference']} · {row['state']}"
        for reason in row['reasons']:
            yield '  ' + reason
        for cause in row['causes']:
            yield f"  {cause['reference']} · {cause['reason'] or cause['rebuild']}"
        omitted = row['more_reasons'] + row['more_causes']
        if omitted:
            yield f'  {omitted} further reasons or causes in the full plan'
    if view['more_definitions']:
        yield f"{view['more_definitions']} further definitions need attention"
    yield from view['notes']
    yield view['scope']
