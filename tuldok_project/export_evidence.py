"""Describe receipts in a reviewed Git tree. Never open a project, product or working copy file."""
import json
import os
import re

from . import case_notes, decision_proposal, documents, folder, operations, receipt_review, replay, saved_comparison, snapshot
from .errors import ProjectError

MAX_BYTES = 32 * 1024 * 1024
MAX_FILES = 4096


def display(path):
    """Keep file names on one line, including paths with undecodable bytes."""
    return path if path.isprintable() and path == path.strip() else json.dumps(path)


def _parse(project_id, raw):
    markers = (replay.FENCE, *case_notes.DECISION_FENCES)
    if not (raw.lstrip().startswith(b'{') and b'tuldok_replay_v1' in raw) and not any(
            marker.encode() in raw for marker in markers):
        return None
    return receipt_review.read(project_id, raw)



def _saved_metadata(document, raw, prefix):
    """Identify only strict objects naming this exact project; read citation selectors, not results."""
    if (document.get('format') != saved_comparison.REPORT_FORMAT
            or document.get('project_path') != (prefix or '.')):
        return None
    try:
        _, selected = saved_comparison.review_metadata(raw)
        if not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', selected['revision']):
            raise ValueError
    except (KeyError, TypeError, ValueError, RecursionError, snapshot.SnapshotError):
        return False
    return selected


def _candidates(inventory, notes):
    """Prioritize managed notes. Count each potential report against both response bounds."""
    candidates = {}
    total = 0
    skipped = set()
    for path in sorted(inventory, key=lambda p: (not p.startswith(notes), p.count('/'), p)):
        mode, blob, size = inventory[path]
        if mode not in (b'100644', b'100755') or not path.lower().endswith(('.json', '.md')):
            continue
        if size > (folder.DEFINITION_LIMIT if path.lower().endswith('.json') else operations.RECEIPT_LIMIT):
            continue
        if total + size > MAX_BYTES or len(candidates) >= MAX_FILES:
            skipped.add(path)
            continue
        candidates[path] = (blob, size)
        total += size
    return candidates, skipped


def _proposal_basis(document, raw, project_id, prefix):
    if (document.get('format') != decision_proposal.FORMAT
            or document.get('project') != {'id': project_id, 'path': prefix or '.'}
            or len(raw) > decision_proposal.NOTE_LIMIT):
        return None
    try:
        proposal = decision_proposal._decode(raw)
    except decision_proposal.Refused:
        return None
    return dict(revision=proposal['basis_revision'], linked_comparison='comparison_report' in proposal)


def review(top, project_id, inventory, prefix, code_root, warnings, *, saved_reports=None, proposal_bases=None):
    """Read each distinct candidate blob once and resolve every follow-up against that same revision."""
    notes = os.path.join(prefix, folder.NOTES, '')
    candidates, skipped = _candidates(inventory, notes)

    def proposal_path(path):
        return path.startswith(notes) and path.endswith('.json')

    note_blobs = {blob for path, (blob, size) in candidates.items()
                  if proposal_bases is not None and proposal_path(path) and size <= decision_proposal.NOTE_LIMIT}
    incomplete = bool(skipped)
    if skipped:
        warnings.append(f'Comparison search incomplete. {len(skipped)} candidate files exceed the review budget.')
    parsed = {}
    saved, proposals = {}, {}
    for blob, raw in snapshot.read_blobs(top, dict(candidates.values())):
        try:
            parsed[blob] = _parse(project_id, raw) if len(raw) <= operations.RECEIPT_LIMIT else None
        except ProjectError:
            parsed[blob] = False
        if saved_reports is not None or blob in note_blobs:
            try:
                document = documents.decode(raw)
            except (ValueError, RecursionError):
                continue
            if saved_reports is not None:
                saved[blob] = _saved_metadata(document, raw, prefix)
            if blob in note_blobs:
                proposals[blob] = _proposal_basis(document, raw, project_id, prefix)

    comparisons = []
    historical_local_inputs = False
    for path, (blob, _) in candidates.items():
        if proposal_bases is not None and proposal_path(path) and (basis := proposals.get(blob)) is not None:
            proposal_bases.append(dict(path=path, **basis))
        if saved_reports is not None and (metadata := saved.get(blob)) is not None:
            if metadata is False:
                incomplete = True
                warnings.append(f'Check {display(path)}. Could not read saved comparison citation metadata '
                                'for this project; report and values remain unchecked.')
            else:
                saved_reports.append(dict(path=path, revision=metadata['revision']))
        record = parsed[blob]
        if record is False:
            incomplete = True
            warnings.append(f'Check {display(path)}. Could not read a complete replay receipt for this project.')
        if not record:
            continue
        for name, kind in record.prerequisites.items():
            if kind == 'author':
                warnings.append(f'{display(path)} needs local input {name}. Tuldok has no digest for this author '
                                'requirement. Check the project instructions and supply it separately.')
            elif kind in ('file', 'tree', 'multiple'):
                historical_local_inputs = True
        for ref in record.studies:
            target = os.path.join(prefix, 'notes', ref['note'])
            try:
                if target not in candidates or not (other := parsed[candidates[target][0]]):
                    raise ProjectError('Restore the cited study in the export.', 'not-found')
                case_notes.study_reference(other.study, ref)
            except ProjectError as exc:
                warnings.append(f'Check study {display(target)} in {display(path)}. {exc}')
                incomplete = True
        for number, link in record.links.items():
            target = os.path.normpath(os.path.join(code_root, link['path']))
            try:
                if target in skipped:
                    raise ProjectError('The linked file exceeds the review budget.', 'blocked')
                if target not in candidates:
                    raise ProjectError('Restore the cited receipt in Git before checking this report.', 'not-found')
                other = parsed[candidates[target][0]]
                if not other:
                    raise ProjectError('Check the linked receipt for this project.', 'invalid')
                case_notes.require_validation_receipt(other.saved)
                case_notes.require_digest(other.digest, link['sha256'])
            except ProjectError as exc:
                warnings.append(f'Check follow-up {number} in {display(path)}. {exc}')
                incomplete = True
        comparisons.append(dict(path=path, **receipt_review.describe(record.saved, record.digest)))
    if historical_local_inputs:
        warnings.append('Committed replay receipts record local file or directory prerequisites. This preview did not '
                        'check those historical requirements; review the receipts before replay.')
    return comparisons, incomplete


def lines(comparisons, incomplete):
    if not comparisons and not incomplete:
        return ['No replay receipt found in the committed .json and .md files. If a recipient needs a Tuldok '
                'comparison, commit its receipt or handoff. Standalone instructions can still travel.']
    heading = 'Replay receipts · search incomplete' if incomplete else 'Replay receipts in Git'
    text = [heading + ' · citations only, outputs unchecked',
            'Use these producer IDs when checking the receipt. Prose may describe earlier trials.']
    for item in comparisons:
        text.append('\n'.join([display(item['path']), *receipt_review.lines(item)]))
    return text
