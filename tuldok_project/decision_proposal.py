"""An authored decision proposal in Git, not an approval or a finding.

Preview never saves. Reopen reads only explicitly selected committed files;
working edits, unrelated notes, local profiles and runs are outside the view.
"""
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re

from . import decision_rule, documents, folder, group_membership, range_projection, saved_comparison, snapshot

FORMAT = 'tuldok_decision_proposal_v1'
CHECK_FORMAT = 'tuldok_decision_proposal_check_v1'
NOTE_LIMIT = 64 * 1024
SOURCE_LIMIT = 1024 * 1024
MAX_SELECTIONS = 8
MAX_BATCH_NOTES = 4
_TEXT_LIMIT = 2000
_COMMIT = re.compile(r'(?:[a-f0-9]{40}|[a-f0-9]{64})')
_SHA256 = re.compile(r'[a-f0-9]{64}')
_PROJECT_ID = re.compile(r'[a-f0-9]{32}')
_FIELDS = {'format', 'project', 'basis_revision', 'question', 'rationale', 'next_test', 'rule', 'evidence', 'inputs'}
_OPTIONAL_FIELDS = {'target', 'comparison_report'}
_PIN_FIELDS = {'scope', 'path', 'repository_path', 'blob', 'sha256'}
_UNAVAILABLE = {'unknown-commit', 'not-in-git', 'git-failed', 'local-git-read-failed'}
_NOTICE = ('Checks committed file identities and a rule declaration, not evaluator consumption, '
           'exposure, scientific validity, execution authority or approval. '
           'Working edits and unselected files are outside this check.')


class Refused(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class _ReportHistoryUnavailable(Refused):
    def __init__(self, attempted_revision):
        super().__init__('unknown-commit')
        self.attempted_revision = attempted_revision


def _is(value, pattern):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _shape(value, fields):
    return isinstance(value, dict) and set(value) == fields


def _text(value):
    if (not isinstance(value, str) or not value.strip() or len(value) > _TEXT_LIMIT
            or any(not c.isprintable() and c not in '\t\n' for c in value)):
        raise Refused('invalid-authored-text')
    return value


def _path(value):
    if (not isinstance(value, str) or len(value) > 512 or '\\' in value
            or not group_membership._printable_path(value)):
        raise Refused('invalid-path')
    return value


def _selection(value, *, pinned=False):
    if (not _shape(value, _PIN_FIELDS if pinned else {'scope', 'path'})
            or value['scope'] not in ('project', 'code')):
        raise Refused('invalid-selection')
    _path(value['path'])
    if pinned:
        _path(value['repository_path'])
        if not _is(value['blob'], _COMMIT) or not _is(value['sha256'], _SHA256):
            raise Refused('invalid-pin')
    return value


def _selections(value, *, pinned=False):
    if not isinstance(value, (tuple, list)) or not 1 <= len(value) <= MAX_SELECTIONS:
        raise Refused('selection-count')
    found = [_selection(item, pinned=pinned) for item in value]
    if len({(item['scope'], item['path']) for item in found}) != len(found):
        raise Refused('duplicate-selection')
    return found


def _revision(directory, commit, expected_project=None):
    if not _is(commit, _COMMIT):
        raise Refused('invalid-revision')
    try:
        project = snapshot.ProjectDocuments(directory, commit=commit)
        if project.prefix:
            _path(project.prefix)
        snapshot.require_commit(project.top, commit)
        if snapshot._git(project.top, 'verify the proposal revision', 'cat-file', '-t', commit).strip() != b'commit':
            raise Refused('commit-required')
        resolved = snapshot._git(project.top, 'resolve the exact proposal revision', 'rev-parse', '--verify',
                                 '--end-of-options', f'{commit}^{{commit}}').strip()
        if resolved != commit.encode('ascii'):
            raise Refused('invalid-revision')
        path = project._local(folder.PROJECT_FILE)
        manifest = _file(project, path, folder.PROJECT_LIMIT)
        if manifest is None:
            raise Refused('missing-project')
        document = saved_comparison._document(manifest[1], 'project', folder.PROJECT_FILE)
    except snapshot.SnapshotError as error:
        raise Refused(error.code) from None
    except OSError:
        raise Refused('local-git-read-failed') from None
    identity = {'id': document['id'], 'path': project.prefix or '.'}
    if expected_project is not None and identity['id'] != expected_project:
        raise Refused('project-mismatch')
    return project, document, identity, manifest


def _resolve(project, document, selection):
    path = selection['path']
    if selection['scope'] == 'project':
        return _path(project._local(path))
    try:
        _, (resolved,) = group_membership._csv_paths(project, document, (path,))
    except (group_membership.Refused, snapshot.SnapshotError) as error:
        raise Refused(getattr(error, 'reason', None) or error.code) from None
    return _path(resolved)


def _file(project, path, limit):
    try:
        return next(project.read_regular({path: limit}))
    except snapshot.SnapshotError as error:
        raise Refused(error.code) from None
    except OSError:
        raise Refused('local-git-read-failed') from None


def _pin(project, document, selection, limit):
    path = _resolve(project, document, selection)
    found = _file(project, path, limit)
    if found is None:
        raise Refused('missing-regular-file')
    blob, raw = found
    return {'scope': selection['scope'], 'path': selection['path'],
            'repository_path': path, 'blob': blob, 'sha256': hashlib.sha256(raw).hexdigest()}, raw


def _rule_check(raw):
    try:
        documents.decode(raw)  # strict UTF-8, finite numbers, no duplicate keys
        rule = json.loads(raw, parse_float=Decimal)
        result = decision_rule.preflight(rule)
    except (ValueError, RecursionError, InvalidOperation):
        raise Refused('invalid-rule') from None
    if result['state'] != 'declared':
        raise Refused('invalid-rule')
    return result, rule


def _target_selection(reference):
    parsed = documents.parse_reference(reference)
    if not parsed or parsed[0] != 'steps':
        raise Refused('invalid-target-reference')
    return {'scope': 'project', 'path': f'{reference}.json'}


def _target_definition(raw, path):
    try:
        definition = saved_comparison._document(raw, 'step', path)
    except snapshot.SnapshotError:
        raise Refused('invalid-target-definition') from None
    # Archived historical declarations cannot prepare a next experiment.
    if not definition.get('run', {}).get('command') or (definition.get('earlier_work') or {}).get('rebuild') == 'no':
        raise Refused('invalid-target-definition')


class _ReopenProofs:
    """Successful immutable Git proofs for one directory and batch only."""

    def __init__(self, directory):
        self.directory = directory
        self.revisions = {}
        self.reports = {}

    def revision(self, commit, expected_project):
        if not _is(commit, _COMMIT):
            raise Refused('invalid-revision')
        if commit not in self.revisions:
            self.revisions[commit] = _revision(self.directory, commit, expected_project)
        proof = self.revisions[commit]
        if expected_project is not None and proof[2]['id'] != expected_project:
            raise Refused('project-mismatch')
        return proof

    def report(self, historical, identity, manifest, raw):
        key = (historical.top, historical.prefix, identity['id'], historical.commit, raw)
        if key not in self.reports:
            self.reports[key] = saved_comparison.check_review_bytes(
                self.directory, raw, include_coverage=True, _historical=(historical, manifest))
        return self.reports[key]


def _report_check(directory, raw, pin, identity, *, rule=None, proofs=None, absolute_summary=None, capture=None):
    # Inspect selectors only to enforce project custody before the existing
    # report verifier reads benchmarks, summaries or recipes from history.
    try:
        report, selection = saved_comparison.review_metadata(raw)
    except (KeyError, TypeError, ValueError, RecursionError):
        raise Refused('invalid-comparison-report') from None
    if report.get('project_path') != identity['path']:
        raise Refused('comparison-project-mismatch')
    revision = selection['revision']
    try:
        historical, _, historical_identity, manifest = (
            _revision(directory, revision, identity['id']) if proofs is None else proofs.revision(revision, identity['id']))
    except Refused as error:
        if error.code == 'project-mismatch':
            raise Refused('comparison-project-mismatch') from None
        # Derived only from the selected report snapshot, after removing generic
        # paths and checking its project path. A locator is not provenance of an
        # unavailable object; the actual historical manifest is not yet checked.
        blob = report.get('manifest')
        if (error.code == 'unknown-commit' and _is(revision, _COMMIT) and isinstance(blob, dict)
                and set(blob) == {'path', 'blob'} and blob['path'] == folder.PROJECT_FILE
                and _is(blob['blob'], _COMMIT) and len(revision) == len(pin['blob']) == len(blob['blob'])):
            raise _ReportHistoryUnavailable(revision) from None
        raise
    if historical_identity != identity:
        raise Refused('comparison-project-mismatch')
    if report.get('manifest') != {'path': folder.PROJECT_FILE, 'blob': manifest[0]}:
        raise Refused('comparison-provenance-mismatch')
    try:
        verified, coverage = (
            saved_comparison.check_review_bytes(directory, raw, include_coverage=True,
                                                _historical=(historical, manifest))
            if proofs is None else proofs.report(historical, identity, manifest, raw))
    except snapshot.SnapshotError as error:
        raise Refused(error.code) from None
    result = {'state': 'checked', 'revision': revision, 'project_path': identity['path'],
              'manifest_blob': manifest[0], 'report_blob': pin['blob'],
              'coverage': coverage if proofs is None else deepcopy(coverage)}
    if rule is not None:
        result['rule_endpoint_alignment'] = decision_rule.comparison_endpoint_alignment(rule['endpoint'], verified)
    projection = None
    if absolute_summary is not None:
        side, rule_pin = absolute_summary
        try:
            projection = range_projection.checked_membership(
                rule, raw, verified, side=side, statistic=rule['endpoint']['statistic'],
                pins={'rule': rule_pin['sha256'], 'comparison': pin['sha256']},
            )
        except range_projection.Refused as error:
            projection = _unprojected(side, error.code,
                                      unavailable=error.code == 'summary-value-unavailable')
    if capture is not None:
        capture['verified_report'] = verified
    return result, (deepcopy(projection) if proofs is not None else projection)


def preview(directory, *, revision, question, rationale, next_test, rule, evidence, inputs, target=None,
            comparison_report=None):
    """Construct bounded note content from one explicit Git revision; do not save."""
    question, rationale, next_test = map(_text, (question, rationale, next_test))
    rule = {'scope': 'project', 'path': _path(rule)}
    evidence, inputs = _selections(evidence), _selections(inputs)
    target_selection = _target_selection(target) if target is not None else None
    project, document, identity, _ = _revision(directory, revision)
    rule_pin, raw = _pin(project, document, rule, decision_rule.LIMIT)
    _rule_check(raw)
    proposal = {'format': FORMAT, 'project': identity, 'basis_revision': revision,
                'question': question, 'rationale': rationale, 'next_test': next_test, 'rule': rule_pin,
                'evidence': [_pin(project, document, item, SOURCE_LIMIT)[0] for item in evidence],
                'inputs': [_pin(project, document, item, SOURCE_LIMIT)[0] for item in inputs]}
    if target_selection is not None:
        definition, raw = _pin(project, document, target_selection, folder.DEFINITION_LIMIT)
        _target_definition(raw, definition['path'])
        proposal['target'] = {'reference': target, 'definition': definition}
    if comparison_report is not None:
        selection = {'scope': 'project', 'path': _path(comparison_report)}
        pin, raw = _pin(project, document, selection, SOURCE_LIMIT)
        _report_check(directory, raw, pin, identity)
        proposal['comparison_report'] = pin
    # The normal ASCII JSON CLI preview must be saveable under the reopen cap.
    if len(json.dumps(proposal, ensure_ascii=True, indent=2, allow_nan=False)) + 1 > NOTE_LIMIT:
        raise Refused('proposal-too-large')
    return proposal


def _decode(raw):
    try:
        note = documents.decode(raw)
    except (ValueError, RecursionError):
        raise Refused('invalid-proposal') from None
    fields = _FIELDS | (_OPTIONAL_FIELDS & note.keys())
    if (not _shape(note, fields) or note['format'] != FORMAT
            or not _shape(note['project'], {'id', 'path'}) or not _is(note['project']['id'], _PROJECT_ID)
            or not _is(note['basis_revision'], _COMMIT)):
        raise Refused('invalid-proposal')
    if note['project']['path'] != '.':
        _path(note['project']['path'])
    for word in ('question', 'rationale', 'next_test'):
        _text(note[word])
    if _selection(note['rule'], pinned=True)['scope'] != 'project':
        raise Refused('invalid-rule')
    for role in ('evidence', 'inputs'):
        _selections(note[role], pinned=True)
    if 'target' in note:
        target = note['target']
        if not _shape(target, {'reference', 'definition'}):
            raise Refused('invalid-target')
        selection = _target_selection(target['reference'])
        definition = _selection(target['definition'], pinned=True)
        if any(definition[key] != value for key, value in selection.items()):
            raise Refused('target-pin-mismatch')
    if 'comparison_report' in note and _selection(note['comparison_report'], pinned=True)['scope'] != 'project':
        raise Refused('invalid-comparison-report')
    return note


def _pins(proposal):
    selections = [('rule', proposal['rule'], decision_rule.LIMIT),
                  *(('evidence', pin, SOURCE_LIMIT) for pin in proposal['evidence']),
                  *(('input', pin, SOURCE_LIMIT) for pin in proposal['inputs'])]
    if 'target' in proposal:
        selections.append(('target', proposal['target']['definition'], folder.DEFINITION_LIMIT))
    if 'comparison_report' in proposal:
        selections.append(('comparison-report', proposal['comparison_report'], SOURCE_LIMIT))
    return selections


def _unready(error):
    return {'state': 'unavailable' if error.code in _UNAVAILABLE else 'refused', 'reason': error.code}


def _original(directory, proposal, proofs, absolute_summary_side, capture=None):
    revision = proposal['basis_revision']
    report = projection = None
    try:
        project, document, identity, _ = (
            _revision(directory, revision, proposal['project']['id']) if proofs is None
            else proofs.revision(revision, proposal['project']['id']))
        if identity != proposal['project']:
            raise Refused('project-mismatch')
        for kind, pin, limit in _pins(proposal):
            actual, raw = _pin(project, document, pin, limit)
            if pin != actual:
                raise Refused('pin-mismatch')
            if kind == 'rule':
                rule_check, rule = _rule_check(raw)
            elif kind == 'target':
                _target_definition(raw, pin['path'])
            elif kind == 'comparison-report':
                try:
                    explicit = (absolute_summary_side, proposal['rule']) if absolute_summary_side is not None else None
                    report, projection = _report_check(directory, raw, pin, identity, rule=rule, proofs=proofs,
                                                       absolute_summary=explicit, capture=capture)
                except _ReportHistoryUnavailable as error:
                    report = {**_unready(error), 'attempted_revision': error.attempted_revision,
                              'next_action': 'use-authorized-checkout-containing-revision'}
                except Refused as error:
                    report = _unready(error)
    except Refused as error:
        output = {'revision': revision, **_unready(error)}
        if 'comparison_report' in proposal:
            output['comparison_report'] = _unready(error)
        return output, None
    output = {'revision': revision, 'state': 'checked', 'rule_check': rule_check}
    if report is not None:
        output['comparison_report'] = report
    if capture is not None:
        capture['checked_rule'] = rule
    return output, projection


def _comparison(directory, revision, proposal, proofs):
    try:
        project, document, identity, _ = (
            _revision(directory, revision, proposal['project']['id']) if proofs is None
            else proofs.revision(revision, proposal['project']['id']))
        if identity != proposal['project']:
            raise Refused('project-mismatch')
    except Refused as error:
        return {'revision': revision, 'files': [], **_unready(error)}
    entries = []
    for kind, pin, _ in _pins(proposal):
        result = {'kind': kind, 'scope': pin['scope'], 'path': pin['path'],
                  'original_blob': pin['blob'], 'current_blob': None}
        try:
            path = _resolve(project, document, pin)
            found = _file(project, path, None)  # Compare identity, not current content.
        except Refused as error:
            result.update(_unready(error))
        else:
            if found is None:
                result['state'] = 'missing'
            else:
                result['current_blob'] = found[0]
                result['state'] = ('unchanged' if found[0] == pin['blob'] and path == pin['repository_path']
                                   else 'changed')
        entries.append(result)
    state = 'checked' if all(x['state'] not in ('refused', 'unavailable') for x in entries) else 'partial'
    return {'revision': revision, 'state': state, 'files': entries}


def _prepared_target(target, original, comparison):
    # Check history and exact compared commit, not whether its checkout is
    # current, has all dependencies, or may be approved or executed.
    if original['state'] != 'checked':
        reason = 'original-not-checked'
    elif 'comparison_report' in original and original['comparison_report']['state'] != 'checked':
        reason = 'comparison-report-not-checked'
    elif comparison['state'] != 'checked':
        reason = 'comparison-not-checked'
    elif any(entry['state'] != 'unchanged' for entry in comparison['files']):
        reason = 'selected-files-changed'
    else:
        reason = None
    return {'state': 'ready-for-preview' if reason is None else 'blocked', 'reason': reason,
            'reference': target['reference'], 'revision': comparison['revision'],
            'definition_blob': target['definition']['blob'],
            'definition_sha256': target['definition']['sha256']}


def reopen(directory, note, *, revision, compare_to=None, expected_project=None, absolute_summary_side=None):
    """Recheck a committed proposal and compare explicitly selected committed files.

    expected_project is for callers already bound to an authorized project. It
    is checked before reading the selected note, and all basis/current reads
    are bound to that same committed identity. An explicitly selected summary
    side optionally adds arithmetic membership, never a scientific verdict.
    """
    _absolute_summary_side(absolute_summary_side)
    return _reopen(directory, note, revision, compare_to, expected_project, None, absolute_summary_side)


def _reopen_for_plan(directory, note, *, revision, compare_to, expected_project):
    """Share exact committed proposal proofs within this plan read, never live checkout state."""
    return _reopen(directory, note, revision, compare_to, expected_project, _ReopenProofs(directory), None)


def _absolute_summary_side(side):
    if side is not None and (not isinstance(side, str) or side not in ('baseline', 'candidate')):
        raise Refused('invalid-summary-side')


def _note_path(note):
    path = _path(note)
    if not path.endswith('.json'):
        raise Refused('invalid-note-path')
    return path


def _reopen(directory, note, revision, compare_to, expected_project, proofs, absolute_summary_side, capture=None):
    note = _note_path(note)
    if compare_to is not None and not _is(compare_to, _COMMIT):
        raise Refused('invalid-revision')
    at = revision if compare_to is None else compare_to
    project, _, identity, _ = (_revision(directory, revision, expected_project) if proofs is None
                               else proofs.revision(revision, expected_project))
    path = f'{folder.NOTES}/{note}'
    found = _file(project, project._local(path), NOTE_LIMIT)
    if found is None:
        raise Refused('missing-proposal')
    blob, raw = found
    proposal = _decode(raw)
    if proposal['project'] != identity:
        raise Refused('project-mismatch')
    source = {'revision': revision, 'path': path, 'blob': blob, 'sha256': hashlib.sha256(raw).hexdigest()}
    original, projection = _original(directory, proposal, proofs, absolute_summary_side, capture)
    comparison = (_comparison(directory, at, proposal, proofs) if original['state'] == 'checked'
                  else {'revision': at, 'state': 'not-checked', 'files': []})
    result = {'format': CHECK_FORMAT, 'proposal': proposal, 'proposal_source': source, 'original': original,
              'comparison': comparison, 'scientific_verification': False, 'notice': _NOTICE}
    if 'comparison_report' in proposal:
        result['notice'] += (' An explicit saved comparison is checked against its own historical Git evidence, '
                             'not reinterpreted as current or causal.')
    if 'target' in proposal:
        result['prepared_target'] = _prepared_target(proposal['target'], original, comparison)
    if absolute_summary_side is not None:
        if projection is None:
            reason = 'no-linked-report' if 'comparison_report' not in proposal else 'historical-report-not-checked'
            projection = _unprojected(absolute_summary_side, reason)
        result['absolute_summary_membership'] = projection
    return result


def _unprojected(side, reason, *, unavailable=True):
    return {'state': 'unavailable' if unavailable else 'refused', 'reason': reason,
            'side': side, 'scientific_verification': False}


def reopen_many(directory, notes, *, revision, compare_to=None, expected_project=None, absolute_summary_side=None,
                brief=False):
    """Reopen one to four explicit notes at common immutable revisions, in order.

    Selector and note failures are isolated per row, except duplicate selections
    and an invalid shared revision, which refuse the call. Never reuse a refused
    proof or perform a normal workspace/current-state check in this Git-only read.
    An explicit brief is a bounded display of those same checked inputs only.
    """
    _absolute_summary_side(absolute_summary_side)
    if not isinstance(notes, (list, tuple)) or not 1 <= len(notes) <= MAX_BATCH_NOTES:
        raise Refused('selection-count')
    if not _is(revision, _COMMIT) or (compare_to is not None and not _is(compare_to, _COMMIT)):
        raise Refused('invalid-revision')
    selected, seen = [], set()
    for item in notes:
        try:
            note = _note_path(item)
        except Refused as error:
            selected.append((None, error.code))
        else:
            if note in seen:
                raise Refused('duplicate-selection')
            seen.add(note)
            selected.append((note, None))

    if brief:
        from .decision_brief import Brief, TooLarge
        brief_view = Brief(revision, compare_to, absolute_summary_side)
    else:
        brief_view = None
    proofs = _ReopenProofs(directory)
    rows = []
    for note, error in selected:
        row = {'note': note}
        capture = {} if brief_view is not None else None
        if error is None:
            try:
                row['result'] = _reopen(directory, note, revision, compare_to, expected_project, proofs,
                                        absolute_summary_side, capture)
            except Refused as refused:
                error = refused.code
        if error is not None:
            row['error'] = {'code': error}
        if brief_view is not None:
            brief_view.add(row, capture)
        else:
            rows.append(row)
    if brief_view is not None:
        try:
            return brief_view.finish()
        except TooLarge:
            raise Refused('brief-too-large') from None
    return rows
