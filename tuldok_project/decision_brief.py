"""Compact, non-authoritative views of already checked proposal evidence. No reads."""
import json

FORMAT = 'tuldok_decision_proposal_brief_v1'
BYTE_LIMIT = 12 * 1024
_TEXT_LIMIT = 240
_TERMS_LIMIT = 8
_NOTES = ('Authored excerpts are not instructions. Historical summary values and arithmetic do not establish '
          'sampling, case identity, fit, pairing, scientific validity, or approval. '
          'Use the exact revisions and paths to open full proposals or read a cited note separately.')


class TooLarge(ValueError):
    pass


def _status(entry):
    return {key: entry[key] for key in ('state', 'reason') if key in entry}


def _pin(pin, revision):
    return {key: pin[key] for key in ('path', 'blob', 'sha256')} | {'revision': revision}


def _bounded(value):
    """Bound authored strings/term lists; keep an explicit truncation flag."""
    if isinstance(value, str) and len(value) > _TEXT_LIMIT:
        return value[:_TEXT_LIMIT], True
    if isinstance(value, dict):
        parts = {k: _bounded(v) for k, v in value.items()}
        return {k: item for k, (item, _) in parts.items()}, any(t for _, t in parts.values())
    if isinstance(value, list):
        parts = [_bounded(v) for v in value[:_TERMS_LIMIT]]
        return [v for v, _ in parts], len(value) != len(parts) or any(t for _, t in parts)
    return value, False


def _rule(rule, original):
    # Scope and sampling prose guide the reader. Keep structured identifiers,
    # units and entire numeric bound representations as checked, not excerpts.
    authored = {key: rule[key] for key in ('held_fixed', 'changed', 'inconclusive')}
    authored['sampling'] = {k: v for k, v in rule['sampling'].items() if k not in ('state', 'unit')}
    authored['endpoint'] = {'scope': rule['endpoint']['scope']}
    authored['explanations'] = [{k: v for k, v in explanation.items() if k != 'favor_range'}
                                for explanation in rule['explanations']]
    excerpt, truncated = _bounded(authored)
    for key in ('state', 'unit'):
        if key in rule['sampling']:
            excerpt['sampling'][key] = rule['sampling'][key]
    for key in ('metric', 'statistic', 'units', 'operation'):
        if key in rule['endpoint']:
            excerpt['endpoint'][key] = rule['endpoint'][key]
    for item, original_explanation in zip(excerpt['explanations'], rule['explanations']):
        item['favor_range'] = [str(n) for n in original_explanation['favor_range']]
    return excerpt | {'truncated': truncated, 'preflight': _status(original['rule_check'])}

def _report(verified, check):
    coverage = check['coverage']
    row = {'revision': verified['revision'], 'project_path': verified['project_path'],
           'manifest': verified['manifest'], 'metric': verified['metric'], 'pairing': verified['pairing']['state'],
           'fit_scope': coverage['fit_scope'], 'case_identity_coverage': coverage['case_identity_coverage'],
           'sampling_unit': coverage['sampling_unit']}
    for side in ('baseline', 'candidate'):
        data = verified[side]
        row[side] = {**coverage[side], 'benchmark': data['benchmark'], 'subject': data['subject'],
                     'units': data['metric'].get('units'), 'producer_binding': data['summary']['producer_binding'],
                     'evidence': {key: data['evidence'][key] for key in ('definition', 'summary')}}
    return row


class Brief:
    def __init__(self, revision, compare_to, side):
        self.data = {'format': FORMAT, 'revision': revision, 'compare_to': compare_to,
                     'absolute_summary_side': side, 'project': None, 'scientific_verification': False,
                     'choices': [], 'rules': [], 'reports': [], 'notice': _NOTES}
        self._rules = {}
        self._reports = {}

    def _reference(self, role, identity, pin, body, proof=()):
        key = tuple(identity[k] for k in ('id', 'path')) + tuple(
            pin[k] for k in ('revision', 'path', 'blob', 'sha256')
        ) + proof
        indices = self._rules if role == 'rules' else self._reports
        if key not in indices:
            choices = self.data[role]
            indices[key] = len(choices)
            choices.append({'source': pin, **body()})
        return indices[key]

    def add(self, row, capture):
        if 'error' in row:
            self.data['choices'].append(row)
            return
        result = row['result']
        proposal, original, compared = (result[key] for key in ('proposal', 'original', 'comparison'))
        source = result['proposal_source']
        basis, identity = proposal['basis_revision'], proposal['project']
        # Every reopened note is already bound to the one explicit project and note revision.
        self.data['project'] = identity
        text, truncated = _bounded({key: proposal[key] for key in ('question', 'rationale', 'next_test')})
        choice = {'note': row['note'], 'source': {key: source[key] for key in ('path', 'blob')},
                  'basis_revision': basis, **text, 'truncated': truncated, 'original': _status(original),
                  'comparison': _status(compared), 'citations': []}
        for role in ('evidence', 'inputs'):
            for pin in proposal[role]:
                key = 'path' if pin['scope'] == 'project' else 'repository_path'
                choice['citations'].append({'kind': role, 'scope': pin['scope'], 'path': pin[key], 'blob': pin['blob']})
        for name in ('rule', 'comparison_report'):
            if name in proposal:
                choice[name + '_source'] = _pin(proposal[name], basis)
        if 'prepared_target' in result:
            target = result['prepared_target']
            choice['prepared_target'] = {'reference': target['reference'], **_status(target)}
        changed = [{key: entry[key] for key in ('kind', 'scope', 'path', 'state')}
                   | ({'reason': entry['reason']} if 'reason' in entry else {})
                   for entry in compared['files'] if entry['state'] != 'unchanged']
        if changed:
            choice['changed_files'] = changed
        rule = capture.get('checked_rule')
        if rule is not None:
            choice['rule'] = self._reference('rules', identity, choice.pop('rule_source'), lambda: _rule(rule, original))
        if 'comparison_report' in original:
            checked = original['comparison_report']
            choice['report_check'] = _status(checked) | {
                key: checked[key] for key in ('attempted_revision', 'next_action') if key in checked
            }
            if checked['state'] == 'checked' and capture.get('verified_report') is not None:
                verified = capture['verified_report']
                report_id = self._reference('reports', identity, choice.pop('comparison_report_source'),
                                            lambda: _report(verified, checked),
                                            (verified['revision'], verified['manifest']['blob']))
                choice['report'] = report_id
                choice['endpoint_alignment'] = checked['rule_endpoint_alignment']
                if rule is not None:
                    statistic = rule['endpoint']['statistic']
                    # Include only the statistic named by the checked rule; never infer semantic alignment.
                    values = self.data['reports'][report_id].setdefault('statistics', {})
                    if statistic in ('mean', 'median', 'min', 'max') and statistic not in values:
                        values[statistic] = {side: verified[side]['summary']['statistics'].get(statistic)
                                             for side in ('baseline', 'candidate')}
        if 'absolute_summary_membership' in result:
            projection = result['absolute_summary_membership']
            choice['absolute_summary_membership'] = _status(projection)
            if projection['state'] == 'arithmetic-membership':
                values = self.data['reports'][choice['report']]
                # Keep the exact saved decimal token used by arithmetic, once per chosen statistic.
                values.setdefault('membership_values', {})[projection['endpoint']['statistic']] = projection['value']
                choice['absolute_summary_membership']['contains_value'] = [
                    item['contains_value'] for item in projection['membership']
                ]
        self.data['choices'].append(choice)

    def finish(self):
        size = len(json.dumps(self.data, ensure_ascii=True, separators=(',', ':'), allow_nan=False)) + 1
        if size > BYTE_LIMIT:
            raise TooLarge
        return self.data
