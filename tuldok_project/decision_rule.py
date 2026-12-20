"""Optional read-only declaration checks for a proposed next test; not scientific assessment."""
import argparse
import hashlib
from decimal import Decimal, InvalidOperation
import json
import sys

from . import documents, folder, group_membership, saved_comparison, snapshot

FORMAT = 'tuldok_next_test_v1'
LIMIT = 64 * 1024
TEXT_LIMIT = 2000
OPERATIONS = {'unknown', 'absolute_summary', 'candidate_minus_baseline'}
STATISTICS = {'mean', 'median', 'p95', 'min', 'max', 'count', 'proportion', 'other'}


def comparison_endpoint_alignment(endpoint, comparison, *, missing_unknown=True):
    """Compare literal declarations, not scope, statistical methods or scientific relevance."""
    def match(expected, actual):
        if missing_unknown and (not isinstance(actual, str) or not actual.strip()):
            return 'unknown'
        return 'matches' if expected == actual else 'differs'

    fields = {'metric': match(endpoint.get('metric'), comparison['metric'])}
    for role in ('baseline', 'candidate'):
        fields[f'{role}_units'] = match(endpoint.get('units'), comparison[role]['metric'].get('units'))
    states = fields.values()
    return {'state': ('differs' if 'differs' in states else 'unknown' if 'unknown' in states else 'matches'),
            'scope': 'literal-metric-id-and-units', **fields}


def preflight(rule, *, comparison=None):
    """Check declarations, not their truth, adequacy, power, or scientific merit."""
    issues = []

    def issue(path, kind):
        issues.append({'field': path, 'kind': kind})

    def obj(value, path, fields):
        if not isinstance(value, dict):
            issue(path, 'missing')
            return {}
        if set(value) - fields:
            issue(path, 'unsupported-fields')
        return value

    def text(value, path):
        if not isinstance(value, str) or not value.strip():
            issue(path, 'missing')
        elif len(value) > TEXT_LIMIT:
            issue(path, 'too-long')

    def terms(value, path):
        if not isinstance(value, list) or not 1 <= len(value) <= 32:
            issue(path, 'missing')
            return
        for n, item in enumerate(value):
            text(item, f'{path}/{n}')

    def interval(value, path):
        if not isinstance(value, list) or len(value) != 2:
            issue(path, 'missing')
            return None
        if any(type(v) not in (int, float, Decimal) for v in value):
            issue(path, 'invalid-range')
            return None
        try:
            numbers = tuple(Decimal(str(v)) for v in value)
            if not all(v.is_finite() for v in numbers) or numbers[0] > numbers[1]:
                raise ValueError
        except (ValueError, ArithmeticError):
            issue(path, 'invalid-range')
            return None
        return numbers

    r = obj(rule, '', {'format', 'question', 'sampling', 'endpoint', 'explanations',
                      'inconclusive', 'held_fixed', 'changed'})
    if r.get('format') != FORMAT:
        issue('/format', 'unsupported-format')
    text(r.get('question'), '/question')
    sampling = obj(r.get('sampling'), '/sampling', {'state', 'population', 'unit', 'basis', 'reason'})
    state = sampling.get('state')
    if state == 'declared':
        for field in ('population', 'unit', 'basis'):
            text(sampling.get(field), '/sampling/' + field)
        if 'reason' in sampling:
            issue('/sampling/reason', 'conflicting')
    elif state == 'unknown':
        text(sampling.get('reason'), '/sampling/reason')
        if any(k in sampling for k in ('population', 'unit', 'basis')):
            issue('/sampling', 'conflicting')
    else:
        issue('/sampling/state', 'missing')
    endpoint = obj(r.get('endpoint'), '/endpoint', {'metric', 'statistic', 'units', 'scope', 'operation'})
    for field in ('metric', 'units', 'scope'):
        text(endpoint.get(field), '/endpoint/' + field)
    if not isinstance(endpoint.get('statistic'), str) or endpoint['statistic'] not in STATISTICS:
        issue('/endpoint/statistic', 'missing')
    # Legacy declaration-only rules remain valid; arithmetic consumers must require
    # an explicit supported operation instead of interpreting scope prose.
    if 'operation' in endpoint and (not isinstance(endpoint['operation'], str)
                                    or endpoint['operation'] not in OPERATIONS):
        issue('/endpoint/operation', 'unsupported-operation')
    terms(r.get('held_fixed'), '/held_fixed')
    terms(r.get('changed'), '/changed')
    if isinstance(r.get('held_fixed'), list) and isinstance(r.get('changed'), list):
        # Exact duplicate declarations contradict each other; do not infer semantic equivalence.
        fixed = {s.strip() for s in r['held_fixed'] if isinstance(s, str)}
        changed = {s.strip() for s in r['changed'] if isinstance(s, str)}
        if fixed & changed:
            issue('/changed', 'conflicting')
    explanations = r.get('explanations')
    ranges = []
    labels = []
    if not isinstance(explanations, list) or len(explanations) != 2:
        issue('/explanations', 'missing')
    else:
        for n, item in enumerate(explanations):
            path = f'/explanations/{n}'
            item = obj(item, path, {'explanation', 'prediction', 'favor_range'})
            for field in ('explanation', 'prediction'):
                text(item.get(field), path + '/' + field)
            labels.append(item.get('prediction'))
            ranges.append(interval(item.get('favor_range'), path + '/favor_range'))
        if all(isinstance(v, str) for v in labels) and labels[0].strip() == labels[1].strip():
            issue('/explanations', 'conflicting')
        if all(ranges) and max(v[0] for v in ranges) <= min(v[1] for v in ranges):
            issue('/explanations', 'overlapping-favor-ranges')
    text(r.get('inconclusive'), '/inconclusive')
    evidence = None
    if comparison is not None:
        # A verified comparison describes saved results, not the proposed experiment's validity.
        if comparison_endpoint_alignment(endpoint, comparison, missing_unknown=False)['state'] == 'differs':
            issue('/endpoint', 'comparison-mismatch')
        evidence = {k: comparison[k] for k in ('revision', 'project_path', 'manifest')}
        evidence.update({side: comparison[side]['evidence'] for side in ('baseline', 'candidate')})
    conflicts = any(i['kind'] not in {'missing'} for i in issues)
    return {'format': 'tuldok_next_test_check_v1',
            'state': 'conflicting' if conflicts else 'missing' if issues else 'declared',
            'scientific_verification': False,
            'sampling': 'unknown' if state == 'unknown' else 'declared' if state == 'declared' else 'missing',
            'issues': issues, 'comparison_evidence': evidence}


def read(directory, path, *, comparison_path=None, membership=None, csv_membership=None):
    """Read a rule and any explicitly selected saved comparison and group evidence."""
    raw = folder.read(None, path, LIMIT)
    documents.decode(raw)  # Existing strict UTF-8, finite numeric and duplicate-key validation.
    # Preserve numeric distinctions smaller than binary-float precision for range checks.
    try:
        rule = json.loads(raw, parse_float=Decimal)
    except InvalidOperation as error:
        raise ValueError('Next-test number exceeds decimal representation limits.') from error
    comparison = (saved_comparison.check_review(directory, comparison_path)
                  if comparison_path is not None else None)
    result = preflight(rule, comparison=comparison)
    result["rule_sha256"] = hashlib.sha256(raw).hexdigest()
    selection = membership if csv_membership is None else csv_membership
    if membership is not None and csv_membership is not None:
        raise group_membership.Refused('explicit-selection-required')
    if selection is not None and result['state'] == 'declared':
        size = 3 if csv_membership is None else 5
        if not isinstance(selection, (tuple, list)) or len(selection) != size:
            raise group_membership.Refused('explicit-selection-required')
        if result['sampling'] != 'declared':
            raise group_membership.Refused('declared-unit-required')
        result['group_membership'] = group_membership.inspect(
            directory, *selection[:3], unit=rule['sampling']['unit'], comparison=comparison,
            csv_source=selection[3:] if csv_membership is not None else None)
        if result['group_membership']['state'] == 'overlap':
            result['state'] = 'conflicting'
            result['issues'].append({'field': '/sampling', 'kind': 'group-overlap'})
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', help='project folder for optional comparison or group checks')
    parser.add_argument('rule', help='regular UTF-8 next-test JSON file')
    parser.add_argument('--comparison', help='optional saved comparison to recheck, never a path read from the rule')
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument('--group-membership', nargs=3, metavar=('REVISION', 'CALIBRATION', 'EVALUATION'),
                        help='check exact group IDs in two project-relative regular manifests at a full Git commit')
    inputs.add_argument('--group-csv', nargs=5, metavar=('REVISION', 'CALIBRATION', 'EVALUATION', 'COLUMN', 'NAMESPACE'),
                        help='check one exact group column in two pinned code-root CSVs without sidecars')
    args = parser.parse_args(argv)
    try:
        result = read(args.project, args.rule, comparison_path=args.comparison, membership=args.group_membership,
                      csv_membership=args.group_csv)
    except group_membership.Refused as error:
        print(json.dumps({'error': {'code': 'group-membership-refused', 'reason': error.reason}}))
        return 1
    except (ValueError, OSError, RecursionError, folder.Unsafe, snapshot.SnapshotError):
        print(json.dumps({'error': {'code': 'next-test-refused'}}))
        return 1
    # Membership includes Git paths; keep its JSON usable with restrictive stdout encodings.
    group_selected = args.group_membership is not None or args.group_csv is not None
    print(json.dumps(result, ensure_ascii=group_selected, indent=2, allow_nan=False))
    return 0 if result['state'] == 'declared' else 1


if __name__ == '__main__':
    sys.exit(main())
