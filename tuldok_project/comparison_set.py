"""Apply a short list of outcomes to matched seed contrasts from one verified capture."""
import json

from . import builds, documents, study_runs, uncertainty
from .errors import ProjectError

FORMAT = 'tuldok_uncertainty_set_v1'
WARNING = ('Intervals are pointwise. Comparisons can reuse fits and cases. Do not count reports as independent '
           'replications or select thresholds after seeing the results.')


def _selection(design, margins, interval_method):
    if (not isinstance(design, dict) or set(design) != {'benchmark', 'contrasts', 'outcomes'}
            or not documents.is_name(documents.bare_name(design['benchmark'], 'benchmarks'))):
        raise ProjectError('Supply a comparison object with benchmark, contrasts and outcomes.', 'invalid')

    def rows(key, minimum):
        items = design[key]
        if (not isinstance(items, list) or not 1 <= len(items) <= 64
                or any(not isinstance(row, list) or not minimum <= len(row) <= 2
                       or not all(map(documents.is_name, row)) or len(set(row)) != len(row) for row in items)
                or len(set(map(tuple, items))) != len(items)):
            names = 'two different prefixes' if minimum == 2 else 'one or two distinct metrics'
            raise ProjectError(f'Use 1 to 64 distinct {key} with {names} in each row.', 'invalid')
        return [row.copy() for row in items]

    contrasts, outcomes = rows('contrasts', 2), rows('outcomes', 1)
    metrics = list(dict.fromkeys(key for row in outcomes for key in row))
    if len(contrasts)*len(outcomes) > 64 or len(metrics) > 8:
        raise ProjectError('Choose at most 64 comparisons and eight distinct metrics.', 'invalid')
    for row in outcomes:
        uncertainty.margin_options(margins, row[1] if len(row) == 2 else None, interval_method)
    return contrasts, outcomes, metrics


def _share(reports):
    """Replace only complete, identical evidence values. Preserve every pair's own coverage."""
    evidence, positions, results = [], {}, []

    def index(item):
        key = json.dumps(item, sort_keys=True, separators=(',', ':'), allow_nan=False)
        if key not in positions:
            positions[key] = len(evidence)
            evidence.append(item)
        return positions[key]

    for report in reports:
        item = report.copy()
        if item.pop('format') != uncertainty.FORMAT:
            raise ProjectError('Expected a paired uncertainty report.', 'invalid')
        item['pairs'] = []
        for row in report['pairs']:
            pair = row.copy()
            for side in ('baseline', 'candidate'):
                pair[side + '_index'] = index(pair.pop(side))
            item['pairs'].append(pair)
        results.append(item)
    return dict(format=FORMAT, report_format=uncertainty.FORMAT, warning=WARNING, evidence=evidence, reports=results)


def compare(directory, design, *, unit, fields, limit, interval_method, margins, dsn, rebind, on_conflict):
    if unit not in ('fit', 'within-fit'):
        raise ProjectError('Use fit or within-fit for a set of paired comparisons.', 'invalid')
    contrasts, outcomes, metrics = _selection(design, margins, interval_method)
    benchmark = design['benchmark']
    with builds.opened(directory, dsn, rebind=rebind, on_conflict=on_conflict) as project:
        protocol, declared, panels, groups = study_runs.read_comparisons(project, benchmark, contrasts, metrics)

    def study(ids, key):
        pairs = [(panels[a][key], panels[b][key]) for a, b in ids]
        return study_runs.Study(dict(protocol, metric=declared[key]), pairs)

    def report(ids, row):
        primary = study(ids, row[0])
        options = dict(unit=unit, limit=limit, interval_method=interval_method)
        if len(row) == 1:
            return uncertainty.analyse(primary, group_by=fields, **options)
        primary.secondary = study(ids, row[1])
        return uncertainty.tradeoff(primary, fields=fields, margins=margins, **options)

    answer = _share(report(ids, row) for ids in groups for row in outcomes)
    answer['selection'] = dict(benchmark=benchmark, contrasts=contrasts, outcomes=outcomes)
    return answer
