"""Summarize author-selected CSV controls. These observations never certify a scientific result."""
from decimal import Decimal, InvalidOperation
from json import dumps
import operator
import re

from .errors import ProjectError


def _exception(item, case, **observed):
    item['exceptions'] += 1
    if item['first_exception'] is None:
        item.update(first_exception=case, observed=observed)


def _finish(item, detail):
    if not item['checked']:
        return dict(item, description=f'{dumps(item["column"])} · no paired cases to check')
    count = item['exceptions']
    result = f'{count} exception' + ('' if count == 1 else 's') + f' in {item["checked"]}'
    text = f'{dumps(item["column"])} · {detail} · {result}'
    if item['first_exception'] is not None:
        text += ' · first exception at case ' + dumps(item['first_exception'])
        text += ' · ' + ', '.join(f'{label} {dumps(value)}' for label, value in item['observed'].items())
    return dict(item, description=text)


def agreement(columns):
    return [dict(column=name, selected_correct=0, baseline_correct=0, checked=0,
                 exceptions=0, first_exception=None) for name in columns]


def observe_pair(items, key, truth, current, baseline):
    for item, left, right in zip(items, current, baseline, strict=True):
        item['checked'] += 1
        item['selected_correct'] += left == truth
        item['baseline_correct'] += right == truth
        if left != right:
            _exception(item, key, selected=left, baseline=right)


def paired(items):
    return [_finish(item, f'{item["selected_correct"]} correct in selected, {item["baseline_correct"]} in baseline'
                    ' · exact agreement required on paired cases') for item in items]


def _number(value, name):
    if re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?', value):
        try:
            return Decimal(value)
        except InvalidOperation:
            pass
    raise ProjectError(f'Use finite decimal numbers for the control and its limit. Check {name!r}.', 'invalid')


def numeric(index, columns, rules):
    """Compare unrounded values including off-page records and unused fallback cells."""
    if not index:
        raise ProjectError('Choose a nonempty CSV for control limits.', 'invalid')
    results = []
    for rule in rules:
        name = rule['column']
        lower = 'minimum' in rule
        bound = 'minimum' if lower else 'maximum'
        beyond = operator.lt if lower else operator.gt
        limit = _number(rule[bound], name)
        i = columns.index(name)
        fallback = rule.get('fallback')
        if fallback:
            if fallback['column'] == name:
                raise ProjectError('Choose a distinct column for the alternative limit.', 'invalid')
            j = columns.index(fallback['column'])
            alternative = _number(fallback['maximum'], fallback['column'])
        item = dict(column=name, checked=len(index), exceptions=0, first_exception=None, fallback_used=0,
                    first_fallback=None, rule=rule)
        extreme = None
        for case, row in index.items():
            value = _number(row[i], name)
            if extreme is None or beyond(value, extreme):
                extreme = value
                item.update(extreme=row[i], extreme_case=case)
            if fallback:
                other = _number(row[j], fallback['column'])
            if beyond(value, limit):
                if fallback and other <= alternative:
                    item['fallback_used'] += 1
                    if item['first_fallback'] is None:
                        item['first_fallback'] = case
                elif fallback:
                    _exception(item, case, value=row[i], fallback=row[j])
                else:
                    _exception(item, case, value=row[i])
        sign = '≥' if lower else '≤'
        detail = f'{bound} {item["extreme"]} at {dumps(item["extreme_case"])} · require {sign} {rule[bound]}'
        if fallback:
            detail += (f' or {dumps(fallback["column"])} ≤ {fallback["maximum"]}'
                       f' · {item["fallback_used"]} used fallback')
            if item['first_fallback'] is not None:
                detail += ' · first fallback at case ' + dumps(item['first_fallback'])
        results.append(_finish(item, detail))
    return results
