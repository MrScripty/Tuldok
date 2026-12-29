"""Paired sample diagnostics on a balanced fit × calibration sample × case panel."""
from collections import defaultdict
import math
from operator import itemgetter

from . import uncertainty
from .errors import ProjectError

FORMAT = 'tuldok_sample_sensitivity_v1'


def _invalid(message):
    raise ProjectError(message, 'invalid')


def _mean(values):
    return math.fsum(values) / len(values)


def _crossing(panel, field, samples):
    """Check the shared panel once, including gaps common to every model and seed."""
    declared = set(samples)
    groups = defaultdict(set)
    for case, labels in panel.rows:
        sample = dict(labels).get(field)
        if sample not in declared:
            _invalid(f'Expected a declared sample label for {field} in case {case!r}. Found {sample!r}.')
        other = tuple(item for item in labels if item[0] != field)
        groups[case, other].add(sample)
    for (case, other), observed in groups.items():
        if observed != declared:
            missing = sorted(declared - observed)[0]
            _invalid(f'Missing sample {missing!r} in case {case!r} with reading labels {dict(other)!r}.')


def _cells(pairs, field):
    """Collapse repeats within each cell. Every case has equal weight even with unequal repeat counts."""
    gaps = {}
    for index, (left, right) in enumerate(pairs):
        readings = defaultdict(list)
        for key, (baseline, _) in left.rows.items():
            case, labels = key
            readings[dict(labels)[field], case].append(right.rows[key][0] - baseline)
        for (sample, case), values in readings.items():
            gaps[index, sample, case] = _mean(values)
    return gaps


def _effects(gaps):
    """Remove the grand mean, then orthogonal main and pair effects on the complete grid."""
    center = _mean(gaps.values())
    residual = {key: value - center for key, value in gaps.items()}
    rms = {}
    for name, axes in (('fit', (0,)), ('sample', (1,)), ('case', (2,)),
                       ('fit_sample', (0, 1)), ('fit_case', (0, 2)), ('sample_case', (1, 2))):
        project = itemgetter(*axes)
        groups = defaultdict(list)
        for key, value in residual.items():
            groups[project(key)].append(value)
        effect = {key: _mean(values) for key, values in groups.items()}
        rms[name] = math.hypot(*effect.values()) / math.sqrt(len(effect))
        for key in residual:
            residual[key] -= effect[project(key)]
    rms['fit_sample_case'] = math.hypot(*residual.values()) / math.sqrt(len(residual))
    if not all(math.isfinite(value) for value in rms.values()):
        _invalid('Rescale the metric to represent the sample effects.')
    return rms


def _summaries(gaps, samples, pairs, better):
    by_pair = defaultdict(list)
    for (index, sample, _), gap in gaps.items():
        by_pair[sample, index].append(gap)
    rows = []
    wins = dict(baseline=0, candidate=0, ties=0)
    for sample in samples:
        values = [_mean(by_pair[sample, i]) for i in range(len(pairs))]
        delta = _mean(values)
        if delta == 0:
            winner = 'ties'
        elif (delta > 0) == (better == 'higher'):
            winner = 'candidate'
        else:
            winner = 'baseline'
        wins[winner] += 1
        rows.append(dict(label=sample, difference=delta, winner=winner, by_pair=values))
    return rows, wins


def analyse(study, field, samples):
    """Describe all sample choices. Only paired fits contribute independent units to the interval."""
    uncertainty.options('fit', [field], 1)
    if (not isinstance(samples, (tuple, list)) or not 2 <= len(samples) <= 64
            or not all(isinstance(s, str) and 1 <= len(s) <= 128 and s.isprintable() and s == s.strip()
                       for s in samples) or len(set(samples)) != len(samples)):
        _invalid('Declare 2 to 64 distinct nonempty sample labels of up to 128 characters each.')
    better = study.benchmark['metric'].get('better')
    if better not in ('higher', 'lower'):
        _invalid('Choose a metric declaring whether higher or lower is better.')
    count = study.benchmark['cases'].get('count')
    if not count:
        _invalid('Declare the benchmark case count to check the complete evaluation panel.')
    comparison = uncertainty.analyse(study, unit='fit', interval_method='paired-t', limit=64)
    if comparison['status'] == 'incomplete':
        for pair in comparison['pairs']:
            if pair['missing_examples']:
                row = pair['missing_examples'][0]
                _invalid(f"Missing or null reading in case {row['case']!r} with labels {row['group']!r}. "
                         f"Check runs {pair['baseline']['run']} and {pair['candidate']['run']}.")
        _invalid('Incomplete sample comparison. ' + ' '.join(comparison['issues']))
    _crossing(study.pairs[0][0], field, samples)
    try:
        gaps = _cells(study.pairs, field)
        rows, wins = _summaries(gaps, samples, study.pairs, better)
        rms = _effects(gaps)
    except (OverflowError, ValueError) as exc:
        raise ProjectError('Rescale the metric to represent the sample effects.', 'invalid') from exc
    return dict(format=FORMAT, field=field, counts=dict(pairs=len(study.pairs), samples=len(samples), cases=count),
                comparison=comparison, samples=rows, wins=wins, rms=rms,
                ranking_reversal=bool(wins['baseline'] and wins['candidate']),
                warnings=['The fit interval conditions on these fixed samples and cases. '
                          'Sample rankings and RMS effects are descriptive.',
                          'Verify sample membership and separation from evaluation cases in the source data.'])
