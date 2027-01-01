"""Descriptive changes in paired arm gaps under two matched interventions."""
from math import fsum, isfinite

from . import saved_cases, saved_conditions


def _alternatives(roster, anchor):
    levels = {x for cell in roster for x in cell}
    others = sorted(levels - {anchor})
    if anchor not in levels or not others:
        raise ValueError('Choose an observed anchor and at least one alternative.')
    needed = {(anchor, anchor)}
    for k in others:
        needed.update(((k, anchor), (anchor, k), (k, k)))
    if missing := needed - roster.keys():
        raise ValueError(f'Missing paired evaluations at {sorted(missing)}.')
    if len(roster) != len(needed) and len(roster) != len(levels)**2:
        raise ValueError('Export just the matched switches or the full grid of factor pairs.')
    return others


def _mean(values):
    value = fsum(values) / len(values)
    if not isfinite(value):
        raise ValueError('Rescale observations before comparing switches.')
    return value


def average_spec(doc, average_over):
    fields = doc.get('summary', {}).get('group_by', [])
    spec = saved_cases.average_spec(average_over, doc) if average_over is not None else None
    if fields and (len(fields) != 1 or not spec):
        raise ValueError('For grouped readings give --average-over with the sole group field and all levels.')
    return spec


def paired_cells(roster, arms, read, count, spec):
    _, baseline, candidate = arms
    labels = None
    for coordinates, pair in roster.items():
        left = saved_conditions.readings(pair[baseline], read, labels)
        if labels is None:
            labels = set(left)
            cases = {case for case, _ in labels}
            groups = {((spec['field'], level),) for level in spec['levels']} if spec else {()}
            if len(cases) != count or len(labels) != count * len(groups) or any(g not in groups for _, g in labels):
                raise ValueError('Expected every declared case with exactly the requested reading levels.')
        right = saved_conditions.readings(pair[candidate], read, labels)
        # Match before subtracting. Each case has the same number of readings.
        values = [right[key] - left[key] for key in sorted(left)]
        info = dict(baseline=pair[baseline], candidate=pair[candidate],
                    baseline_mean=_mean(left.values()), candidate_mean=_mean(right.values()), gap=_mean(values))
        yield coordinates, values, info


def _effects(gaps, anchor, others):
    origin = gaps[anchor, anchor]

    def change(a, b):
        return _mean([x-y for x, y in zip(gaps[a, b], origin, strict=True)])

    changes = []
    for k in others:
        first, second, both = gaps[k, anchor], gaps[anchor, k], gaps[k, k]
        interaction = _mean([fsum([z, -x, -y, base])
                             for x, y, z, base in zip(first, second, both, origin, strict=True)])
        changes.append(dict(alternative=k, first=change(k, anchor), second=change(anchor, k),
                            both=change(k, k), interaction=interaction))

    def average(rows):
        return {key: _mean([r[key] for r in rows]) for key in ('first', 'second', 'both', 'interaction')}

    omissions = [dict(omitted=k, **average([r for r in changes if r['alternative'] != k]))
                 for k in others if len(others) > 1]
    return changes, average(changes), omissions


def _majority(direction, changes, mean, omissions):
    sign = 1 if direction == 'increase' else -1

    def check(key):
        def majority(row):
            return sign * row['both'] > 0 and sign * row[key] > sign * row['both']/2

        wrong = [r['alternative'] for r in changes if sign * r[key] <= 0]
        failed = [r['omitted'] for r in omissions if not majority(r)]
        passed = majority(mean) and not wrong and not failed
        return dict(passed=passed if omissions else None, overall_majority=majority(mean),
                    wrong_direction=wrong, failed_omissions=failed)

    return dict(direction=direction, first=check('first'), second=check('second'))


def compare(project, root, benchmark, metric, *, arms, factors, anchor, average_over, majority, arm_type,
            verify_inputs=False, expect_inventory=None):
    arms = saved_conditions.factor('arms', arms)
    if (not isinstance(factors, (tuple, list)) or len(factors) != 2
            or any(not isinstance(k, str) or not k or k.strip() != k or not k.isprintable() for k in factors)
            or len(set([arms[0], *factors])) != 3 or type(anchor) is not int):
        raise ValueError('Give two distinct integer settings apart from the arm and one integer anchor.')
    if majority not in (None, 'increase', 'decrease'):
        raise ValueError('Choose increase or decrease for the majority check.')
    with saved_conditions.study(project, root, benchmark, metric, arms, factors, arm_type,
                                verify_inputs=verify_inputs, expect_inventory=expect_inventory) as study:
        context, roster, read, doc = study
        others = _alternatives(roster, anchor)
        spec = average_spec(doc, average_over)
        gaps, cells = {}, []
        for coordinates, values, info in paired_cells(roster, arms, read, context['cases'], spec):
            gaps[coordinates] = values
            cells.append(dict(first=coordinates[0], second=coordinates[1], **info))
    changes, mean, omissions = _effects(gaps, anchor, others)
    return dict(format='tuldok_saved_switches_v1', **context, factors=list(factors), anchor=anchor,
                anchor_gap=_mean(gaps[anchor, anchor]), average_over=spec, cells=cells,
                changes=changes, mean=mean, omissions=omissions,
                majority=_majority(majority, changes, mean, omissions) if majority else None)
