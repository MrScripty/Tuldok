"""Review, save or verify a single predeclared multi-seed ablation."""
from collections import defaultdict
import heapq
import math
import re
import sys

from . import builds, dependencies, matrix_design, plan, precision, result_rows, study_runs, uncertainty, work_budget
from .errors import ProjectError


def _require_built(target, steps):
    for step in steps:
        if step['kind'] == 'environment' or step['action'] == 'built':
            continue
        ref = step['reference']
        # Plan reasons can include private filenames, trainer errors or working paths.
        # Only reproduce the run prefix from a recognized integrity check.
        reason = next(iter(step['reasons']), '')
        changed = re.fullmatch(r'its output content changed since run ([0-9a-f]{12})', reason)
        if changed:
            detail = f"{ref} output content changed since run {changed[1]}. Check the saved output before rebuilding."
        else:
            detail = f"{ref} is {step['state']}. Inspect the build plan for {target} before proceeding."
        raise ProjectError(f'Cannot analyse {target}. {detail}', 'not-ready',
                           references=[ref] if ref == target else [ref, target])


def _check_definitions(project, matrix, finalist, selection):
    target = matrix.target(finalist)
    panel = project.definition_record(target)
    expected_files = matrix.additions(finalist, selection=selection, saved_panel=panel['text'])
    # The panel selects the recipe format. A changed legacy panel would
    # otherwise make untouched recipes appear to be missing comparison links.
    for ref in [target, *(name for name in expected_files if name != target)]:
        row = panel if ref == target else project.definition_record(ref)
        if not row['removed'] and not row['unsaved'] and row['text'] == expected_files[ref]:
            continue
        detail = 'Restore it or start a new design.'
        if row['removed'] or row['unsaved']:
            detail = 'Resolve pending edits before planning a build.'
        elif ref == target:
            recorded = re.match(r'Paired (?:validation|final) panel\. Matrix ([0-9a-f]{64})\.',
                                row['document'].get('description', ''))
            if recorded and recorded[1] != matrix.identity:
                detail = ('The recorded matrix identity differs. Check the design, templates and settings. '
                          'Restore the original inputs or generate a new study under a different name.')
        raise ProjectError(f'{ref} differs from the matrix. {detail}', 'conflict',
                           references=[ref] if ref == target else [ref, target])
    return target


def _runs(project, matrix, finalist, selection):
    target = _check_definitions(project, matrix, finalist, selection)
    steps = plan.build_plan(project, [target])['steps']
    _require_built(target, steps)
    runs = {p['subject']: p['run_id'] for p in builds.products(project, target)}
    if runs.keys() != {matrix.subject(a, s) for a in matrix.panel(finalist) for s in matrix.seeds}:
        raise ProjectError(f'Expected every subject in {target}. Check skipped or outdated products.', 'not-ready')
    return runs


def _group_losses(study, seeds):
    """Find opposing changes among repeated readings for the same case and seed."""
    sign = 1 if study.benchmark['metric']['better'] == 'lower' else -1
    keys = defaultdict(list)
    for key in study.pairs[0][0].rows:
        keys[key[0]].append(key)
    repeated = {case: group for case, group in keys.items() if len(group) > 1}
    if not repeated:
        return None
    mixed = hidden = 0

    def losses():
        nonlocal mixed, hidden
        for seed, (left, right) in zip(seeds, study.pairs, strict=True):
            for case, group in repeated.items():
                deltas = [right.rows[key][0] - left.rows[key][0] for key in group]
                if not min(deltas) < 0 < max(deltas):
                    continue
                mixed += 1
                mean = math.fsum(deltas) / len(group)
                hidden += sign * mean <= 0
                worst = min(range(len(group)), key=lambda i: (-sign * deltas[i], group[i]))
                yield -sign * deltas[worst], case, seed, group[worst][1], mean, len(group)

    examples = []
    for rank, case, seed, labels, mean, count in heapq.nsmallest(5, losses()):
        key = result_rows.group_key(labels)
        examples.append(dict(case=case, seed=seed, group=key if len(key.encode('utf-8')) <= 1024 else None,
                             difference=-sign * rank, mean=mean, readings=count))
    return dict(repeated=len(repeated) * len(seeds), mixed=mixed, hidden=hidden, examples=examples)


def _measurement_groups(examples, panel):
    # A matrix estimate requires identical case and group keys across every pair.
    # Bound navigation metadata independently of the rows used for the mean.
    lookup = {item['case']: item for item in examples}
    for item in examples:
        item.update(groups=[], group_count=0)
    for case, labels in panel.rows:
        if case in lookup:
            item = lookup[case]
            item['group_count'] += 1
            if len(item['groups']) < 16:
                key = result_rows.group_key(labels)
                if len(key.encode('utf-8')) <= 1024:
                    item['groups'].append(key)


def _seed_sensitivity(comparison):
    """Drop one whole fit pair from the declared panel estimate, retaining its weighting."""
    mean = comparison['estimate']['difference']
    pairs = comparison['examples']  # _capture requests every seed, in design order.
    return uncertainty.seed_sensitivity([pair['baseline_seed'] for pair in pairs],
                                        [pair['difference'] for pair in pairs], mean)


def _seed_agreement(by_case, means, sign):
    """Separate unanimous losses from sign changes on the observed seeds."""
    unanimous = mixed = 0
    hidden = {}
    for case, deltas in by_case.items():
        low, high = min(deltas), max(deltas)
        unanimous += low > 0 if sign == 1 else high < 0
        if low < 0 < high:
            mixed += 1
            if sign * means[case] <= 0:
                hidden[case] = high if sign == 1 else low
    examples = []
    for case in heapq.nsmallest(5, hidden, key=lambda c: (-sign * hidden[c], c)):
        deltas = by_case[case]
        examples.append(dict(case=case, difference=means[case], paired_differences=deltas,
                             worst_index=deltas.index(hidden[case])))
    return dict(worse_every_seed=unanimous, mixed=mixed, hidden=len(hidden), examples=examples)


def _regressions(study, *, include_groups=False):
    """Describe the worst changes on this fixed panel. Repeated groups share one case vote per seed."""
    better = study.benchmark['metric'].get('better')
    if better not in ('lower', 'higher'):
        return None
    sign = 1 if better == 'lower' else -1
    by_case = defaultdict(list)
    try:
        for left, right in study.pairs:
            rows = defaultdict(list)
            for key, (baseline, _) in left.rows.items():
                rows[key[0]].append(right.rows[key][0] - baseline)
            for case, deltas in rows.items():
                by_case[case].append(math.fsum(deltas) / len(deltas))
        means = {case: math.fsum(d) / len(d) for case, d in by_case.items()}
    except (ValueError, OverflowError) as error:
        raise ProjectError('Rescale both sides before comparing the per-case changes.', 'invalid') from error
    worse = sorted((case for case, d in means.items() if d * sign > 0), key=lambda c: (-sign * means[c], c))
    examples = [dict(case=case, difference=means[case], paired_differences=by_case[case]) for case in worse[:5]]
    result = dict(cases=len(by_case), worse=len(worse), examples=examples)
    if include_groups:
        agreement = _seed_agreement(by_case, means, sign)
        result['seed_agreement'] = agreement
        shown = examples + agreement['examples']
        if shown:
            _measurement_groups(shown, study.pairs[0][0])
    return result


def _capture(project, matrix, finalist=None, *, validation=None, selection=None, retain=None, report=False,
             secondary_metric=None):
    runs = _runs(project, matrix, finalist, selection)
    selected = None
    fits, comparisons, cases, regressions = {}, {}, set(), {}
    analysis = matrix.analysis or {'unit': 'fit'}
    sources = set()
    for arm in matrix.panel(finalist)[1:]:
        pairs = [(runs[matrix.subject(matrix.control, s)], runs[matrix.subject(arm, s)]) for s in matrix.seeds]
        study = study_runs.read(project, matrix.metric, pairs,
                                secondary_metric=secondary_metric if arm == retain else None)
        for seed, pair in zip(matrix.seeds, study.pairs, strict=True):
            for side, panel in zip((matrix.control, arm), pair, strict=True):
                name = matrix.subject(side, seed)
                fit = panel.evidence['fit']
                if (not fit or fit['reference'] != 'recipes/' + name or fit['seed'] != seed
                        or panel.evidence['subject'] != name):
                    raise ProjectError(f'Check the recorded fit and seed for {name}.', 'invalid')
                if validation and fit['run'] != validation['fits'][name]['run']:
                    raise ProjectError('Final evaluation must reuse the validation fits.', 'invalid')
                if name not in fits:
                    fits[name] = work_budget.matrix_fit(project, name, fit['run'], matrix.plans[side], matrix.recovery)
                _, checked = fits[name]
                if checked['run'] != fit['run']:
                    raise ProjectError('The matrix control changed between comparisons.', 'invalid')
                if 'recovery' in checked:
                    attempts = [a['run'] for a in checked['recovery']['attempts']]
                    fit['attempts'] = attempts
                    panel.evidence['training_runs'] = sorted(set(panel.evidence['training_runs']).union(attempts))
                cases.update(case for case, labels in panel.rows)
                if analysis['unit'] == 'fit-source':
                    outer = analysis['group_by'][0]
                    sources.update(dict(labels).get(outer) for case, labels in panel.rows)
        comparisons[arm] = uncertainty.analyse(study, limit=len(matrix.seeds), **analysis)
        if report and comparisons[arm]['status'] == 'estimated':
            comparisons[arm]['seed_sensitivity'] = _seed_sensitivity(comparisons[arm])
        if arm == retain:
            selected = study
        regressions[arm] = (_regressions(study, include_groups=report) if comparisons[arm]['estimate'] else None)
        if report and regressions[arm] and regressions[arm]['cases'] < len(study.pairs[0][0].rows):
            regressions[arm]['group_losses'] = _group_losses(study, matrix.seeds)
    evidence = dict(runs=runs, fits=work_budget.verify_matrix(fits),
                    comparisons=comparisons,
                    regressions=regressions,
                    complete=all(c['status'] == 'estimated' for c in comparisons.values()))
    return evidence, cases, sources, selected


def _selection(project, matrix, finalist, current, report):
    # A fresh checkout has different run IDs. Preserve the original selection in Git
    # and make a changed panel visible even if the replay produces identical metrics.
    if not report:
        return current
    doc = project.definition_record(matrix.target(finalist))['document']
    match = re.search(r' Validation runs ([0-9a-f]{64})\.$', doc.get('description', ''))
    if not match:
        raise ProjectError('Restore the saved final benchmark and validation run digest.', 'conflict')
    return match[1]


def _stage(project, additions, review, save, *, stage_only):
    if save is None:
        with project._connection.transaction(force_rollback=True):
            project.create_definitions(additions)
    else:
        if review != save:
            raise ProjectError('Matrix review changed. Preview this design again before saving.', 'conflict')
        project.create_definitions(additions)
        if not stage_only:
            project.save()


def run(project, design, *, save=None, report=False, finalist=None, expected_target=None, stage_only=False,
        target_half_width=None, plan_only=False):
    if type(plan_only) is not bool or (plan_only and (report or save is not None or stage_only)):
        raise ProjectError('Plan a saved matrix separately from saving or reporting it.', 'invalid')
    if type(report) is not bool or (report and save is not None):
        raise ProjectError('Choose either a report or a save.', 'invalid')
    validation = report and finalist is None
    if target_half_width is not None and (not validation or type(target_half_width) not in (int, float)
                                          or not 0 < target_half_width <= sys.float_info.max):
        raise ProjectError('Choose a positive finite target half width for a validation report only.', 'invalid')
    matrix = matrix_design.expand(project, design, validation_report=validation or (plan_only and finalist is None))
    if expected_target is not None and expected_target != matrix.target(finalist):
        raise ProjectError('Choose the matching matrix benchmark and supply the finalist only for a final panel.', 'invalid')
    result, _ = _run(project, matrix, save, report, finalist, stage_only=stage_only, plan_only=plan_only)
    if validation:
        result['followup'] = {arm: precision.plan(item, matrix.total, target_half_width)
                              for arm, item in result['comparisons'].items()}
    return result


def sensitivity(project, design, metric, arm, final, *, unit, group_by, limit, interval_method,
                secondary_metric=None, change=None, omit_one_fit=False):
    """Check an interval, paired change or another declared outcome on the same verified panel."""
    matrix = matrix_design.expand(project, design, validation_report=not final)
    if metric != matrix.metric:
        raise ProjectError('Use the metric declared in the matrix.', 'invalid')
    if not isinstance(arm, str) or arm not in matrix.panel()[1:]:
        raise ProjectError('Select one non-control matrix arm with --arm.', 'invalid')
    primary = matrix.analysis or {'unit': 'fit'}
    if unit != primary['unit'] or group_by != primary.get('group_by', []):
        raise ProjectError('Keep the declared matrix unit and group order for interval checks.', 'invalid')
    report, study = _run(project, matrix, save=None, report=True, finalist=arm if final else None, retain=arm,
                         secondary_metric=secondary_metric)
    if not report['complete']:
        raise ProjectError('Resolve incomplete or descriptive matrix comparisons first.', 'not-ready')
    if secondary_metric is not None:
        study = uncertainty.secondary_panel(study, group_by)
    result = uncertainty.analyse(study, unit=unit, group_by=group_by, limit=limit,
                                 interval_method=interval_method, change=change, omit_one_fit=omit_one_fit)
    result['matrix'] = dict(identity=matrix.identity, stage=report['stage'], arm=arm, control=matrix.control,
                            primary=primary, primary_interval=report['comparisons'][arm]['interval'])
    if final:
        result['matrix']['selection'] = report['selection']
    if secondary_metric is not None:
        result['matrix'].update(primary_metric=metric, primary_estimate=report['comparisons'][arm]['estimate'])
        if change is None:
            result['warnings'].append('Exploratory outcome. Intervals are unadjusted for multiple comparisons.')
    if change is not None:
        result['warnings'].append('Exploratory change between conditions. No adjustment for multiple comparisons.')
    result['warnings'].append(f"Secondary {report['stage']} interval check for {arm}. "
                              "Keep the declared matrix analysis as primary.")
    result['warnings'].extend(report['warnings'])
    return result


def _run(project, matrix, save, report, finalist, *, retain=None, stage_only=False, secondary_metric=None,
         plan_only=False):
    arms = matrix.panel(finalist)
    result = dict(format='tuldok_matrix_review_v1', matrix=matrix.identity, name=matrix.name,
                  stage='final' if finalist else 'validation', target=matrix.target(finalist),
                  control=matrix.control, finalist=finalist, metric=matrix.metric, seeds=matrix.seeds,
                  plans=matrix.plans, per_fit_flops=str(matrix.total),
                  training_flops=str(matrix.total * len(matrix.seeds) * len(matrix.plans)),
                  subjects=[matrix.subject(a, s) for s in matrix.seeds for a in arms],
                  warnings=['FLOPs are trainer estimates. Check the convention, seed handling and case provenance.'])
    if matrix.analysis:
        result['uncertainty'] = matrix.analysis
    if matrix.recovery:
        result['recovery'] = matrix.recovery
        result['warnings'].append('Match effective updates only. Actual compute can differ because interrupted '
                                  'work may be repeated. Each work window times a single attempt.')
    if matrix.analysis.get('unit') in uncertainty.CROSSED:
        result['warnings'].append('Comparisons share controls. Marginal intervals assume independent samples '
                                  'of training seeds and panel units.')
    else:
        result['warnings'].append('Comparisons share controls. Intervals are marginal and conditional on the cases.')
    validation, cases, sources, selection = None, set(), set(), None
    if finalist:
        # Keep navigation and seed sensitivity out of the reviewed validation fingerprint.
        validation, cases, sources, _ = _capture(project, matrix, report=report or plan_only)
        if not validation['complete']:
            raise ProjectError('Resolve all incomplete or descriptive validation pairs before selection.', 'not-ready')
        current = dependencies.fingerprint(validation['runs'])
        selection = _selection(project, matrix, finalist, current, report or plan_only)
        result['selection'] = dict(original=selection, current=current, same_runs=current == selection)
        if selection != current:
            result['warnings'].append('The validation runs changed since selection. Treat this as a new evaluation.')
        result['validation'] = validation
        result['warnings'].append('Final evaluation reuses the selected fits. Selection can bias fit-level inference.')
    if plan_only:
        target = _check_definitions(project, matrix, finalist, selection)
        made = plan.review(project, [target])
        if finalist and not result['selection']['same_runs']:
            made['notes'].append('The validation runs changed since selection. Treat this as a new evaluation.')
        return made, None
    if report:
        evidence, observed, observed_sources, study = _capture(
            project, matrix, finalist, validation=validation, selection=selection, retain=retain, report=True,
            secondary_metric=secondary_metric)
        if cases & observed:
            raise ProjectError('Validation and test case IDs overlap. Review the panels before interpreting results.',
                               'invalid')
        if sources & observed_sources:
            raise ProjectError('Validation and test source IDs overlap. Reserve independent sources for testing.',
                               'invalid')
        for name, fit in evidence['fits'].items():
            if 'recovery' in fit:
                cost = fit['recovery']
                gap = cost['logged_step_gap']
                result['warnings'].append(
                    f"{name} used {len(cost['attempts'])} attempts in {cost['attempt_seconds']:.3f} command seconds. "
                    f"Logs show {gap if gap is not None else 'an unknown number of'} updates beyond checkpoints.")
        return dict(result, action='report', **evidence), study
    if not finalist:
        result['warnings'].append('Recipes include the full JSON settings inline. Check for private values before saving.')
    additions = matrix.additions(finalist, selection=selection)
    review = dependencies.fingerprint([project.project_id, matrix.identity, additions, validation])
    _stage(project, additions, review, save, stage_only=stage_only)
    action = 'preview' if save is None else 'staged' if stage_only else 'saved'
    return dict(result, action=action, review=review,
                definitions=list(additions)), None
