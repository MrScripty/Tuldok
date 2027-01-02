"""Saved comparisons on complete paired panels in trusted exports."""
from array import array
from contextlib import contextmanager
import hashlib
import json
import math
import posixpath

from . import check, documents, folder, saved_cases, saved_products, snapshot, study_limits


def factor(option, values):
    if (not isinstance(values, (list, tuple)) or len(values) != 3
            or any(not isinstance(x, str) or not x or x.strip() != x or not x.isprintable() for x in values)
            or values[1] == values[2]):
        raise ValueError(f'For {option} give one field and two distinct labels in order.')
    return list(values)


_HISTORICAL_LIMIT = study_limits.MAX_BYTES


def _recipe_budget(limit):
    def charge(size):
        nonlocal limit
        limit -= size
        if limit < 0:
            raise ValueError('Use at most 64 MiB of recipe definitions and settings combined.')
    return charge


def _recipes(revision, manifest, subjects, *, charge=None, expected=None):
    paths = [s.get('recipe') for s in subjects]
    if (any(not documents.parse_reference(ref) or not ref.startswith('recipes/') for ref in paths)
            or len(set(paths)) != len(paths)):
        raise ValueError('Choose a distinct recipe for each benchmark subject.')
    files = revision.required({ref+'.json': folder.DEFINITION_LIMIT for ref in paths}, {})
    if files is None:
        raise ValueError('Restore all recipe definitions at the evaluation commit.')
    if expected is not None:
        files = _matching_files(paths, files, expected)
    base = snapshot.committed_code_root(revision.prefix, manifest.get('code_root', '.'))
    charge = charge or _recipe_budget(study_limits.MAX_BYTES)
    for batch, size in _recipe_groups(subjects, files, base):
        charge(size)
        paths = [path for _, _, path in batch if path is not None]
        settings = revision.required_regular(paths, folder.DEFINITION_LIMIT) if paths else iter(())
        for subject, run, path in batch:
            if path is not None:
                raw = next(settings)
                charge(len(raw))
                try:
                    run['settings'] = documents.decode(raw)
                except documents.DocumentError as exc:
                    raise ValueError(f'Check {path} at {revision.commit}. {exc}') from exc
            yield subject, run


def _matching_files(paths, files, expected):
    for ref, raw in zip(paths, files, strict=True):
        if raw != expected[ref].encode():
            raise ValueError(f'{ref} differs from the historical matrix.')
        yield raw


def _recipe_groups(subjects, files, base):
    """Collect settings requests without retaining an entire study of decoded recipes."""
    batch, size = [], 0
    for subject, raw in zip(subjects, files, strict=True):
        if batch and (len(batch) == 64 or size + len(raw) > 1 << 20):
            yield batch, size
            batch, size = [], 0
        size += len(raw)
        doc = documents.decode(raw)
        if documents.schema_problems('recipe', doc) or doc.get('kind') != 'recipe':
            raise ValueError(f"Invalid recipe for {subject['name']}.")
        check.check_execution(doc, 'recipe', subject['recipe']+'.json', saved_cases.reject_error)
        run = dict(doc.get('run', {}))
        path = None
        if 'settings_file' in run:
            if 'settings' in run:
                raise ValueError('Use one source of recipe settings.')
            path = run.pop('settings_file')
            if base is None or documents.relative_path_problem(path):
                raise ValueError('Use a regular settings file inside the committed code root.')
            path = posixpath.join(base, path)
        words = [*run.get('command', []), *run.get('env', {}).values()]
        if not any('settings' in documents.placeholders(word) for word in words):
            raise ValueError(f"Expected {subject['name']} to read {{settings}}.")
        batch.append((subject, run, path))
    if batch:
        yield batch, size


def _arm_label(value, arm_type, field, subject):
    # Keep JSON object keys stable. Python considers True equal to 1.
    recorded = {str: 'string', int: 'integer', bool: 'boolean'}.get(type(value))
    if not recorded:
        raise ValueError(f"Check {field} for {subject}. Each recipe needs a string, integer or boolean setting.")
    if recorded != arm_type:
        raise ValueError(f"Check {field} for {subject}. Expected {arm_type}, found {recorded}. "
                         f"For {recorded} settings use --arm-type {recorded} (arm_type='{recorded}' in Python).")
    return value if recorded == 'string' else json.dumps(value)


def _execution(run):
    return hashlib.sha256(json.dumps(run, sort_keys=True, allow_nan=False).encode()).digest()


def _check_earlier_fits(project, project_id, earlier):
    charge = _recipe_budget(_HISTORICAL_LIMIT)
    for commit, requests in earlier.items():
        revision = snapshot.ProjectDocuments(project, commit=commit)
        snapshot.require_commit(revision.top, commit, exact=True)
        files = revision.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT}, {})
        if files is None:
            raise ValueError(f'Restore the project manifest at fit commit {commit}.')
        raw, = files
        charge(len(raw))
        manifest = documents.decode(raw)
        if documents.schema_problems('project', manifest) or manifest['id'] != project_id:
            raise ValueError(f'Invalid project identity at fit commit {commit}.')
        subjects = [subject for subject, _, _ in requests.values()]
        for subject, run in _recipes(revision, manifest, subjects, charge=charge):
            _, run_id, expected = requests[subject['name']]
            if _execution(run) != expected:
                raise ValueError(f'Fit {run_id} at {commit} has different recipe execution or settings '
                                 f'from the evaluation of {subject["name"]}.')


def checked_recipes(project, revision, manifest, doc, rows, trace, *, expected=None):
    """Consume the full roster to check earlier fit commits before using a comparison."""
    subjects = doc['subjects']
    by_name = {row['subject']: row for row in rows}
    if len(subjects) != len(rows) or {s['name'] for s in subjects} != by_name.keys():
        raise ValueError('Export every subject declared by this benchmark, including every arm of every seed.')
    earlier = {}
    by_id = {item['run_id']: item for item in trace['products']} if trace else {}
    for subject, run in _recipes(revision, manifest, subjects, expected=expected):
        if trace:
            fit_id = by_name[subject['name']]['inputs'][documents.RECIPE_INPUT]['run_id']
            fit = by_id[fit_id]
            if fit['subject'] or fit['reference'] != subject['recipe']:
                raise ValueError(f"Expected fit {fit_id} to be the recipe for {subject['name']}.")
            if not documents.recorded_inputs({'run': run}, '', fit['inputs']):
                raise ValueError(f'Fit {fit_id} has input links that disagree with {subject["recipe"]}.')
            if fit['commit'] != revision.commit:
                earlier.setdefault(fit['commit'], {})[subject['name']] = (subject, fit_id, _execution(run))
        yield subject, run, saved_products.product_identity(by_name[subject['name']])
    _check_earlier_fits(project, manifest['id'], earlier)


def _roster(revision, doc, manifest, rows, arms, keys, arm_type, *, project, trace):
    """Use the benchmark roster, never infer pairings from subject names or run order."""
    field, *labels = arms
    pairs, signatures = {}, {}
    for subject, run, identity in checked_recipes(project, revision, manifest, doc, rows, trace):
        settings = run.get('settings', {})
        if not isinstance(settings, dict):
            raise ValueError('Use an object for recipe settings.')
        coordinates = tuple(settings.pop(key, None) for key in keys)
        arm = _arm_label(settings.get(field), arm_type, field, subject['name'])
        if any(type(x) is not int for x in coordinates) or arm not in labels:
            raise ValueError(f"Check {', '.join(keys)} and {field} for {subject['name']}. "
                             "Expected integer coordinates and one of the declared arm labels.")
        index = coordinates[0] if len(keys) == 1 else coordinates
        pair = pairs.setdefault(index, {})
        if arm in pair:
            raise ValueError(f'Duplicate {arm} evaluation at {index}.')
        # Switches require the same execution across arms too. Seed comparisons
        # only require consistency within each arm.
        if len(keys) > 1:
            del settings[field]
        scope = arm if len(keys) == 1 else None
        signature = json.dumps([subject.get('argument'), run], sort_keys=True)
        if signature != signatures.setdefault(scope, signature):
            raise ValueError(f'Recipe execution or subject argument varies beyond the matched settings in {arm}.')
        pair[arm] = identity
    for index, pair in pairs.items():
        if len(pair) != len(labels):
            raise ValueError(f'Missing a paired arm at {index}.')
    return {i: {arm: pairs[i][arm] for arm in labels} for i in sorted(pairs)}


def _panel(values, subject, change, split, count):
    cells = {}
    for row in values:
        group = dict(row.pairs)
        labels = group.get(split[0]), group.get(change[0])
        if (len(group) != 2 or labels[0] not in split[1:] or labels[1] not in change[1:]
                or row.value is None):
            raise ValueError(f'Check {subject}, {row.case!r}, {row.group!r}. Expected both group labels and a score.')
        cells.setdefault(row.case, {})[labels] = row.value
    if len(cells) != count:
        raise ValueError(f'Expected {count} distinct cases for {subject}, found {len(cells)}.')
    keys = [(level, condition) for level in split[1:] for condition in change[1:]]
    matrix = []
    for case in sorted(cells):
        for key in keys:
            if key not in cells[case]:
                raise ValueError(f'Missing {key!r} for {subject}, case {case!r}.')
        matrix.append(tuple(cells[case][key] for key in keys))
    return set(cells), matrix


def _mean(values):
    answer = math.fsum(values) / len(values)
    if not math.isfinite(answer):
        raise ValueError('Rescale the observations before comparing them.')
    return answer


def _direction(values, *, seeds=False):
    # The smallest remaining mean drops the largest value. Sum the remaining
    # terms directly to avoid cancellation when one observation dominates.
    bounds = None
    rank = sorted(range(len(values)), key=values.__getitem__) if seeds and len(values) >= 3 else None
    if len(values) > 1:
        ordered = [values[i] for i in rank] if rank else sorted(values)
        bounds = [_mean(ordered[:-1]), _mean(ordered[1:])]
    result = dict(positive=sum(v > 0 for v in values), negative=sum(v < 0 for v in values),
                  tied=values.count(0), omit_one_range=bounds)
    if rank:
        # Extremes drop the two largest or two smallest observations.
        # Keep positions in the run order, including when values tie.
        middle = len(ordered)//2
        result['median'] = ordered[middle] if len(ordered) % 2 else _mean(ordered[middle-1:middle+1])
        result['omit_two_range'] = [_mean(ordered[:-2]), _mean(ordered[2:])]
        result['omit_two_indices'] = [sorted(rank[-2:]), sorted(rank[:2])]
    return result


def _summary(matrix):
    seeds = [_mean(row) for row in matrix]
    cases = [_mean(column) for column in zip(*matrix, strict=True)]
    return dict(mean=_mean(seeds), seed=_direction(seeds, seeds=True), case=_direction(cases), by_seed=seeds)


def _reversals(before, after, sign):
    """Count strict wins in opposite directions within each matched case."""
    by_seed = [0] * len(before)
    case_mean = strict_majority = both = unanimous = 0
    for left, right in zip(zip(*before, strict=True), zip(*after, strict=True), strict=True):
        flipped = sign * _mean(left) > 0 > sign * _mean(right)
        votes = 0
        for seed, (a, b) in enumerate(zip(left, right, strict=True)):
            if sign * a > 0 > sign * b:
                by_seed[seed] += 1
                votes += 1
        majority = 2 * votes > len(before)
        case_mean += flipped
        strict_majority += majority
        both += flipped and majority
        unanimous += votes == len(before)
    return dict(case_mean=case_mean, strict_majority=strict_majority, both=both,
                unanimous=unanimous, by_seed=by_seed)


def _summarize(gaps, split, better):
    def matrix(measure):
        return [[measure(*cell) for cell in row] for row in gaps]

    def contrast(level, before, after):
        left, right = matrix(before), matrix(after)
        change = [[b-a for a, b in zip(x, y, strict=True)] for x, y in zip(left, right, strict=True)]
        result = dict(level=level, before=_summary(left), after=_summary(right), change=_summary(change))
        if level is None:
            sign = 1 if better == 'higher' else -1
            result['reversals'] = dict(candidate_to_baseline=_reversals(left, right, sign),
                                       baseline_to_candidate=_reversals(left, right, -sign))
        return result

    first = contrast(split[1], lambda a, b, c, d: a, lambda a, b, c, d: b)
    second = contrast(split[2], lambda a, b, c, d: c, lambda a, b, c, d: d)
    pooled = contrast(None, lambda a, b, c, d: (a+c)/2, lambda a, b, c, d: (b+d)/2)
    interaction = _summary(matrix(lambda a, b, c, d: (d-c) - (b-a)))
    return dict(pooled=pooled, levels=[first, second], interaction=interaction)


def _case_details(cases, selected, panels, gaps, split):
    positions = {case: i for i, case in enumerate(sorted(cases))}

    def score(index, columns):
        readings = []
        for (base, candidate), differences in zip(panels, gaps, strict=True):
            readings.append(dict(baseline=_mean([base[index][j] for j in columns]),
                                 candidate=_mean([candidate[index][j] for j in columns]),
                                 gap=_mean([differences[index][j] for j in columns])))
        return dict(by_seed=readings, **{k: _mean([r[k] for r in readings])
                                         for k in ('baseline', 'candidate', 'gap')})

    rows = []
    for case in positions if selected is None else selected:
        if case not in positions:
            raise ValueError(f'No reading for case {case!r} in the selected metric.')
        i = positions[case]
        # _panel stores each split level's before and after readings together.
        levels = [dict(level=label, before=score(i, [j]), after=score(i, [j+1]))
                  for label, j in zip(split[1:], (0, 2), strict=True)]
        pooled = dict(before=score(i, [0, 2]), after=score(i, [1, 3]))
        rows.append(dict(case=case, pooled=pooled, levels=levels))
    return rows


def compare(project, root, benchmark, metric, *, arms, seed_key, change, split, arm_type='string',
            case_ids=None, all_cases=False, verify_inputs=False, expect_inventory=None):
    if type(all_cases) is not bool or (all_cases and case_ids is not None):
        raise ValueError('Choose case IDs or set all_cases=True, never both.')
    if case_ids is not None and (not isinstance(case_ids, (list, tuple)) or not case_ids
                                 or not all(isinstance(k, str) and k for k in case_ids)
                                 or len(set(case_ids)) != len(case_ids)):
        raise ValueError('Choose a nonempty list of distinct case IDs.')
    arms, change, split = (factor(k, v) for k, v in [('arms', arms), ('change', change), ('split', split)])
    if not isinstance(seed_key, str) or not seed_key.strip() or arms[0] == seed_key or change[0] == split[0]:
        raise ValueError('Choose distinct arm and seed settings and distinct change and split fields.')
    with study(project, root, benchmark, metric, arms, (seed_key,), arm_type,
               verify_inputs=verify_inputs, expect_inventory=expect_inventory) as (context, roster, read, _):
        count = context['cases']
        if 8 * count * len(roster) > study_limits.MAX_ROWS:
            raise ValueError('Choose at most 200,000 measurements of the selected metric.')
        pairs = [dict(seed=seed, baseline=r[arms[1]], candidate=r[arms[2]]) for seed, r in roster.items()]
        cases, gaps = None, []
        retained = [] if all_cases or case_ids is not None else None
        for pair in pairs:
            panels = []
            for side in ('baseline', 'candidate'):
                row = pair[side]
                current, panel = _panel(read(row), row['subject'], change, split, count)
                if cases is not None and current != cases:
                    raise ValueError(f"Case IDs differ for {row['subject']}.")
                cases = current
                panels.append(panel)
            if retained is not None:
                retained.append(panels)
            gaps.append([tuple(b-a for a, b in zip(left, right, strict=True))
                         for left, right in zip(*panels, strict=True)])
    if retained is not None:
        context['case_details'] = _case_details(cases, case_ids, retained, gaps, split)
    return dict(format='tuldok_saved_conditions_v1', **context, change=change, split=split, pairs=pairs,
                **_summarize(gaps, split, context['better']))


@contextmanager
def study(project, root, benchmark, metric, arms, keys, arm_type, *, verify_inputs=False, expect_inventory=None):
    with _study(project, root, benchmark, [metric], arms, keys, arm_type,
                verify_inputs=verify_inputs, expect_inventory=expect_inventory) as result:
        context, roster, read, doc, directions = result
        yield dict(context, metric=metric, better=directions[metric]), roster, lambda row: read(row)[metric], doc


@contextmanager
def _study(project, root, benchmark, metrics, arms, keys, arm_type, *, verify_inputs=False, expect_inventory=None,
           reading_limit=None):
    """Capture each tree once and bound selected readings across the whole request."""
    if (not isinstance(metrics, (tuple, list)) or not 1 <= len(metrics) <= study_limits.MAX_SEED_METRICS
            or not all(isinstance(m, str) and m for m in metrics) or len(set(metrics)) != len(metrics)):
        raise ValueError(f'Choose a list of 1 to {study_limits.MAX_SEED_METRICS} distinct metrics.')
    if arm_type not in ('string', 'integer', 'boolean'):
        raise ValueError('Choose string, integer or boolean for the arm type.')
    name = documents.bare_name(benchmark, 'benchmarks')
    if not documents.is_name(name):
        raise ValueError('Choose a benchmark name or reference.')
    reference = 'benchmarks/' + name
    with saved_products.comparison_inputs(root, reference, verify_inputs=verify_inputs,
                                          expect_inventory=expect_inventory) as selection:
        yield _panel_reader(project, root, name, reference, metrics, arms, keys, arm_type, selection, reading_limit)


def _fit_summary(trace):
    products = {row['run_id']: row for row in trace['products']}
    fits, groups = {}, {}
    for run in trace['roots']:
        edge = products[run]['inputs'][documents.RECIPE_INPUT]
        fit = products[edge['run_id']]
        fits[run] = saved_products.product_identity(fit)
        groups.setdefault(fit['content_sha256'], []).append(fit['run_id'])
    return dict(by_evaluation=fits, identical_fit_trees=sorted(sorted(ids) for ids in groups.values() if len(ids) > 1))


def _panel_reader(project, root, name, reference, metrics, arms, keys, arm_type, selection, reading_limit):
    project_id, rows, trace = selection
    if len(rows) > 2*study_limits.MAX_PAIRS or len({r['commit'] for r in rows}) != 1:
        raise ValueError('Choose at most 128 evaluations at a single commit.')
    doc, path, digest, projects = saved_cases.benchmark_definition(project, project_id, reference, rows, with_recipes=True)
    # Use the historical project from here on, including its code root.
    revision, manifest = projects[rows[0]['commit']]
    count = doc.get('cases', {}).get('count')
    directions = {}
    for metric in metrics:
        specs = [m for m in doc['metrics'] if m['id'] == metric]
        if not count or len(specs) != 1 or specs[0].get('better') not in ('lower', 'higher'):
            raise ValueError(f'Declare cases.count and a better direction for metric {metric!r}.')
        directions[metric] = specs[0]['better']
    roster = _roster(revision, doc, manifest, rows, arms, keys, arm_type, project=project, trace=trace)
    read = panel_scores(root, name, doc, path, metrics, reading_limit=reading_limit)
    context = dict(project_id=project_id, benchmark=reference, definition_sha256=digest, results_path=path,
                   arms=list(arms), cases=count,
                   status='descriptive', fit_lineage_verified=False)
    if len(keys) == 1:
        context['seed_key'] = keys[0]
    if arm_type != 'string':
        context['arm_type'] = arm_type
    if trace:
        context['verified_inputs'] = trace
        context['fit_inputs'] = _fit_summary(trace)
    return context, roster, read, doc, directions


def panel_scores(root, name, doc, path, metrics, *, reading_limit=None):
    remaining = study_limits.MAX_BYTES
    limit = study_limits.MAX_ROWS if reading_limit is None else reading_limit
    budget = limit

    def read(row):
        nonlocal remaining, budget
        values, size = saved_cases.measurements(root, row, name, doc, path, metrics, remaining=remaining)
        remaining -= size
        budget -= sum(map(len, values.values()))
        if budget < 0:
            raise ValueError(f'Choose at most {limit:,} readings across the selected metrics.')
        return values
    return read


def _case_means(right, left=None):
    # Subtract before averaging to retain small changes beside large readings.
    by_case = {}
    for key in sorted(right):
        by_case.setdefault(key[0], []).append(right[key] if left is None else right[key]-left[key])
    # Keep only doubles for the case means and gaps accumulated across seeds.
    return array('d', (_mean(group) for group in by_case.values()))


def _regressions(cases, gaps, better, limit, primary):
    sign = 1 if better == 'lower' else -1
    losses, worse, unanimous = [], set(), set()
    overlap = dict(worse=0, tied=0, better=0, unanimous_both=0)
    mixed = hidden = 0
    largest = None
    maximum = 0
    worst = max if sign == 1 else min
    best = min if sign == 1 else max
    for case, changes in zip(cases, zip(*gaps, strict=True), strict=True):
        mean = _mean(changes)
        if sign*mean > 0:
            count = sum(sign*x > 0 for x in changes)
            worse.add(case)
            if count == len(changes):
                unanimous.add(case)
            tied = changes.count(0)
            wins = len(changes)-count-tied
            mixed += wins > 0
            losses.append(dict(case=case, mean=mean, worse=count, tied=tied, better=wins))
        else:
            # A gain on another seed can cancel this loss in the case ranking.
            loss = sign*worst(changes)
            if loss > 0:
                hidden += 1
                mixed += sign*best(changes) < 0
                if largest is None or loss > maximum or (loss == maximum and case < largest['case']):
                    maximum = loss
                    largest = dict(case=case, mean=mean, by_seed=list(changes))
        if primary is not None and case in primary[0]:
            overlap['worse' if sign*mean > 0 else 'better' if sign*mean < 0 else 'tied'] += 1
    losses.sort(key=lambda row: (-sign*row['mean'], row['case']))
    result = dict(regressed_cases=len(losses), regressions=losses[:limit], unanimous_regressions=len(unanimous))
    result['seed_disagreement'] = dict(worse_on_any_seed=len(losses)+hidden, mixed_cases=mixed,
                                       losses_without_mean_regression=hidden, largest_hidden_loss=largest)
    if primary is not None:
        overlap['unanimous_both'] = len(unanimous & primary[1])
        result['primary_overlap'] = overlap
    return result, (worse, unanimous), losses


def check_case_selection(case_ids, follow):
    if type(follow) is not bool or (follow and case_ids is not None):
        raise ValueError('Choose either named cases or follow the primary regressions.')
    if case_ids is not None and (not isinstance(case_ids, (list, tuple)) or not 1 <= len(case_ids) <= 200
                                 or not all(isinstance(k, str) and k for k in case_ids)
                                 or len(set(case_ids)) != len(case_ids)):
        raise ValueError('Choose 1 to 200 distinct case IDs.')


def _case_selection(ranking, case_ids):
    if case_ids is not None:
        return case_ids, None
    hidden = ranking['seed_disagreement']['largest_hidden_loss']
    return [row['case'] for row in ranking['regressions']], hidden['case'] if hidden else None


def _seed_case_details(positions, selection, losses, base, candidate, gaps):
    selected, hidden = selection
    ranks = {item['case']: rank for rank, item in enumerate(losses, 1)}

    def detail(case):
        if case not in positions:
            raise ValueError(f'No reading for case {case!r} in this benchmark.')
        index = positions[case]
        changes = [seed[index] for seed in gaps]
        return dict(case=case, regression_rank=ranks.get(case), mean=_mean(changes),
                    baseline=[seed[index] for seed in base],
                    candidate=[seed[index] for seed in candidate], by_seed=changes)

    result = dict(case_details=[detail(case) for case in selected])
    if hidden is not None:
        result['hidden_case_detail'] = detail(hidden)
    return result


def compare_seeds(project, root, benchmark, metric, *, arms, seed_key, limit, arm_type='string',
                  case_ids=None, follow=False,
                  verify_inputs=False, expect_inventory=None, case_subset=None):
    report = compare_seed_metrics(project, root, benchmark, [metric], arms=arms, seed_key=seed_key,
                                  limit=limit, arm_type=arm_type, case_ids=case_ids, follow=follow, verify_inputs=verify_inputs,
                                  expect_inventory=expect_inventory, case_subset=case_subset)
    single, = report.pop('metrics')
    for row in single['comparisons']:
        del row['unanimous_regressions']
    return dict(report, format='tuldok_saved_seeds_v1', **single)


def _sign_test(values):
    positive, negative = sum(x > 0 for x in values), sum(x < 0 for x in values)
    n = positive + negative
    tail = sum(math.comb(n, i) for i in range(min(positive, negative)+1))
    return dict(assumption='independent-seed-pairs', null='equal-sign-probability-given-non-tie',
                non_ties=n, p_two_sided=min(1., 2*tail/2**n) if n else None)


def _change_direction(doc, metrics, directions):
    saved_cases.same_scale(doc, metrics, directions)
    return 1 if directions[metrics[0]] == 'higher' else -1


def _relative_cases(before, after, control_before, control_after, direction):
    if before.keys() != after.keys():
        raise ValueError('A paired change needs the same cases and group labels across both metrics.')
    # Preserve small changes even when subtracting two rounded arm gaps would erase them.
    gains = {key: direction*math.fsum((after[key], -before[key], control_before[key], -control_after[key]))
             for key in before}
    return _case_means(gains)


def _change_pairs(arms, metrics, mode, pairs):
    if pairs is None and mode is None:
        return []
    if mode not in ('describe', 'by-arm', 'independent-seeds', 'within-arm'):
        raise ValueError('Choose describe, by-arm, within-arm or independent-seeds for a paired change.')
    if mode != 'within-arm' and len(arms) != 3:
        raise ValueError('A paired change needs exactly two arms.')
    if (not isinstance(metrics, (list, tuple)) or not 2 <= len(metrics) <= study_limits.MAX_SEED_METRICS
            or (pairs is None and len(metrics) != 2)):
        raise ValueError('Choose two metrics in before, after order or specify pairs within '
                         f'2 to {study_limits.MAX_SEED_METRICS} metrics.')
    if pairs is None:
        return [tuple(metrics)]
    if not isinstance(pairs, (list, tuple)) or not 1 <= len(pairs) <= study_limits.MAX_METRIC_PAIRS:
        raise ValueError(f'Give 1 to {study_limits.MAX_METRIC_PAIRS} metric pairs in before, after order.')
    result = []
    for pair in pairs:
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2 or pair[0] == pair[1]
                or any(not isinstance(key, str) or key not in metrics for key in pair)):
            raise ValueError('Choose two distinct selected metrics for each before, after pair.')
        if tuple(pair) in result or tuple(reversed(pair)) in result:
            raise ValueError('Give each metric pair once. Reversing a pair repeats the same comparison.')
        result.append(tuple(pair))
    return result


def _adjust_holm(tests):
    # An all-tie comparison stays in the family but has no p-value to report.
    ordered = sorted(tests, key=lambda t: t['p_two_sided'] if t['p_two_sided'] is not None else 1.)
    adjusted = 0.
    for index, test in enumerate(ordered):
        p = test['p_two_sided']
        if p is None:
            test['p_holm'] = None
        else:
            adjusted = max(adjusted, min(1., (len(tests)-index)*p))
            test['p_holm'] = adjusted


def _check_seed_fits(context, roster):
    fits = context['fit_inputs']['by_evaluation']
    seen = {}
    for seed, group in roster.items():
        for evaluation in group.values():
            fit = fits[evaluation['run_id']]
            if seen.setdefault(fit['content_sha256'], seed) != seed:
                raise ValueError('Identical fit output trees across seeds. Check the fits or use describe.')


def _seed_change(values):
    return dict(by_seed=values, mean=_mean(values), seed=_direction(values, seeds=True))


def _paired_change(metrics, changes, mode, within):
    result = dict(before=metrics[0], after=metrics[1], positive_means='candidate-improved-more',
                  **_seed_change(changes))
    if within:
        result['by_arm'] = {label: _seed_change(values) for label, values in within.items()}
    if mode == 'independent-seeds':
        result['sign_test'] = _sign_test(changes)
    return result


def _case_counts(gaps, sign, means):
    """Count once per case after matching groups. Keep zero changes out of both magnitudes."""
    rows, opposite = [], []
    for i, (row, mean) in enumerate(zip(gaps, means, strict=True)):
        positive = sum(x > 0 for x in row)
        tied = row.count(0)
        negative = len(row)-positive-tied
        wins, losses = (positive, negative) if sign > 0 else (negative, positive)
        rows.append(dict(improved=wins, worsened=losses, tied=tied))
        if (wins > losses and mean < 0) or (wins < losses and mean > 0):
            opposite.append(i)

    def magnitude(direction, field):
        n = sum(r[field] for r in rows)
        if not n:
            return None

        def values():
            return (abs(x) for row in gaps for x in row if direction*x > 0)

        try:
            return math.fsum(values())/n
        except OverflowError:
            # A one-sided sum can overflow even when each signed fit mean is finite.
            scale = max(values())
            return scale*(math.fsum(x/scale for x in values())/n)

    return dict(by_seed=rows, opposite_indices=opposite,
                mean_gain=magnitude(sign, 'improved'), mean_loss=magnitude(-sign, 'worsened'))


def _single_arm_changes(changes, signs, cases, limit, retained, label, case_ids):
    """Rank raw after-minus-before gaps. Orient the fit means so positive always means improvement."""
    positions = {case: i for i, case in enumerate(cases)} if retained is not None else None
    selected = None
    results = []
    for (before, after), gaps in changes.items():
        sign = signs[before, after]
        better = 'higher' if sign == 1 else 'lower'
        ranking, _, ranked = _regressions(cases, gaps, better, limit, None)
        if retained is not None:
            if selected is None:
                selected = _case_selection(ranking, case_ids)
            ranking.update(_seed_case_details(positions, selected, ranked,
                                              retained[before][label], retained[after][label], gaps))
        means = [sign*_mean(row) for row in gaps]
        results.append(dict(before=before, after=after, positive_means='improvement', better=better,
                            ranking=ranking, case_counts=_case_counts(gaps, sign, means), **_seed_change(means)))
    return results


def _paired_subsets(results, changes, secondary, differences, signs, cases, subset, limit, case_ids, follow):
    """Follow the first contrast's largest losses of benefit, independently of the original losses."""
    positions = {case: i for i, case in enumerate(cases)} if follow or case_ids else None
    selected = None
    for row, pair in zip(results, changes, strict=True):
        direction = signs[pair]
        values = [direction*_mean(seed) for seed in secondary[pair]]
        opposite = [i for i, (a, b) in enumerate(zip(row['by_seed'], values, strict=True))
                    if a < 0 < b or b < 0 < a]
        gaps = differences[pair]
        ranking, _, ranked = _regressions(cases, gaps, 'higher', limit, None)
        items = list(ranking['regressions'])
        if positions is not None:
            if selected is None:
                selected = _case_selection(ranking, case_ids)
            ranking.update(_seed_case_details(positions, selected, ranked, changes[pair], secondary[pair], gaps))
            details = list(ranking['case_details'])
            if 'hidden_case_detail' in ranking:
                details.append(ranking['hidden_case_detail'])
            # The two levels are improvements. Only the four-reading difference is already oriented.
            for item in details:
                for key in ('baseline', 'candidate'):
                    item[key] = [direction*x for x in item[key]]
            items.extend(details)
        if hidden := ranking['seed_disagreement']['largest_hidden_loss']:
            items.append(hidden)
        for item in items:
            item['paired_case'] = subset['paired_prefix'] + item['case'][len(subset['prefix']):]
        difference = _seed_change([_mean(seed) for seed in gaps])
        row['paired_subset'] = dict(**_seed_change(values), opposite_indices=opposite,
                                    difference=dict(**difference, ranking=ranking))


def _check_seed_metric_budget(seeds, arms, cases, metrics, limit):
    # Count the full panel even when only selected cases will be displayed.
    evaluations = seeds * arms
    per_seed = arms * cases * metrics
    minimum = seeds * per_seed
    if minimum <= limit:
        if per_seed > study_limits.MAX_ROWS:
            raise ValueError(f'At least {per_seed:,} readings per matched seed. '
                             f'Choose at most {study_limits.MAX_ROWS:,} per seed.')
        return
    detail = (f"{evaluations:,} evaluations × {cases:,} cases × {metrics} metric{'s' if metrics > 1 else ''} "
              f"require at least {minimum:,} readings. The limit is {limit:,}. ")
    if minimum <= study_limits.MAX_SEED_REPORT_ROWS and per_seed <= study_limits.MAX_ROWS:
        detail += (f'For one joint report try --reading-limit {minimum} or reading_limit={minimum}. '
                   'Grouped results may need more.')
    elif evaluations * cases <= limit:
        detail += 'Choose fewer metrics. Keep paired outcomes and any joint tests together.'
    else:
        detail += 'Even one metric exceeds the limit. Use a smaller complete benchmark.'
    raise ValueError(detail + ' The display limit only changes the ranking length.')


def compare_seed_metrics(project, root, benchmark, metrics, *, arms, seed_key, limit, arm_type='string',
                         case_ids=None, follow=False, reading_limit=None,
                         verify_inputs=False, expect_inventory=None, paired_change=None, metric_pairs=None, case_subset=None):
    """Match readings within a metric, then compare the same cases across outcomes."""
    if reading_limit is None:
        reading_limit = study_limits.MAX_ROWS
    if type(reading_limit) is not int or not 1 <= reading_limit <= study_limits.MAX_SEED_REPORT_ROWS:
        raise ValueError(f'Choose reading_limit from 1 to {study_limits.MAX_SEED_REPORT_ROWS:,} readings.')
    check_case_selection(case_ids, follow)
    single = paired_change == 'within-arm'
    if single and (not isinstance(arms, (list, tuple)) or len(arms) != 2):
        raise ValueError('For within-arm give the arm setting and its single value.')
    if not single and isinstance(arms, (list, tuple)) and len(arms) == 2:
        raise ValueError('For one training arm use --metrics with --paired-change within-arm.')
    if (not isinstance(arms, (list, tuple)) or not 2 <= len(arms) <= 2*study_limits.MAX_PAIRS+1
            or any(not isinstance(x, str) or not x or x.strip() != x or not x.isprintable() for x in arms)
            or len(set(arms[1:])) != len(arms)-1):
        raise ValueError('Give the arm setting, baseline and distinct candidate values in order.')
    if not isinstance(seed_key, str) or not seed_key.strip() or seed_key == arms[0]:
        raise ValueError('Choose different settings for the seed and arm.')
    if type(limit) is not int or not 1 <= limit <= 200:
        raise ValueError('Choose 1 to 200 regressed cases per comparison.')
    subset = _case_subset(case_subset) if case_subset is not None else None
    matched = subset is not None and 'paired_prefix' in subset
    if matched and not single:
        raise ValueError('A paired case prefix requires within-arm changes.')
    pairs = _change_pairs(arms, metrics, paired_change, metric_pairs)
    if paired_change == 'independent-seeds' and verify_inputs is False:
        verify_inputs = True
    _, baseline, *candidates = arms
    with _study(project, root, benchmark, metrics, arms, (seed_key,), arm_type, reading_limit=reading_limit,
                verify_inputs=verify_inputs, expect_inventory=expect_inventory) as result:
        context, roster, read, doc, directions = result
        _check_seed_metric_budget(len(roster), len(arms)-1, context['cases'], len(metrics), reading_limit)
        changes = {pair: [] for pair in pairs}
        secondary = {pair: [] for pair in pairs} if matched else {}
        differences = {pair: [] for pair in pairs} if matched else {}
        within = {pair: {label: [] for label in arms[1:]} for pair in pairs} if paired_change == 'by-arm' else {}
        signs = {pair: _change_direction(doc, pair, directions) for pair in pairs}
        if paired_change == 'independent-seeds':
            _check_seed_fits(context, roster)
        labels, all_cases, readings = {}, None, {}
        levels = {key: {label: [] for label in arms[1:]} for key in metrics}
        retained = {key: {label: [] for label in arms[1:]} for key in metrics} if follow or case_ids else None
        gaps = {key: {label: [] for label in candidates} for key in metrics}
        for group in roster.values():
            controls, candidate, counterparts = {}, {}, {}
            remaining = study_limits.MAX_ROWS
            for label in arms[1:]:
                row = group[label]
                outcomes = read(row)
                remaining -= sum(map(len, outcomes.values()))
                if remaining < 0:
                    raise ValueError(f'Choose at most {study_limits.MAX_ROWS:,} readings per matched seed.')
                for key, values in outcomes.items():
                    panel = _aligned(row, values, labels.get(key))
                    if key not in labels:
                        labels[key] = set(panel)
                        ids = sorted({case for case, _ in panel})
                        if len(ids) != context['cases']:
                            raise ValueError('Case count differs from the benchmark declaration.')
                        if all_cases is not None and ids != all_cases:
                            raise ValueError('Case IDs differ across metrics.')
                        all_cases = ids
                    if subset:
                        selected = {k: v for k, v in panel.items() if k[0].startswith(subset['prefix'])}
                        if matched:
                            counterparts[key] = _match_subset(panel, selected, subset)
                        panel = selected
                        if key not in readings:
                            count = len({case for case, _ in panel})
                            if count != subset['count']:
                                raise ValueError(f"Case prefix matched {count} cases. Expected {subset['count']}.")
                    readings[key] = len(panel)
                    scores = _case_means(panel)
                    levels[key][label].append(_mean(scores))
                    if retained is not None:
                        retained[key][label].append(scores)
                    if label == baseline:
                        controls[key] = panel
                    else:
                        gaps[key][label].append(_case_means(panel, controls[key]))
                        if paired_change:
                            candidate[key] = panel
            for pair, direction in signs.items():
                before, after = pair
                if (single or subset) and labels[before] != labels[after]:
                    raise ValueError('A paired change needs the same cases and group labels across both metrics.')
                if single:
                    changes[pair].append(_case_means(controls[after], controls[before]))
                    if matched:
                        left, right = counterparts[before], counterparts[after]
                        secondary[pair].append(_case_means(right, left))
                        differences[pair].append(_relative_cases(left, right, controls[before], controls[after],
                                                                 direction))
                    continue
                gains = _relative_cases(candidate[before], candidate[after], controls[before], controls[after],
                                        direction)
                changes[pair].append(_mean(gains))
                if within:
                    for label, panel in zip(arms[1:], (controls, candidate), strict=True):
                        delta = _case_means(panel[after], panel[before])
                        within[pair][label].append(direction*_mean(delta))

    cases = all_cases
    if subset:
        cases = [case for case in all_cases if case.startswith(subset['prefix'])]
        context['case_subset'] = dict(subset, declared_cases=context['cases'])
        context['cases'] = len(cases)
    if pairs:
        if single:
            results = _single_arm_changes(changes, signs, cases, limit, retained, baseline, case_ids)
            if matched:
                _paired_subsets(results, changes, secondary, differences, signs, cases, subset, limit,
                                case_ids, follow)
        else:
            results = [_paired_change(pair, changes[pair], paired_change, within.get(pair)) for pair in pairs]
        if metric_pairs is None:
            context['paired_change'] = results[0]
        else:
            if paired_change == 'independent-seeds':
                _adjust_holm([result['sign_test'] for result in results])
            context['paired_changes'] = results
    reports, primary = [], {}
    selected = {}
    if retained is not None:
        positions = {case: i for i, case in enumerate(cases)}
    for key, better in directions.items():
        comparisons = []
        for label, matrix in gaps[key].items():
            losses, sets, ranked = _regressions(cases, matrix, better, limit, primary.get(label))
            if retained is not None:
                if label not in primary:
                    selected[label] = _case_selection(losses, case_ids)
                losses.update(_seed_case_details(positions, selected[label], ranked,
                                                 retained[key][baseline], retained[key][label], matrix))
            primary.setdefault(label, sets)
            comparisons.append(dict(candidate=label, **_summary(matrix), **losses))
        reports.append(dict(metric=key, better=better, readings_per_run=readings[key],
                            levels={k: dict(by_seed=v, mean=_mean(v)) for k, v in levels[key].items()},
                            comparisons=comparisons))
    return dict(format='tuldok_saved_seed_metrics_v1', **context, metrics=reports,
                runs=[dict(seed=seed, arms=group) for seed, group in roster.items()])


def _case_subset(selection):
    required = {'prefix', 'count'}
    if not isinstance(selection, dict) or selection.keys() not in (required, required | {'paired_prefix'}):
        raise ValueError('Give a case prefix and expected count.')
    prefix, count = selection['prefix'], selection['count']
    if not isinstance(prefix, str) or not prefix.strip() or not prefix.isprintable():
        raise ValueError('Give a nonempty printable case prefix.')
    if type(count) is not int or count < 1:
        raise ValueError('Expect a positive number of matching cases.')
    if 'paired_prefix' in selection:
        other = selection['paired_prefix']
        if (not isinstance(other, str) or not other.strip() or not other.isprintable()
                or prefix.startswith(other) or other.startswith(prefix)):
            raise ValueError('Give two nonempty printable case prefixes that do not overlap.')
    return dict(selection)


def _match_subset(complete, primary, selection):
    # Re-key the second condition by its primary case ID so pairing precedes every mean.
    first, second = selection['prefix'], selection['paired_prefix']
    matched = {(first+case[len(second):], group): value for (case, group), value in complete.items()
               if case.startswith(second)}
    if primary.keys() != matched.keys() or any(case == first for case, _ in primary):
        raise ValueError('Paired prefixes require identical nonempty case suffixes and group labels.')
    return matched


def readings(row, read, labels):
    return _aligned(row, read(row), labels)


def _aligned(row, values, labels):
    panel = {(v.case, tuple(sorted(v.pairs))): v.value for v in values}
    if len(values) != len(panel) or None in panel.values():
        raise ValueError(f"Missing or repeated readings for {row['subject']}.")
    if labels is not None and labels != panel.keys():
        raise ValueError(f"Case IDs or group labels differ for {row['subject']}.")
    return panel
