"""Read-only arithmetic membership of an explicitly bound saved summary; not assessment."""
import argparse
import hashlib
import json
import re
import sys
from decimal import Decimal

from . import decision_rule, documents, folder, saved_comparison, snapshot

FORMAT = 'tuldok_absolute_summary_binding_v1'
STATISTICS = {'mean', 'median', 'min', 'max'}
FIELDS = {'format', 'rule_sha256', 'comparison_sha256', 'side', 'benchmark',
          'subject', 'statistic', 'operation'}


def _read(path):
    raw = folder.read(None, path, decision_rule.LIMIT)
    documents.decode(raw)
    return raw, json.loads(raw, parse_float=Decimal)


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def project(directory, rule_path, comparison_path, binding_path):
    """No paths/commands embedded in any input are followed. All paths are explicit."""
    rule_raw, rule = _read(rule_path)
    report_raw = folder.read(None, comparison_path, folder.DEFINITION_LIMIT)
    binding_raw, binding = _read(binding_path)
    if (not isinstance(binding, dict) or set(binding) != FIELDS
            or binding.get('format') != FORMAT
            or binding.get('operation') != 'absolute_summary'):
        raise ValueError('Use an explicit absolute summary binding.')
    for field, raw in (('rule_sha256', rule_raw), ('comparison_sha256', report_raw)):
        pin = binding[field]
        if not isinstance(pin, str) or not re.fullmatch('[0-9a-f]{64}', pin) or pin != _digest(raw):
            raise ValueError('Binding digest does not match the selected file.')
    side, statistic = binding['side'], binding['statistic']
    _selection(side, statistic)
    # The same captured bytes supply the digest, Git recheck and exact decimal value.
    comparison = saved_comparison.check_review_bytes(directory, report_raw)
    return checked_membership(
        rule, report_raw, comparison, side=side, statistic=statistic,
        expected=(binding['benchmark'], binding['subject']),
        pins={'rule': _digest(rule_raw), 'comparison': _digest(report_raw), 'binding': _digest(binding_raw)},
    )


class Refused(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _selection(side, statistic):
    if not isinstance(side, str) or side not in {'baseline', 'candidate'}:
        raise Refused('invalid-summary-side', 'Select a comparison side.')
    if not isinstance(statistic, str) or statistic not in STATISTICS:
        raise Refused('unsupported-summary-statistic', 'Unsupported summary statistic.')


def checked_membership(rule, report_raw, comparison, *, side, statistic, pins, expected=None):
    """Compute membership only after caller pinned the rule and verified exact report bytes.

    expected is the legacy stand-alone binding's explicit benchmark and subject.
    Proposal callers have instead selected a role in the exact committed report.
    """
    _selection(side, statistic)
    declaration = decision_rule.preflight(rule, comparison=comparison)
    if declaration['state'] != 'declared':
        raise Refused('incompatible-declarations', 'Rule is not a complete consistent declaration.')
    if rule['endpoint'].get('operation') != 'absolute_summary':
        raise Refused('unsupported-summary-operation',
                      'Rule must explicitly declare the same absolute summary operation.')
    report = json.loads(report_raw, parse_float=Decimal, parse_int=Decimal)
    endpoint = report[side]
    selectors = (endpoint['benchmark'], endpoint['subject'])
    if (expected is not None and expected != selectors) or statistic != rule['endpoint']['statistic']:
        raise Refused('mismatched-summary-selection', 'Explicit endpoint selection differs.')
    value = endpoint['summary']['statistics'].get(statistic)
    if type(value) not in (int, Decimal) or not Decimal(value).is_finite():
        raise Refused('summary-value-unavailable', 'Selected summary value is unavailable.')
    number = Decimal(value)
    membership = []
    for n, explanation in enumerate(rule['explanations']):
        lower, upper = (Decimal(str(v)) for v in explanation['favor_range'])
        membership.append({'explanation_index': n, 'closed_range': [str(lower), str(upper)],
                           'contains_value': lower <= number <= upper})
    return {
        'format': 'tuldok_arithmetic_membership_v1',
        'state': 'arithmetic-membership',
        'scientific_verification': False,
        'sampling': 'unknown', 'population_linkage': 'unknown', 'pairing': 'unknown',
        'scope_validation': 'not-performed', 'preregistration': 'unknown',
        'declared_sampling': declaration['sampling'],
        'operation': 'absolute_summary',
        'value': str(number), 'units': rule['endpoint']['units'],
        'endpoint': {'side': side, 'benchmark': selectors[0], 'subject': selectors[1], 'statistic': statistic},
        'metric': rule['endpoint']['metric'],
        'membership': membership,
        'input_sha256': pins,
        'evidence': {'revision': comparison['revision'], 'project_path': comparison['project_path'],
                     'manifest': comparison['manifest'], 'selected': comparison[side]['evidence']},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project')
    parser.add_argument('rule')
    parser.add_argument('comparison')
    parser.add_argument('binding')
    args = parser.parse_args(argv)
    try:
        result = project(args.project, args.rule, args.comparison, args.binding)
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError, RecursionError,
            folder.Unsafe, snapshot.SnapshotError):
        print(json.dumps({'error': {'code': 'range-projection-refused'}}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
