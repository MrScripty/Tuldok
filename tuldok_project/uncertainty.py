"""Paired candidate-minus-baseline estimates conditional on the declared independent units."""
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
import math
from operator import itemgetter
import random
import re
import statistics
import sys

from . import study_limits
from .errors import ProjectError

FORMAT = 'tuldok_uncertainty_v1'
CROSSED = ('fit-case', 'fit-source')
MATRIX_UNITS = ('fit', *CROSSED)
FIT_UNITS = (*MATRIX_UNITS, 'within-fit')
UNITS = (*FIT_UNITS, 'case', 'source', 'session')
MAX_UNITS = 20_000
_GROUP = re.compile('[a-z][a-z0-9_]{0,63}')


def _invalid(message):
    raise ProjectError(message, 'invalid')


def options(unit, group_by, limit, interval_method='bootstrap'):
    if unit not in UNITS:
        _invalid('Choose an independent unit from ' + ', '.join(UNITS) + '.')
    if interval_method not in ('bootstrap', 'paired-t'):
        _invalid('Choose bootstrap or paired-t for the interval method.')
    if interval_method == 'paired-t' and unit not in ('fit', 'within-fit'):
        _invalid('Use paired-t only with fit or within-fit units on a fixed evaluation panel.')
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


def _means(rows):
    return tuple(_mean(column) for column in zip(*rows, strict=True))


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
    from . import comparing

    rng = random.Random(comparing.SEED)
    population = sorted(deltas)
    draws = [_mean(rng.choices(population, k=len(population))) for _ in range(comparing.RESAMPLES)]
    low, high = comparing._ends(draws)
    return dict(low=low, high=high, level=comparing.LEVEL, resamples=comparing.RESAMPLES, seed=comparing.SEED,
                method='paired_unit_percentile')


# Student t 0.975 quantiles, df 1 through 63 (the study limit is 64 pairs).
# Rounded to binary64 from the beta integral. See w6_coverage.py for independent
# checks across the full table. Keep the local reader free of SciPy dependencies.
_T975 = (
    12.706204736174705, 4.302652729749464, 3.1824463052837095, 2.7764451051977943, 2.5705818356363155,
    2.44691185114497, 2.3646242515927853, 2.3060041352041667, 2.2621571627982053, 2.228138851986275,
    2.2009851600916397, 2.178812829667229, 2.1603686564627926, 2.144786687917804, 2.1314495455597755,
    2.1199052992212546, 2.109815577833317, 2.1009220402410387, 2.0930240544083096, 2.085963447265865,
    2.0796138447276804, 2.0738730679040263, 2.0686576104190486, 2.063898561628026, 2.0595385527532977,
    2.055529438642873, 2.0518305164802855, 2.048407141795245, 2.0452296421327043, 2.042272456301238,
    2.0395134463964086, 2.036933343460102, 2.034515297449339, 2.032244509317719, 2.0301079282503434,
    2.028094000980451, 2.0261924630291097, 2.02439416391197, 2.0226909200367613, 2.0210753903062733,
    2.0195409704413763, 2.018081702818445, 2.0166921992278244, 2.015367574443764, 2.0141033888808466,
    2.012895598919429, 2.011740513729766, 2.0106347576242323, 2.0095752371292397, 2.008559112100761,
    2.007583770315836, 2.0066468050616884, 2.005745995317869, 2.004879288188057, 2.004044783289146,
    2.0032407188478722, 2.0024654592910074, 2.001717484145236, 2.000995378088268, 2.0002978220142604,
    1.9996235849949398, 1.998971517033379, 1.9983405425207417,
)


def paired_t_margin(standard_error, pairs):
    if not 2 <= pairs <= len(_T975) + 1:
        _invalid('Use 2 to 64 paired fits for the t interval.')
    return _T975[pairs - 2] * standard_error


def _paired_t(deltas, mean):
    df = len(deltas) - 1
    error = statistics.stdev(deltas) / math.sqrt(len(deltas))
    margin = paired_t_margin(error, len(deltas))
    low, high = mean - margin, mean + margin
    if not (math.isfinite(low) and math.isfinite(high) and low < mean < high):
        _invalid('Cannot represent the paired t interval. Center or rescale the measurements.')
    return dict(low=low, high=high, level=0.95, method='paired_t', degrees_of_freedom=df, standard_error=error)


def _crossed_interval(pairs, rows):
    """Resample seed pairs and panel units independently, keeping their intersections paired."""
    from . import comparing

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


def _fit_issues(pairs, *, within=False):
    issues, seeds, designs, prior_runs = set(), set(), set(), set()
    for left, right in pairs:
        a, b = left.evidence['fit'], right.evidence['fit']
        if not a or not b:
            issues.add('Each side needs a recorded recipe fit for fit-level inference.')
            continue
        if within:
            left_runs, right_runs = (set(p.evidence['training_runs']) for p in (left, right))
            if a['run'] != b['run'] or a['run'] not in left_runs or left_runs != right_runs:
                issues.add('Each within-fit pair needs the same recorded fit and training history on both sides.')
            # For the same recorded fit the only variable part of the design digest is the subject argument.
            if a['design_sha256'] == b['design_sha256']:
                issues.add('Choose two different evaluation arguments for each shared fit.')
            if prior_runs.intersection(left_runs):
                issues.add('Training runs shared across pairs prevent independent fit inference.')
            prior_runs.update(left_runs)
        for panel, fit in ((left, a), (right, b)):
            if fit['continued']:
                # Only a verified matrix can supply the full attempt chain.
                attempts = fit.get('attempts', [])
                if (len(attempts) < 2 or attempts[-1] != fit['run'] or len(set(attempts)) != len(attempts)
                        or not set(attempts).issubset(panel.evidence['training_runs'])):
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


def tradeoff(study, *, fields, limit, interval_method, unit='fit', margins=None):
    """Classify matched seed differences. Display limits never determine the counts."""
    other = study.secondary
    for pair, second in zip(study.pairs, other.pairs, strict=True):
        for left, right in zip(pair, second, strict=True):
            if left.evidence != right.evidence or left.rows.keys() != right.rows.keys():
                _invalid('Both metrics need the same runs, cases and reading labels.')
    if unit != 'within-fit' and _shared(study.pairs):
        _invalid('Shared training history prevents a comparison across independent seeds.')
    issues = _fit_issues(study.pairs, within=unit == 'within-fit')
    if issues:
        _invalid(' '.join(sorted(issues)))

    def report(panel):
        if panel.benchmark['metric'].get('better') not in ('lower', 'higher'):
            _invalid('Declare a better direction (higher or lower) for both metrics.')
        result = analyse(panel, unit=unit, group_by=fields, limit=study_limits.MAX_PAIRS,
                         interval_method=interval_method)
        if result['status'] == 'incomplete':
            _invalid(' '.join(result['issues']))
        return result

    def direction(result, delta):
        if delta == 0:
            return 'tied'
        higher = result['benchmark']['metric']['better'] == 'higher'
        return 'better' if (delta > 0) == higher else 'worse'

    primary, secondary = report(study), report(other)
    counts, rows = defaultdict(int), []
    for a, b in zip(primary['examples'], secondary['examples'], strict=True):
        x, y = a['difference'], b['difference']
        outcome = direction(primary, x) + '_' + direction(secondary, y)
        counts[outcome] += 1
        rows.append(dict(seed=a['baseline_seed'], primary=x, other=y, outcome=outcome))
    primary['examples'] = primary['examples'][:limit]
    primary['truncated'] = len(rows) > limit
    primary['tradeoff'] = dict(metric=other.benchmark['metric'], estimate=secondary['estimate'],
                               interval=secondary['interval'], issues=secondary['issues'],
                               rows=rows[:limit], counts=dict(counts))
    if margins is None:
        primary['warnings'].append('Seed directions are descriptive. Intervals are pointwise and do not adjust '
                                   'for multiple comparisons or establish a joint benefit.')
    else:
        primary['warnings'].append('Margins apply to the two pointwise intervals. Predeclare both thresholds '
                                   'before examining outcomes. No adjustment for selecting among comparisons.')
        primary['tradeoff']['margins'] = _assess_margins(primary, secondary, *margins)
    return primary


def margin_options(margins, tradeoff, interval_method):
    if margins is None:
        return None
    if tradeoff is None or interval_method != 'paired-t':
        _invalid('Use margins with tradeoff and paired-t intervals on a fixed panel.')
    try:
        if (isinstance(margins, (tuple, list)) and len(margins) == 2
                and all(type(x) in (float, int) and math.isfinite(x) and x >= 0 for x in margins)):
            return tuple(margins)
    except OverflowError:
        pass
    _invalid('Use two finite nonnegative margins in metric units, minimum improvement then maximum regression.')


def _assess_margins(primary, secondary, minimum, maximum):
    """Use the adverse endpoint for each outcome in its own recorded direction."""
    def gain_lower(report):
        interval = report['interval']
        if not interval:
            return None
        return interval['low'] if report['benchmark']['metric']['better'] == 'higher' else -interval['high']

    gain = gain_lower(primary)
    protected = gain_lower(secondary)
    loss = None if protected is None else -protected
    status = 'unavailable'
    if gain is not None and loss is not None:
        status = 'met' if gain > minimum and loss < maximum else 'not_met'
    return dict(status=status, min_gain=minimum, max_loss=maximum, gain_lower=gain, loss_upper=loss)


def secondary_panel(study, fields):
    """A second outcome may aggregate readings, but must retain every case under the same parents."""
    def paths(panel):
        return {_path(case, labels, fields) for case, labels in panel.rows}

    for primary, secondary in zip(study.pairs, study.secondary.pairs, strict=True):
        for original, other in zip(primary, secondary, strict=True):
            if paths(original) != paths(other):
                _invalid('The secondary metric must cover the same cases in the same declared groups as the primary.')
    return study.secondary


def _check_sum(total, values, case):
    try:
        valid = (total is not None and math.isfinite(total)
                 and all(x is not None and math.isfinite(x) for x in values)
                 and math.isclose(math.fsum(values), total, rel_tol=1e-12, abs_tol=1e-14))
    except (ValueError, OverflowError):
        valid = False
    if not valid:
        _invalid(f'Components must be finite and sum to the total for each reading and paired difference. '
                 f'Check case {case!r}.')


def _verify_parts(study):
    for part in study.components:
        if part.benchmark['metric'].get('units') != study.benchmark['metric'].get('units'):
            _invalid('Use the same declared units for the total and its components.')
    for pair, *parts in zip(study.pairs, *(c.pairs for c in study.components), strict=True):
        for panel, *others in zip(pair, *parts, strict=True):
            if any(p.evidence != panel.evidence or p.rows.keys() != panel.rows.keys() for p in others):
                _invalid('All components need the same runs, cases and reading labels as the total.')
            for key, (value, _) in panel.rows.items():
                _check_sum(value, [p.rows[key][0] for p in others], key[0])
        # A large baseline can hide a discrepancy of the same size as the effect.
        for key in pair[0].rows.keys() & pair[1].rows.keys():
            differences = [b.rows[key][0]-a.rows[key][0] for a, b in [pair, *parts]]
            _check_sum(differences[0], differences[1:], key[0])


def breakdown(study, **options):
    """Keep the total and each additive contribution on exactly the same paired units."""
    _verify_parts(study)
    result = analyse(study, **options)
    if result['status'] == 'incomplete':
        _invalid(' '.join(result['issues']))
    result['components'] = []
    for part in study.components:
        report = analyse(part, **options)
        for warning in report['warnings']:
            if warning not in result['warnings']:
                result['warnings'].append(warning)
        result['components'].append(dict(metric=part.benchmark['metric'], estimate=report['estimate'],
                                         interval=report['interval'], issues=report['issues'],
                                         examples=report['examples']))
    _check_sum(result['estimate']['difference'], [c['estimate']['difference'] for c in result['components']],
               'aggregate change')
    result['warnings'].append('Components account for the observed difference. This identity does not establish '
                              'causation. Intervals are pointwise, with no adjustment for multiple comparisons.')
    return result


@dataclass(frozen=True, slots=True)
class _Change:
    before: float
    after: float


def _paired_values(a, b):
    """Carry both levels through the same aggregation as the within-case change."""
    if isinstance(a, _Change):
        return (_paired_values(a.after - a.before, b.after - b.before)
                + _paired_values(a.before, b.before) + _paired_values(a.after, b.after))
    return a, b, b - a


@dataclass(frozen=True, slots=True)
class _SessionBound:
    ratio: float
    expected: int
    lower: bool

    @property
    def key(self):
        return 'costs' if self.lower else 'rates'

    def met(self, observed):
        return observed <= self.ratio if self.lower else observed >= self.ratio


def _session_comparison(units, partial, bound, limit):
    """Keep complete session summaries even if another session could not be paired."""
    def ratio(b, a):
        value = b / a
        if not 0 < value < math.inf:
            _invalid('Cannot represent the session ratio. Rescale the observations.')
        return value

    observed = []
    for session, (a, b, _) in units.items():
        if session not in partial:
            value = ratio(b, a)
            observed.append(dict(session=session, baseline=a, candidate=b, ratio=value, met=bound.met(value)))
    observed.sort(key=lambda row: (-row['ratio'] if bound.lower else row['ratio'], row['session']))
    measured = len(observed)
    complete = not partial and measured == bound.expected
    missed = sum(not row['met'] for row in observed)
    a = b = relative = None
    if complete:
        a = statistics.median(row['baseline'] for row in observed)
        b = statistics.median(row['candidate'] for row in observed)
        relative = ratio(b, a)
    result = dict(expected=bound.expected, measured=measured, partial=len(partial), complete=complete,
                  baseline_median=a, candidate_median=b, median_ratio=relative,
                  median_met=bound.met(relative) if complete else None,
                  all_met=False if missed else (True if complete else None),
                  examples=observed[:limit], truncated=measured > limit)
    if bound.lower:
        result.update(ceiling=bound.ratio, lower_median=b < a if complete else None, above=missed)
    else:
        result.update(floor=bound.ratio, higher_median=b > a if complete else None, below=missed)
    return result


def _panel(left, right, fields, limit, bound):
    """Account for the full union. Never impute a null, absent or failed observation."""
    rows = defaultdict(list)
    missing, unmatched = [], 0
    partial = set()
    previous, split_case = None, None
    keys = left.rows.keys() | right.rows.keys()
    for case, labels in sorted(keys):
        path = _path(case, labels, fields)
        # Rows for one case are adjacent. Extra reading labels are outside the declared path.
        if previous is not None and previous[-1] == case and previous != path and split_case is None:
            split_case = case
        previous = path
        a, why_a = left.rows.get((case, labels), (None, 'absent'))
        b, why_b = right.rows.get((case, labels), (None, 'absent'))
        if bound and any(x is not None and not 0 < x < math.inf for x in (a, b)):
            _invalid('Use positive finite session measurements on both sides.')
        if a is None or b is None:
            if bound:
                partial.add(path[0])
            unmatched += 1
            if len(missing) < limit:
                missing.append(dict(case=case, group=dict(labels), baseline=why_a, candidate=why_b))
        else:
            rows[path].append(_paired_values(a, b))
    coverage = dict(baseline=left.evidence, candidate=right.evidence, keys=len(keys),
                    cases=len({key[0] for key in keys}), paired=len(keys) - unmatched, missing=unmatched,
                    missing_examples=missing, missing_truncated=unmatched > len(missing))
    units = _nested(rows) if rows else {}
    if bound:
        if len(units.keys() | partial) > MAX_UNITS:
            _invalid(f'Choose at most {MAX_UNITS:,} observed sessions.')
        coverage[bound.key] = _session_comparison(units, partial, bound, limit)
    return coverage, units, split_case


def _panels(study, unit, fields, limit, bound):
    """Check complete panel identity before using any paired means for inference."""
    pairs = study.pairs
    coverage, values, rows, issues = [], {}, [], set()
    expected = study.benchmark['cases'].get('count')
    for index, (left, right) in enumerate(pairs):
        report, units, split_case = _panel(left, right, fields, limit, bound)
        coverage.append(report)
        if unit in ('source', 'fit-source') and split_case is not None:
            issues.add(f'Case {split_case!r} has more than one source path. '
                       'Assign each case to one path through the selected groups.')
        if report['missing']:
            issues.add('Some paired measurements are absent or null. Inspect missing_examples.')
        if bound and not report[bound.key]['complete']:
            issues.add('The complete sessions do not match the requested panel. Check expected and partial counts.')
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

    if issues:
        return coverage, {}, [], issues
    return coverage, values, rows, issues


def seed_sensitivity(seeds, deltas, mean):
    """Drop each complete fit pair, keeping the original panel weights."""
    omissions = []
    for index, seed in enumerate(seeds):
        # Subtracting a large observation from a rounded total can erase the remaining signal.
        remaining = statistics.mean(deltas[:index] + deltas[index + 1:])
        if mean == 0:
            effect = 'unchanged' if remaining == 0 else 'break_tie'
        elif remaining == 0:
            effect = 'tie'
        else:
            effect = 'unchanged' if (mean < 0) == (remaining < 0) else 'reversal'
        omissions.append(dict(seed=seed, difference=deltas[index],
                              remaining_mean=remaining, effect=effect))
    return dict(lower=sum(d < 0 for d in deltas), tied=deltas.count(0), higher=sum(d > 0 for d in deltas),
                omissions=omissions)


def fit_sensitivity(pairs):
    """Describe user-supplied contrasts without making claims about their design."""
    maximum = study_limits.MAX_PAIRS
    if not isinstance(pairs, (list, tuple)) or not 2 <= len(pairs) <= maximum:
        _invalid(f'Supply 2 to {maximum} pairs of (seed, difference).')
    seeds, deltas = [], []
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            _invalid('Each fit needs a pair of (seed, difference).')
        seed, delta = pair
        if type(seed) is not int or seed in seeds:
            _invalid('Use distinct integer seeds.')
        if type(delta) not in (int, float) or not -sys.float_info.max <= delta <= sys.float_info.max:
            _invalid('Use finite numeric differences.')
        seeds.append(seed)
        deltas.append(float(delta))
    mean = statistics.mean(deltas)
    return dict(mean=mean, **seed_sensitivity(seeds, deltas, mean))


def _fit_sensitivity(pairs, values, means):
    seeds = [pairs[index][0].evidence['fit']['seed'] for index in values]

    def column(index):
        deltas = [row[index] for row in values.values()]
        mean = means[index]
        return dict(mean=mean, **seed_sensitivity(seeds, deltas, mean))

    if len(means) == 3:
        return dict(difference=column(2))
    return dict(before=column(5), after=column(8), change=column(2))


def _timed_sessions(study, fields, limit, bound, option):
    from . import session_clocks

    session_clocks.validate(option, study.benchmark['metric']['id'], study.pairs, fields, bound)
    if not bound.lower or not study.secondary or study.secondary.benchmark['metric']['id'] != option[0]:
        _invalid('Choose a cost ceiling and the recorded thread time metric.')
    elapsed, thread, clocks = session_clocks.summarize(study, fields, option[1], limit)
    if len(elapsed) > MAX_UNITS:
        _invalid(f'Choose at most {MAX_UNITS:,} observed sessions.')
    costs = _session_comparison(elapsed, set(), bound, limit)
    clocks['thread_costs'] = _session_comparison(thread, set(), bound, limit)

    def met(times):
        baseline, candidate, _ = times
        return bound.met(candidate / baseline)

    clocks['disagreements'] = sum(met(elapsed[key]) != met(thread[key]) for key in elapsed)
    left, right = study.pairs[0]
    count = len(left.rows)
    report = dict(baseline=left.evidence, candidate=right.evidence, keys=count,
                  cases=study.benchmark['cases']['count'], paired=count, missing=0,
                  missing_examples=[], missing_truncated=False, costs=costs)
    issues = set()
    if not costs['complete']:
        issues.add('The complete sessions do not match the requested panel. Check expected and partial counts.')
    return [report], elapsed if not issues else {}, issues, clocks


def _analyse(study, unit, fields, limit, interval_method, bound, omit_one_fit, thread_time):
    if omit_one_fit and unit not in FIT_UNITS:
        _invalid('Use omit_one_fit only with fit-level units.')
    pairs = study.pairs
    by_fit = unit in FIT_UNITS
    crossed = unit in CROSSED
    if not by_fit and len(pairs) != 1:
        _invalid('For variation across cases, sources or sessions choose exactly one fixed pair of runs.')
    if thread_time is not None:
        coverage, values, issues, clocks = _timed_sessions(study, fields, limit, bound, thread_time)
        rows = []
    else:
        coverage, values, rows, issues = _panels(study, unit, fields, limit, bound)
    incomplete = bool(issues)
    shared = _shared(pairs)
    warnings = []
    within = unit == 'within-fit'
    if within:
        warnings.append('Each shared fit gets one vote on this fixed panel. Verify that both arguments use '
                        'the intended weights and that fits are independent across pairs.')
    elif shared:
        warnings.append('The evaluations share training runs. Check common ancestors before interpreting differences.')
    if by_fit:
        issues.update(_fit_issues(pairs, within=within))
        if shared and not within:
            issues.add('Shared training runs prevent independent fit inference.')
    if len(values) > MAX_UNITS or (rows and len(rows[0]) > MAX_UNITS):
        _invalid(f'Choose at most {MAX_UNITS:,} independent units on each axis.')
    if not incomplete and len(values) < 2:
        issues.add('At least two independent units are required to estimate variation.')
    paired_t = interval_method == 'paired-t'
    if paired_t:
        warnings.append('The paired t interval assumes independent, identically and normally distributed '
                        'paired fit differences on this fixed panel. Few seeds make this hard to assess.')
    elif rows:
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
        if paired_t:
            issues.add('All paired fit differences are equal. Cannot estimate a t interval with zero spread.')
        else:
            warnings.append('Every observed unit has the same difference. A zero-width interval cannot establish certainty.')

    def describe(row):
        return dict(baseline=row[0], candidate=row[1], difference=row[2])

    examples = [dict(unit=key, **describe(values[key])) for key in sorted(values)[:limit]]
    if by_fit:
        for example in examples:
            fit = pairs[example['unit']][0].evidence['fit']
            example['baseline_seed'] = fit['seed'] if fit else None
    means = _means(values.values()) if values else ()
    estimate = describe(means) if means else None
    interval = None
    if not issues and paired_t:
        interval = _paired_t(differences, estimate['difference'])
    elif not issues:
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
    if thread_time is not None:
        result.update(clocks=clocks, weighting='sum_of_case_medians')
        warnings.append('Only elapsed time contributes to the estimate and any interval. '
                        'Elapsed time minus calling thread time '
                        'does not identify a cause or measure total CPU or GPU work.')
    if omit_one_fit:
        result['fit_sensitivity'] = None if issues else _fit_sensitivity(pairs, values, means)
    if bound:
        result[bound.key] = coverage[0].pop(bound.key)
    if paired_t:
        result['interval_method'] = interval_method
    if len(means) > 3:
        result['condition_estimates'] = dict(before=describe(means[3:6]), after=describe(means[6:]))
    if crossed:
        result['axes'] = dict(fits=len(rows), panel_unit='source' if fields else 'case',
                              panel_units=len(rows[0]) if rows else 0)
    return result


def _changes(panel, field, before, after):
    """Pair within a run first. Retain partial keys so even shared holes block inference."""
    readings = defaultdict(dict)
    for (case, labels), observation in panel.rows.items():
        condition = dict(labels).get(field)
        if condition not in (before, after):
            _invalid(f'Each reading must label {field} with either {before!r} or {after!r}. Check case {case!r}.')
        other = tuple(item for item in labels if item[0] != field)
        readings[case, other][condition] = observation
    rows = {}
    for key, values in readings.items():
        missing = []
        for condition in (before, after):
            value, reason = values.get(condition, (None, 'absent'))
            if value is None:
                missing.append(f'{field}={condition} ({reason})')
        if missing:
            rows[key] = None, ', '.join(missing)
        else:
            rows[key] = _Change(values[before][0], values[after][0]), None
    from . import study_runs
    return study_runs.Panel(panel.evidence, rows)


def _condition_study(study, fields, change):
    if (not isinstance(change, (tuple, list)) or len(change) != 3
            or not all(isinstance(x, str) and x.isprintable() and x.strip() == x and x for x in change)
            or not _GROUP.fullmatch(change[0]) or change[1] == change[2]):
        _invalid('Choose a condition group key and two distinct nonempty labels in order.')
    if change[0] in fields:
        _invalid('Remove the condition key from group_by. Each change already pairs both labels.')
    pairs = [tuple(_changes(panel, *change) for panel in pair) for pair in study.pairs]
    from . import study_runs
    return study_runs.Study(study.benchmark, pairs)


def analyse(study, *, unit, group_by=None, limit=20, interval_method='bootstrap', change=None,
            rate_floor=None, cost_ceiling=None, omit_one_fit=False, thread_time=None):
    if rate_floor is not None and cost_ceiling is not None:
        _invalid('Choose either a rate floor or a cost ceiling.')
    bound = None
    lower = cost_ceiling is not None
    requested = cost_ceiling if lower else rate_floor
    if requested is not None:
        direction = 'lower' if lower else 'higher'
        if unit != 'session' or change is not None or study.benchmark['metric'].get('better') != direction:
            option = 'cost_ceiling' if lower else 'rate_floor'
            _invalid(f'Use {option} only on a {direction}-is-better session metric without a condition change.')
        if (not isinstance(requested, (tuple, list)) or len(requested) != 2
                or type(requested[0]) not in (int, float) or not 0 < requested[0] <= sys.float_info.max
                or type(requested[1]) is not int or not 1 <= requested[1] <= MAX_UNITS):
            _invalid(f'Supply a positive ratio and 1 to {MAX_UNITS} expected sessions.')
        bound = _SessionBound(*requested, lower)
    fields = options(unit, group_by, limit, interval_method)
    try:
        if change is not None:
            study = _condition_study(study, fields, change)
        result = _analyse(study, unit, fields, limit, interval_method, bound, omit_one_fit, thread_time)
        if change is not None:
            result.update(contrast='candidate_change_minus_baseline_change',
                          condition_change=dict(field=change[0], before=change[1], after=change[2]))
            result.setdefault('condition_estimates', None)
        return result
    except (OverflowError, ValueError) as error:
        raise ProjectError('Paired statistics exceed the supported numeric range. Rescale both sides.', 'invalid') from error


def paired_review(study, selection, *, unit, group_by, interval_method, detail, expected_report_sha256):
    """Project the same verified analysis for a short read or an exact evidence recheck."""
    scopes = {
        'fit': 'Paired training seeds on a fixed evaluation panel.',
        'within-fit': 'Paired evaluation arguments on shared weights, across fits on a fixed panel.',
        'fit-case': 'Training seed pairs crossed with evaluation cases.',
        'fit-source': 'Training seed pairs crossed with evaluation sources.',
    }
    report = analyse(study, unit=unit, group_by=group_by, interval_method=interval_method)
    raw = json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    digest = hashlib.sha256(raw).hexdigest()
    if expected_report_sha256 is not None and expected_report_sha256 != digest:
        raise ProjectError('The paired report differs from the expected evidence. Review a new summary.', 'stale')
    result = {key: report[key] for key in ('unit', 'group_by', 'units', 'status', 'contrast', 'weighting',
                                          'independence', 'estimate', 'interval', 'issues', 'warnings')}
    if 'axes' in report:
        result['axes'] = report['axes']
    pairs = report['pairs']
    result.update(benchmark=study.benchmark['reference'], metric=study.benchmark['metric'],
                  baseline_prefix=selection.baseline, candidate_prefix=selection.candidate,
                  scope=scopes[unit], interval_method=interval_method, report_sha256=digest,
                  pair_count=len(pairs), seeds=[p['baseline']['fit']['seed'] for p in pairs],
                  case_counts=sorted({p['cases'] for p in pairs}), missing=sum(p['missing'] for p in pairs),
                  shared_training_run_count=len(report['shared_training_runs']))
    if detail == 'full':
        result['report'] = report
    return result


def factor_options(factors, *, block=None, group_by=None):
    """Two or three directed changes. Compare exact JSON scalar types, including booleans."""
    if not isinstance(factors, (tuple, list)) or len(factors) not in (2, 3):
        _invalid('Supply two or three factors, each with a setting name and two levels.')
    if group_by is not None and (not isinstance(group_by, str) or not _GROUP.fullmatch(group_by)):
        _invalid('Use one lowercase group field to separate evaluation results.')
    result = []
    settings = factors if block is None else [*factors, block]
    for item in settings:
        if not isinstance(item, (tuple, list)) or len(item) != 3:
            _invalid('Supply a setting name and two levels for each factor.')
        key, before, after = item
        if (not isinstance(key, str) or not _GROUP.fullmatch(key) or key == 'seed'
                or any(key == prior[0] for prior in result)):
            _invalid('Use distinct lowercase setting names other than seed.')
        for level in (before, after):
            if (type(level) not in (str, bool, int, float) or (type(level) is float and not math.isfinite(level))
                    or (type(level) is str and (not level.isprintable() or not level.strip()))):
                _invalid('Use printable strings, booleans or finite numbers for the factor levels.')
        if before == after or type(before) is not type(after):
            _invalid('Choose two different levels of the same type per factor.')
        result.append(list(item))
    return result


def _blocks(study, size):
    if _shared(study.pairs):
        _invalid('Shared training runs prevent independent factorial comparisons.')
    blocks, designs = defaultdict(dict), set()
    for pair in study.pairs:
        for panel in pair:
            fit = panel.evidence['fit']
            if not fit or fit['seed'] is None or fit['continued']:
                _invalid('Each subject needs an uncontinued recipe fit with an integer seed.')
            designs.add(fit['residual_sha256'])
            seed, cell = fit['seed'], fit['cell']
            if cell in blocks[seed]:
                prior = blocks[seed][cell].evidence
                names = f"{prior['subject']} and {panel.evidence['subject']}"
                if prior['fit']['residual_sha256'] != fit['residual_sha256']:
                    _invalid(f'Duplicate cell for seed {seed}. Subjects {names} differ beyond the selected factors. '
                             'Compare the other recipe settings, inputs and execution evidence. '
                             'Use one consistent design for each analysis.')
                _invalid(f'Duplicate cell for seed {seed}. Subjects {names} have the same recorded design. '
                         'Include one subject per seed and factor combination.')
            blocks[seed][cell] = panel
    if len(designs) != 1:
        _invalid('Recorded designs differ beyond the seed and factors. Check settings, inputs and execution evidence.')
    for seed in sorted(blocks):
        if set(blocks[seed]) != set(range(size)):
            _invalid(f'Missing combinations for seed {seed}. Include every cell exactly once.')
        yield seed, [blocks[seed][i] for i in range(size)]


def _contrast_weights(size):
    """Cell bits select changed levels. Difference along selected axes, average over free axes."""
    def weights(axes, fixed=None):
        cells = range(size)
        if fixed is not None:
            # Exactly one remaining axis is held at its before or after level.
            cells = [i for i in cells if bool(i & ~axes) == fixed]
        divisor = len(cells) // (2**axes.bit_count())
        return [(i, (-1 if (axes & ~i).bit_count() % 2 else 1)) for i in cells], divisor

    result = dict(first=weights(1), second=weights(2), interaction=weights(size-1))
    if size == 4:
        result.update(first_at_before=weights(1, False), first_at_after=weights(1, True))
    else:
        result['third'] = weights(4)
        for key, axes in [('first_second', 3), ('first_third', 5), ('second_third', 6)]:
            result[key] = weights(axes)
            result[key+'_at_before'] = weights(axes, False)
            result[key+'_at_after'] = weights(axes, True)
    return result


def _block_scores(panels, keys, contrasts):
    """Compute all contrasts on each reading before any mean can round away the change."""
    cases = defaultdict(list)
    for key in keys:
        values = tuple(panel.rows[key][0] for panel in panels)
        if None in values:
            _invalid(f'Missing measurement in case {key[0]!r}. Check every fit.')
        changes = (math.fsum(values[i]*sign for i, sign in terms)/divisor
                   for terms, divisor in contrasts.values())
        cases[key[0]].append((*values, *changes))
    return _means(_means(readings) for readings in cases.values())


def _factorial_groups(keys, field):
    if field is None:
        return {None: keys}
    groups = defaultdict(list)
    for key in keys:
        _, pairs = key
        label = dict(pairs).get(field)
        if label is None or not label.strip() or not label.isprintable():
            _invalid(f'Expected a printable {field} label for every reading.')
        groups[label].append(key)
        if len(groups) > 16:
            _invalid('Choose a group field with at most 16 labels.')
    expected = None
    for items in groups.values():
        panel = {(case, tuple(p for p in pairs if p[0] != field)) for case, pairs in items}
        if expected is not None and panel != expected:
            _invalid(f'Every {field} label must cover the same cases and remaining groups.')
        expected = panel
    return dict(sorted(groups.items()))


def _descriptive_blocks(study, factors, block, group_by, keys, cases, contrasts):
    # The block setting is the highest cell bit, so all lower bits retain their usual meaning.
    size = 2**len(factors)
    levels = block[1:] if block is not None else [None]
    groups = _factorial_groups(keys, group_by)
    rows = []
    for seed, panels in _blocks(study, size*len(levels)):
        for index, level in enumerate(levels):
            selected = panels[index*size:(index+1)*size]
            estimates = []
            for label, readings in groups.items():
                scores = _block_scores(selected, readings, contrasts)
                estimates.append(dict(label=label, readings_per_fit=len(readings), cells=list(scores[:size]),
                                      effects=dict(zip(contrasts, scores[size:], strict=True))))
            rows.append(dict(seed=seed, level=level, groups=estimates, evidence=[p.evidence for p in selected]))
    return dict(format='tuldok_factorial_blocks_v1', status='descriptive', benchmark=study.benchmark,
                factors=factors, block=block, group_by=group_by, cases=cases, blocks=rows,
                assumptions='Separate contrasts within each seed. Repeated settings and groups share evidence. '
                            'No pooled estimates or intervals.')


def factorial(study, factors, *, block=None, group_by=None):
    """The first setting varies fastest in the cell order. Contrast before averaging seeds."""
    keys = study.pairs[0][0].rows.keys()
    cases = len({case for case, _ in keys})
    if study.benchmark['cases'].get('count', cases) != cases:
        _invalid('Observed case count differs from the declared benchmark count.')
    size = 2**len(factors)
    contrasts = _contrast_weights(size)
    if any(panel.rows.keys() != keys for pair in study.pairs for panel in pair):
        _invalid('Every fit must cover the same panel of cases and groups.')
    try:
        if block is not None or group_by is not None:
            return _descriptive_blocks(study, factors, block, group_by, keys, cases, contrasts)
        rows = []
        for seed, panels in _blocks(study, size):
            scores = _block_scores(panels, keys, contrasts)
            rows.append(dict(seed=seed, cells=list(scores[:size]), evidence=[p.evidence for p in panels],
                             **dict(zip(contrasts, scores[size:], strict=True))))
        effects = {}
        for key in contrasts:
            deltas = [row[key] for row in rows]
            mean = _mean(deltas)
            if not math.isfinite(mean):
                _invalid('Rescale the metric to represent all contrasts.')
            interval = None if min(deltas) == max(deltas) else _paired_t(deltas, mean)
            effects[key] = dict(mean=mean, interval=interval)
        cells = list(_means(row['cells'] for row in rows))
    except (OverflowError, ValueError) as error:
        raise ProjectError('Rescale the metric to represent the paired effects.', 'invalid') from error
    return dict(format='tuldok_factorial_v1', benchmark=study.benchmark, factors=factors,
                cells=cells, effects=effects, seeds=rows, cases=cases,
                assumptions='Pointwise paired t intervals assume independent, roughly normal seed contrasts '
                            'on this fixed panel. Constant contrasts have no interval. Verify treatment fidelity.')
