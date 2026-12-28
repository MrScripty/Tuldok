"""Paired candidate-minus-baseline estimates conditional on the declared independent units."""
from collections import defaultdict
import math
from operator import itemgetter
import random
import re

from . import comparing
from .errors import ProjectError

FORMAT = 'tuldok_uncertainty_v1'
CROSSED = ('fit-case', 'fit-source')
FIT_UNITS = ('fit', *CROSSED)
UNITS = (*FIT_UNITS, 'case', 'source', 'session')
MAX_UNITS = 20_000
_GROUP = re.compile('[a-z][a-z0-9_]{0,63}')


def _invalid(message):
    raise ProjectError(message, 'invalid')


def options(unit, group_by, limit):
    if unit not in UNITS:
        _invalid('Choose an independent unit from ' + ', '.join(UNITS) + '.')
    if type(limit) is not int or not 1 <= limit <= 1000:
        _invalid('Show 1 to 1000 units and missing examples.')
    fields = [] if group_by is None else group_by
    if (not isinstance(fields, (list, tuple)) or len(fields) > 8
            or any(not isinstance(key, str) or not _GROUP.fullmatch(key) for key in fields)
            or len(set(fields)) != len(fields)):
        _invalid('Choose up to eight different benchmark group keys, outermost first.')
    if not fields and unit in ('source', 'session', 'fit-source'):
        _invalid(f'Name the {unit} group in the results with --group-by.')
    if fields and unit in ('case', 'fit-case'):
        _invalid('Use source or fit-source for grouped cases or omit group_by for independent cases.')
    return list(fields)


def _mean(values):
    return math.fsum(values) / len(values)


def _means(triples):
    return tuple(_mean(column) for column in zip(*triples))


def _nested(rows):
    """Average repeated readings within a case, then each level with equal sibling weight."""
    while len(next(iter(rows))) > 1:
        parents = defaultdict(list)
        for path, values in rows.items():
            parents[path[:-1]].append(_means(values))
        rows = parents
    return {key[0]: _means(values) for key, values in rows.items()}


def _interval(deltas):
    # One draw for the entire unit on both sides. The mean of paired differences
    # equals the difference of means, without subtracting two large rounded means.
    rng = random.Random(comparing.SEED)
    population = sorted(deltas)
    draws = [_mean(rng.choices(population, k=len(population))) for _ in range(comparing.RESAMPLES)]
    low, high = comparing._ends(draws)
    return dict(low=low, high=high, level=comparing.LEVEL, resamples=comparing.RESAMPLES, seed=comparing.SEED,
                method='paired_unit_percentile')


def _crossed_interval(pairs, rows):
    """Resample seed pairs and panel units independently, keeping their intersections paired."""
    rng = random.Random(comparing.SEED)
    order = sorted(range(len(rows)), key=lambda i: pairs[i][0].evidence['fit']['seed'])
    population = [rows[i] for i in order]
    columns = range(len(population[0]))
    draws = []
    for _ in range(comparing.RESAMPLES):
        sampled = rng.choices(population, k=len(population))
        # Every sampled fit sees the same cases or sources, including repeated draws.
        select = itemgetter(*rng.choices(columns, k=len(columns)))
        draws.append(_mean([_mean(select(row)) for row in sampled]))
    low, high = comparing._ends(draws)
    return dict(low=low, high=high, level=comparing.LEVEL, resamples=comparing.RESAMPLES, seed=comparing.SEED,
                method='paired_crossed_percentile')


def _fit_issues(pairs):
    issues, seeds, designs = set(), set(), set()
    for left, right in pairs:
        a, b = left.evidence['fit'], right.evidence['fit']
        if not a or not b:
            issues.add('Each side needs a recorded recipe fit for fit-level inference.')
            continue
        if a['continued'] or b['continued']:
            issues.add('Continued training may share earlier fits. Inspect the checkpoint lineage.')
        designs.add((a['design_sha256'], b['design_sha256']))
        if a['seed'] is None or a['seed'] != b['seed']:
            issues.add('Each pair needs the same integer seed in both recorded recipe settings.')
        elif a['seed'] in seeds:
            issues.add('At least one fit seed repeats across pairs.')
        seeds.add(a['seed'])
    if len(designs) > 1:
        issues.add('Fit settings or execution evidence vary within a side beyond the seed.')
    return issues


def _shared(pairs):
    seen, repeated = set(), set()
    for pair in pairs:
        for panel in pair:
            runs = set(panel.evidence['training_runs'])
            repeated.update(seen & runs)
            seen.update(runs)
    return sorted(repeated)


def _path(case, labels, fields):
    groups = dict(labels)
    path = []
    for key in fields:
        label = groups.get(key)
        if not label or not label.isprintable() or label != label.strip():
            _invalid(f'Every observation needs a nonempty group label for {key}.')
        path.append(label)
    return (*path, case)


def _panel(left, right, fields, limit):
    """Account for the full union. Never impute a null, absent or failed observation."""
    rows = defaultdict(list)
    missing, unmatched = [], 0
    keys = left.rows.keys() | right.rows.keys()
    for case, labels in sorted(keys):
        path = _path(case, labels, fields)
        a, why_a = left.rows.get((case, labels), (None, 'absent'))
        b, why_b = right.rows.get((case, labels), (None, 'absent'))
        if a is None or b is None:
            unmatched += 1
            if len(missing) < limit:
                missing.append(dict(case=case, group=dict(labels), baseline=why_a, candidate=why_b))
        else:
            rows[path].append((a, b, b - a))
    coverage = dict(baseline=left.evidence, candidate=right.evidence, keys=len(keys),
                    cases=len({key[0] for key in keys}), paired=len(keys) - unmatched, missing=unmatched,
                    missing_examples=missing, missing_truncated=unmatched > len(missing))
    return coverage, _nested(rows) if rows else {}


def _panels(study, unit, fields, limit):
    """Check complete panel identity before using any paired means for inference."""
    pairs = study.pairs
    coverage, values, rows, issues = [], {}, [], set()
    expected = study.benchmark['cases'].get('count')
    for index, (left, right) in enumerate(pairs):
        report, units = _panel(left, right, fields, limit)
        coverage.append(report)
        if report['missing']:
            issues.add('Some paired measurements are absent or null. Inspect missing_examples.')
        if expected is not None and report['cases'] != expected and unit != 'session':
            issues.add('Observed case IDs differ in count from the declared benchmark cases.')
        if unit in FIT_UNITS:
            if left.rows.keys() != pairs[0][0].rows.keys():
                issues.add('Fit pairs must evaluate the same panel of cases and groups.')
            if units:
                values[index] = _means(units.values())
                if unit in CROSSED:
                    rows.append([units[key][2] for key in sorted(units)])
        else:
            values = units

    if unit == 'fit-source':
        paths = {_path(case, labels, fields) for case, labels in pairs[0][0].rows}
        if len(paths) != len({case for case, labels in pairs[0][0].rows}):
            issues.add('Each case must belong to exactly one nested source path.')
    if issues:
        return coverage, {}, [], issues
    return coverage, values, rows, issues


def _analyse(study, unit, fields, limit):
    pairs = study.pairs
    by_fit = unit in FIT_UNITS
    crossed = unit in CROSSED
    if not by_fit and len(pairs) != 1:
        _invalid('For variation across cases, sources or sessions choose exactly one fixed pair of runs.')
    coverage, values, rows, issues = _panels(study, unit, fields, limit)
    incomplete = bool(issues)
    shared = _shared(pairs)
    warnings = []
    if shared:
        warnings.append('The evaluations share training runs. Check common ancestors before interpreting differences.')
    if by_fit:
        issues.update(_fit_issues(pairs))
        if shared:
            issues.add('Shared training runs prevent independent fit inference.')
    if len(values) > MAX_UNITS or (rows and len(rows[0]) > MAX_UNITS):
        _invalid(f'Choose at most {MAX_UNITS:,} independent units on each axis.')
    if not incomplete and len(values) < 2:
        issues.add('At least two independent units are required to estimate variation.')
    if rows:
        if len(rows[0]) < 2:
            issues.add('At least two independent panel units are required for crossed inference.')
        if not issues:
            if min(len(rows), len(rows[0])) < 10:
                warnings.append('Few fits or panel units. Coverage may fall well below 95%. '
                                'Collect more independent observations on the smaller axis.')
            warnings.append('Crossed intervals can be too wide when variation is mostly specific to each '
                            'combination of seed and panel unit.')
    elif 1 < len(values) < 10:
        warnings.append('Few units. Percentile interval coverage can be poor. Collect additional independent units.')
    differences = [delta for row in rows for delta in row] if rows else [row[2] for row in values.values()]
    if len(differences) >= 2 and min(differences) == max(differences):
        warnings.append('Every observed unit has the same difference. A zero-width interval cannot establish certainty.')

    def describe(row):
        return dict(baseline=row[0], candidate=row[1], difference=row[2])

    examples = [dict(unit=key, **describe(values[key])) for key in sorted(values)[:limit]]
    if by_fit:
        for example in examples:
            fit = pairs[example['unit']][0].evidence['fit']
            example['baseline_seed'] = fit['seed'] if fit else None
    estimate = describe(_means(values.values())) if values else None
    interval = None
    if not issues:
        interval = _crossed_interval(pairs, rows) if crossed else _interval(differences)
    numbers = [v for row in values.values() for v in row]
    if estimate:
        numbers.extend(estimate.values())
    if interval:
        numbers.extend([interval['low'], interval['high']])
    if not all(map(math.isfinite, numbers)):
        _invalid('Paired values exceed the supported numeric range. Rescale both sides.')
    status = 'incomplete' if incomplete else ('descriptive' if issues else 'estimated')
    result = dict(format=FORMAT, status=status, benchmark=study.benchmark, unit=unit, group_by=fields,
                  contrast='candidate_minus_baseline', weighting='equal_at_each_level', independence='assumed',
                  pairs=coverage, shared_training_runs=shared, units=len(values), estimate=estimate, interval=interval,
                  examples=examples, truncated=len(values) > limit, issues=sorted(issues), warnings=warnings)
    if crossed:
        result['axes'] = dict(fits=len(rows), panel_unit='source' if fields else 'case',
                              panel_units=len(rows[0]) if rows else 0)
    return result


def analyse(study, *, unit, group_by=None, limit=20):
    fields = options(unit, group_by, limit)
    try:
        return _analyse(study, unit, fields, limit)
    except (OverflowError, ValueError) as error:
        raise ProjectError('Paired statistics exceed the supported numeric range. Rescale both sides.', 'invalid') from error
