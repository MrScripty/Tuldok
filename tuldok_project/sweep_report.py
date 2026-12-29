"""Terminal view of the sweeps and sweep operations. Rankings come from the selected run."""
import json

from .sweeps import DEFAULT_FACTOR


def _text(value):
    # Escape authored metric names, parameter values and diagnostics even on a Unicode terminal.
    return json.dumps(value, ensure_ascii=True)[1:-1]


def _counts(run):
    return ', '.join(f'{count} {state}' for state, count in run['counts'].items() if count) or 'no trials'


def _decisions(trial, rule):
    unit = rule.get('unit', 'step')
    missed = (trial['latest'] or {}).get('skipped_rungs', [])
    for check in sorted(trial['rungs'] + missed, key=lambda item: item['rung']):
        target = f'{unit} {check["at"]}'
        if 'value' not in check:
            yield f'    skipped {target} (no exact score)'
            continue
        observed = check.get('observed_' + unit)
        source = 'observation unknown' if observed is None else f'observed {unit} {observed}'
        decision = 'continue' if check['goes_on'] else 'outside cutoff'
        cutoff = (f'cutoff {check["kept"]} of {check["n"]}' if check['n'] >= rule.get('factor', DEFAULT_FACTOR)
                  else f'{check["n"]} scored, too few to prune')
        yield f'    {target}  {check["value"]} ({source})  {decision}  {cutoff}'
        # Measure from the crossing, which can be later than the score or target.
        crossed = check.get('crossed_step')
        last = (trial['latest'] or {}).get('step')
        if trial['state'] == 'pruned' and not check['goes_on'] and crossed is not None and last is not None:
            if last > crossed:
                yield f'    logged through step {last} after crossing at step {crossed} (gap {last - crossed})'


def lines(report):
    if 'sweeps' in report:
        if not report['sweeps']:
            yield 'No sweeps defined.'
        for item in report['sweeps']:
            run = item['run']
            latest = f'{run["id"]}  {run["state"]}  {_counts(run)}' if run else 'No recorded run'
            yield f'{item["reference"]}  {item["state"]}  {latest}'
        return

    yield f'{report["reference"]}  current state {report["state"]}'
    run = report['run']
    if not run:
        yield 'No recorded run. Review the sweep with tu plan before building.'
        return
    if report['changed']:
        yield 'Sweep definition changed. Showing the rule and objectives recorded at launch.'
    yield (f'Run {run["id"]}  {run["state"]}  {run["seconds"]:.2f} s elapsed  '
           f'{run["trials"]}/{run["budget"]["trials"]} trials  {_counts(run)}')
    if 'minutes' in run['budget']:
        yield f'Time limit {run["budget"]["minutes"]} minutes'
    if run['ended']:
        yield f'Ended by {run["ended"]}'
    if run['problem']:
        yield _text(run['problem'])
    rule = run['strategy']
    if rule['kind'] == 'halving':
        yield (f'Halving on {_text(rule["metric"])} ({rule["better"]}, {rule.get("observation", "latest")})  '
               f'first {rule.get("unit", "step")} {rule["min"]}  factor {rule.get("factor", DEFAULT_FACTOR)}')
    else:
        yield f'Strategy {rule["kind"]}'
    if 'seed' in rule:
        yield f'Search seed {rule["seed"]}'
    for goal in run['objectives']:
        yield f'Objective {_text(goal["metric"])}  {goal["better"]}  {goal.get("take", "last")}'
    best = run['best']
    if best:
        yield f'Best completed on {_text(run["objectives"][0]["metric"])}  #{best["number"]}  {best["value"]}'
    else:
        yield 'No completed trial with a primary score.'
    review = run.get('cutoff_review')
    if review:
        yield (f"Cutoff review · {review['compared']} of {review['scored']} scored completions faced a cutoff"
               f" · {review['outside']} outside")
        example = review['example']
        if example:
            target = f"{rule.get('unit', 'step')} {example['at']}"
            if review['best_count'] == 1:
                yield f"Warning · Best completed trial #{example['number']} fell outside the cutoff for {target}."
            else:
                yield (f"Warning · {review['best_outside']} of {review['best_count']} tied winners fell "
                       f"outside a cutoff, including #{example['number']} for {target}.")
        elif review['best_count'] and not review['best_compared']:
            yield 'No best completed trial faced a cutoff.'
        if run['trials'] > review['scored']:
            yield 'Final rankings are unknown for trials without a completed primary score.'
    if report['frontier']:
        yield 'Frontier  ' + ', '.join(f'#{number}' for number in report['frontier'])
    for trial in report['trials']:
        reuse = '  reused' if trial['reused'] else ''
        step = (trial['latest'] or {}).get('step')
        yield (f'#{trial["number"]}  {trial["state"]}{reuse}  {trial["reference"]}  '
               f'run {trial["run_id"] or "-"}  last logged step {step if step is not None else "-"}')
        yield '  settings ' + json.dumps(trial['values'], sort_keys=True)
        label = 'latest' if trial['state'] == 'running' else 'scores'
        yield f'  {label} ' + json.dumps(trial['objectives'] or {}, sort_keys=True)
        yield from _decisions(trial, rule)
        if trial['problem']:
            yield '  ' + _text(trial['problem'])
    others = [item for item in report['runs'] if item['id'] != run['id']]
    if others:
        yield 'Other recent runs (select with --run ID)'
        for item in others:
            yield f'  {item["id"]}  {item["started_at"]}  {item["state"]}  trials {item["trials"]}'
