"""Carry a study decision or an exploratory classification case alongside one validation receipt."""
from dataclasses import dataclass
import hashlib
import os
import re

from . import dependencies, documents, folder, local_inputs, operations, replay, schema_match, scripts, snapshot
from .errors import ProjectError

SAVED_PATH = operations.SAVED_NOTE
_FENCE = '```tuldok-case-v1'
_FOLLOWUP = '```tuldok-followup-v1'
_LINK = '```tuldok-case-link-v1'
STUDY_FENCE = '```tuldok-study-v1'
VIEW_FENCE = '```tuldok-view-v1'
INPUT_FENCE = '```tuldok-inputs-v1'
CONTROL_FENCE = '```tuldok-controls-v1'
STUDY_FENCES = (STUDY_FENCE, VIEW_FENCE, INPUT_FENCE, CONTROL_FENCE)
DECISION_FENCES = (*STUDY_FENCES, _FENCE, _FOLLOWUP, _LINK)
_DESCRIPTION = """## Validation decision

Exploratory classification by exact text. Review the reasoning, limitation
and next experiment below. The observation is the author's recorded result.
In Train, use Choose file and then Check validation. If evidence
is missing, review the project prerequisites and preview with
`tu resume PROJECT NOTE.md` before considering a validation build.
"""


def _table(refs, selection):
    columns = {key: selection[key] for key in ('key', 'truth', 'prediction', 'baseline')}
    return dict(target=refs[0], output=selection['output'], case=selection['case'],
                compare=dict(target=refs[-1], output=selection['control'], **columns))


def _observation(page):
    if page['total'] != 1 or page['rows'][0][-1] == 'unpaired':
        raise ProjectError('Choose one case ID shared by both validation outputs.', 'invalid')
    stats = page['summary']
    return dict(outcome=page['rows'][0][-1], paired=stats['matched'], unpaired=page['counts']['unpaired'],
                baseline_errors=stats['baseline_errors'], selected_errors=stats['selected_errors'])


def _checksum(parent, content):
    return dependencies.fingerprint([parent, content])


def _entry(parent, content):
    return dict(**content, checksum=_checksum(parent, content))


def _verify(parent, block):
    # Checksums bind adjacent blocks against accidental mixing. Git review establishes authorship.
    if not isinstance(block, dict):
        raise ValueError
    checksum = block.pop('checksum')
    if checksum != _checksum(parent, block):
        raise ValueError
    return checksum


def validate_study(study, final):
    if final or not schema_match.validator(operations.STUDY_NOTE).is_valid(study):
        raise ProjectError('For a validation study omit final work and supply the question, outcome, evidence, '
                           'limitation and next experiment. Check any optional view.', 'invalid')
    if view := study.get('view'):
        _check_percent(view)


def _check_percent(view):
    if not set(view.get('percent', [])).issubset(view.get('columns', [])):
        raise ProjectError('Percentage columns must be selected in the study view.', 'invalid')


def note_path(name):
    """Resolve one portable filename for both shell instructions and bounded reads."""
    if name is None:
        return SAVED_PATH
    if not documents.is_name(name) or not name.endswith('.md'):
        raise ProjectError('Use one lowercase .md filename inside notes/, such as correction.md.', 'invalid')
    return name


def study_intro(saved, study, path, prerequisites, filename):
    selector = '' if filename == SAVED_PATH else f' --note {filename}'
    content = dict(study)
    view = content.pop('view', None)
    entry = _entry(saved, content)
    lines = ['# Validation study', '', 'Author interpretation · unchecked. Review the cited work separately.',
             f'Read the summary with `tu saved-case {path}{selector} --summary`.', '',
             replay.block(STUDY_FENCE, entry)]
    if view:
        view = dict(view)
        controls = view.pop('controls', None)
        entry = _entry(entry['checksum'], view)
        lines.extend(['### Exploratory CSV view', '',
                      'Use `--view` to see local rows on a match. Omit it to check just the files.', '',
                      replay.block(VIEW_FENCE, entry)])
    if prerequisites:
        entry = _entry(entry['checksum'], dict(variables=prerequisites))
        lines.extend(['### Local prerequisites for a fresh build', '', replay.block(INPUT_FENCE, entry)])
    if view and controls:
        entry = _entry(entry['checksum'], controls)
        lines.extend(['### Controls across the full comparison', '',
                      'Check these selections against the protocol. Older readers may omit the controls.', '',
                      replay.block(CONTROL_FENCE, entry)])
    return lines


def study_blocks(saved, blocks):
    try:
        entry, = blocks.pop(STUDY_FENCE)
        views = blocks.pop(VIEW_FENCE)
        inputs = blocks.pop(INPUT_FENCE)
        controls = blocks.pop(CONTROL_FENCE)
        if not isinstance(entry, dict) or 'view' in entry or any(blocks.values()):
            raise ValueError
        checksum = _verify(saved, entry)
        if views:
            view, = views
            checksum = _verify(checksum, view)
            if 'controls' in view:
                raise ValueError
            entry['view'] = view
        if inputs:
            item, = inputs
            checksum = _verify(checksum, item)
            variables = item['variables']
            if (set(item) != {'variables'} or not isinstance(variables, dict) or not variables
                    or any(not local_inputs.valid_name(name) or kind not in local_inputs.CHECKS
                           for name, kind in variables.items())):
                raise ValueError
        if controls:
            item, = controls
            checksum = _verify(checksum, item)
            entry['view']['controls'] = item
        validate_study(entry, saved['final'])
        if views:
            replay.table_selection(saved['validation'], view)
        if inputs:
            entry['prerequisites'] = variables
            entry['input_advice'] = local_inputs.advice(variables)
    except (ValueError, TypeError, KeyError, RecursionError):
        raise ProjectError('Use one intact study decision and its original validation receipt.', 'invalid') from None
    cited = {key: dict(run=row['run'], commit=row['commit']) for key, row in saved['runs'].items()
             if key.partition('#')[0] in saved['validation']}
    return {STUDY_FENCE: dict(**entry, checksum=checksum, validation=saved['validation'],
                              state='unchecked', cited_runs=cited)}


def inspect_study(project, saved, study, *, view, offset=0, connect=None, from_plans=()):
    if view and not study.get('view'):
        raise ProjectError('Choose a study with a saved CSV view or omit --view.', 'invalid')
    table = dict(study['view'], offset=offset) if view else None
    result, inspection = replay.inspect_comparison(project, saved, False, study=study, table=table,
                                                   connect=connect, from_plans=from_plans)
    if result['state'] == 'needs-build':
        result['pending_producers'] = replay.pending_producers(inspection, saved)
    return dict(**result, studies=_study_views(result, inspection), runs=saved['runs'])


def read_saved(directory, note, *, required=False):
    return folder.read_note(directory, note_path(note), optional=note is None and not required)


def saved_record(project_id, *, path, text, project=None, expected=None, followup=None, view=False, offset=0,
                 history=False, from_plans=None, against_plans=None, summary_hint=False, study_required=False):
    saved, blocks = replay.read_handoff(project_id, text, _FENCE, _FOLLOWUP, _LINK)
    if study := blocks.get(STUDY_FENCE):
        if followup is not None:
            raise ProjectError('Check the study without a numbered case follow-up.', 'invalid')
        if project is not None:
            _require_decision(study, expected)
            if history:
                return dict(path=path, decision=None, validation=saved['validation'],
                            history=replay.study_history(project, saved))
            if against_plans is not None:
                pair, inspection = replay.compare_selections(project, saved, study, from_plans, against_plans)
                study['pair'] = dict(pair, studies=_study_views(pair['first'], inspection))
                return dict(path=path, decision=None, study=study)
            study['comparison'] = replay.inspect_selected(project, from_plans, lambda plans: inspect_study(
                project, saved, study, view=view, offset=offset, from_plans=plans))
        result = dict(path=path, decision=None, study=study)
        if summary_hint and project is None:
            # Keep the unchecked note and history selector even when replay cannot use its citations.
            try:
                replay.validate_citations(saved)
            except ProjectError as exc:
                result['study_citation_problem'] = str(exc)
        return result
    if study_required:
        raise ProjectError('Choose a validation study to check a concise receipt.', 'invalid')
    if history or from_plans is not None:
        raise ProjectError('Choose a saved validation study for build history.', 'invalid')
    if view:
        raise ProjectError('Choose a study with a saved CSV view.', 'invalid')
    note, _, _ = _read_case(saved, blocks)
    if project is None:
        return dict(path=path, decision=dict(**note, state='unchecked'))
    _require_decision(note, expected)
    note, _ = _inspect_case(project, note, saved, followup)
    return dict(path=path, decision=dict(**note, receipt=text))


def study_receipt(result, expected_report_sha256):
    """Project a completed verification. Bind expansion to the complete JSON response."""
    from collections import Counter

    digest = dependencies.fingerprint(result)
    if expected_report_sha256 is not None:
        if digest != expected_report_sha256:
            raise ProjectError('The validation report changed. Check the study again.', 'stale')
        return result

    study = result['study']
    report = study['comparison']
    files, assessments = report['files'], report['assessments']
    producers = {row['run']: row['producer'] for row in files}
    receipt = dict(
        checksum=study['checksum'], report_sha256=digest, validation=report['validation'],
        from_plans=report.get('from_plans', []), plan_counts=report['plan']['counts'],
        files_state=report['state'], coverage=report['coverage'], receipt_check=report['receipt_check'],
        file_count=len(files), different_files=sum(row['state'] == 'different' for row in files),
        comparisons=dict(Counter(row['comparison'] for row in files)),
        producers=dict(Counter(producers.values())),
        input_history=dict(Counter(row['state'] for row in report.get('input_history', ()))),
        count_checks=dict(Counter(row['state'] for row in report.get('count_checks', ()))),
        reproduction=dict(Counter(row['reproduction'] for row in assessments)),
        objectives=dict(Counter(rule['status'] for row in assessments for rule in row['objectives'])),
        scope='Validation outputs only. A file match does not establish scientific success or independence. '
              'Empty assessment counts mean no recorded checks of that kind.',
    )
    if 'pending_producers' in report:
        pending = report['pending_producers'].values()
        receipt['pending_producers'] = dict(Counter(row['producer'] for row in pending))
        receipt['scope'] += ' Pending producers identify built runs only. All file comparisons remain unchecked.'
    if shared := report.get('shared_inputs'):
        receipt['shared_inputs'] = dict(state=shared['state'], count=len(shared['shared']))
        if selected := sum(1 for item in shared['shared'] if item.get('selected')):
            receipt['shared_inputs']['selected_sources'] = selected
    return dict(path=result['path'], decision=None, receipt=receipt)


def _committed_sources(project, args):
    from . import step_outputs
    sources = step_outputs.sources(project, args, 'csv')
    if any(not run['current'] or not replay.committed_run(run) for run, _, _ in sources):
        raise ProjectError('Select current validation runs built from Git. Working files and adopted outputs '
                           'can still be explored locally.', 'stale')
    return sources


def _capture_selection(project, sources, targets, table):
    captured = replay.capture_evidence(project, targets, [], table=table)
    if any(captured.receipt['runs'][run['reference']]['run'] != run['id'] for run, _, _ in sources):
        raise ProjectError('The selected runs changed. Review the current products again.', 'stale')
    return captured


def selection_record(saved, view, *, variables=()):
    """Bind a validation selection to its local producers without retaining rows or paths."""
    selection = dict(project=saved['project'], validation=saved['validation'])
    if view is not None:
        # A CSV review precedes any optional handoff counts or trial citations.
        receipt = {key: value for key, value in saved.items() if key != 'counts'}
        return dict(selection, format='tuldok_table_review_v1', view=view, checksum=_checksum(receipt, view))
    if saved['final'] or not all(ref.startswith('benchmarks/') for ref in saved['validation']):
        return None
    # JSON.stringify sends 1.0 back as 1. Normalize exact integers only in the review.
    if 'counts' in saved:
        def normalized(item):
            limit = item['above']
            return dict(item, above=int(limit)) if isinstance(limit, float) and limit.is_integer() else item
        saved = dict(saved, counts=[normalized(item) for item in saved['counts']])
    counts = [{key: item[key] for key in ('benchmark', 'subject', 'metric', 'above')}
              for item in saved.get('counts', ())]
    names = sorted(variables)
    if len(names) > operations.TARGET_LIMIT:
        return None
    return dict(selection, format=operations.BENCHMARK_REVIEW_FORMAT, count_above=counts,
                variables=names, checksum=_checksum(saved, names))


def review_table(project, args):
    if 'case' in args or args.get('offset', 0):
        raise ProjectError('Review the full study from the first page without a case ID.', 'invalid')
    sources = _committed_sources(project, args)
    refs = [run['reference'] for run, _, _ in sources]
    targets = list(dict.fromkeys([*args.get('include', []), *refs]))
    view = {key: args[key] for key in ('output', 'columns', 'percent', 'controls', 'outcome') if key in args}
    view['target'] = refs[0]
    if 'compare' in args:
        view['compare'] = dict(target=refs[1], **{k: v for k, v in args['compare'].items() if k != 'run'})
    if not schema_match.validator(operations.STUDY_VIEW).is_valid(view):
        raise ProjectError('Choose a paired comparison or ordered columns for a study. Check the controls.', 'invalid')
    _check_percent(view)
    # The local page size must never change the underlying selection or its checksum.
    table = dict(view, limit=args['limit']) if 'limit' in args else view
    captured = _capture_selection(project, sources, targets, table)
    result = dict(captured.page, review=selection_record(captured.receipt, view))
    if filename := scripts.experiment_study(documents.bare_name(refs[0], 'steps')):
        result['study_filename'] = filename
    return result


def _study_paths(studies):
    paths = ['notes/' + note_path(item['note']) for item in studies]
    if len(set(paths)) != len(paths):
        raise ProjectError('Cite each study only once.', 'invalid')
    return paths


def study_reference(study, reference):
    """The same reference can be passed directly to saved_case by each recipient."""
    if not study:
        raise ProjectError('Choose a validation study for ' + reference['note'] + '.', 'invalid')
    _require_decision(study, reference['check'])
    if reference.get('view') and 'view' not in study:
        raise ProjectError('The cited study has no saved view.', 'invalid')
    return dict(reference, view=True) if 'view' in study else reference


def _study_references(project, studies, commit):
    # Use the exact revision reviewed for the pair. No extra product or dependency checks.
    paths = _study_paths(studies)
    try:
        revision = snapshot.ProjectDocuments(project._state()['folder'], commit=commit)
        blobs = revision.required(dict.fromkeys(paths, operations.RECEIPT_LIMIT), {})
        if blobs is None:
            raise ProjectError('Commit the cited studies as regular files under notes/ before sharing.', 'not-found')
        result = []
        for ref, blob in zip(studies, blobs, strict=True):
            _, study, _ = delivery(project.project_id, blob)
            result.append(study_reference(study, ref))
        return result
    except snapshot.SnapshotError as exc:
        raise ProjectError(str(exc), exc.code) from exc


def draft(project, args):
    sources = _committed_sources(project, args)
    refs = list(dict.fromkeys(run['reference'] for run, _, _ in sources))
    compare = args['compare']
    selection = {k: v for k, v in args.items() if k not in ('run', 'compare')}
    selection.update(control=compare['output'], **{k: v for k, v in compare.items() if k not in ('run', 'output')})
    captured = _capture_selection(project, sources, refs, _table(refs, selection))
    if studies := selection.get('studies'):
        selection['studies'] = _study_references(project, studies, captured.checked.plan.review['commit'])
    saved = captured.receipt
    content = _entry(saved, dict(selection=selection, observation=_observation(captured.page)))
    markdown = '\n'.join([_DESCRIPTION, replay.block(_FENCE, content), '### Original runs and file checks', '',
                          replay.block(replay.FENCE, saved)])
    return _draft(markdown)


def _draft(markdown):
    if len(markdown.encode('utf-8')) > operations.RECEIPT_LIMIT:
        raise ProjectError('Shorten the note or select fewer files.', 'invalid')
    return {'markdown': markdown, 'path': SAVED_PATH}


def _read(decisions, saved):
    try:
        note, = decisions
        checksum = _verify(saved, note)
        if (set(note) != {'selection', 'observation'}
                or not schema_match.validator(operations.CASE_SELECTION).is_valid(note['selection'])):
            raise ValueError
        _study_paths(note['selection'].get('studies', ()))
        observation = note['observation']
        if (not isinstance(observation, dict) or set(observation) != {
                'outcome', 'paired', 'unpaired', 'baseline_errors', 'selected_errors'}
                or observation['outcome'] not in operations.TABLE_OUTCOMES or observation['outcome'] == 'unpaired'
                or any(type(v) is not int or v < 0 for k, v in observation.items() if k != 'outcome')):
            raise ValueError
        refs = saved['validation']
        if (saved['final'] or len(refs) > 2 or set(refs) != set(saved['runs'])
                or not all(ref.startswith('steps/') for ref in refs)):
            raise ValueError
        return dict(**note, checksum=checksum)
    except (ValueError, KeyError, RecursionError):
        raise ProjectError('Use one intact validation case note and its original replay block.', 'invalid') from None


def _followups(entries, note):
    """Each entry commits to its predecessor, starting at the original case checksum."""
    note['followups'] = entries
    parents = []
    validator = schema_match.validator(operations.CASE_FOLLOWUP)
    try:
        for entry in entries:
            note['checksum'] = _verify(note['checksum'], entry)
            parents.append(note['checksum'])
            if not validator.is_valid(entry):
                raise ValueError
    except (KeyError, ValueError, RecursionError):
        raise ProjectError('Restore the follow-ups in order with their original case note.', 'invalid') from None
    return parents


def followup(project_id, receipt, *, comparison=None, linked=None, project=None, **entry):
    """Append a report and bind its source document without reading the Git file twice."""
    note, _, parents = _parse(project_id, receipt)
    if linked is not None:
        entry = {key: linked.study[key] for key in operations.CASE_FOLLOWUP['required']}
    if any(all(old[k] == v for k, v in entry.items()) for old in note['followups']):
        raise ProjectError('This follow-up is already in the case note.', 'conflict')
    # A link can be added after any report. Keep the original v1 prose chain readable.
    report = _entry(parents[-1] if parents else note['checksum'], entry)
    block = replay.block(_FOLLOWUP, report)
    text = receipt + '\n\n### Follow-up · author report, check the cited evidence separately\n\n' + block
    if comparison is not None:
        linked = _comparison(project, comparison)
    if linked is None:
        return _draft(text)
    return _append_link(text, len(parents) + 1, report['checksum'], linked)


def _report(note, number):
    if type(number) is not int or not 1 <= number <= len(note['followups']):
        raise ProjectError('Choose an existing follow-up number, starting at 1.', 'invalid')
    return note['followups'][number - 1]


def comparison_path(path):
    # Only literal Git paths. Never interpret prose, URLs, pathspecs or local file links.
    if (documents.relative_path_problem(path) or len(path) > 512 or not path.isprintable()
            or not path.endswith(('.json', '.md')) or any(c in path for c in ':*?[]\\')):
        raise ProjectError('Choose a committed .json or .md receipt relative to the code root.', 'invalid')
    return path


def _parse(project_id, text):
    saved, blocks = replay.read_handoff(project_id, text, _FENCE, _FOLLOWUP, _LINK)
    return _read_case(saved, blocks)


def _read_case(saved, blocks):
    if blocks.get(STUDY_FENCE):
        raise ProjectError('Use saved-case or resume for a study. This operation requires a paired CSV case.', 'invalid')
    note = _read(blocks[_FENCE], saved)
    parents = _followups(blocks[_FOLLOWUP], note)
    links = blocks[_LINK]
    try:
        for block in links:
            number = block['followup']
            entry = _report(note, number)
            _verify(parents[number - 1], block)
            if (set(block) != {'followup', 'path', 'sha256'} or 'comparison' in entry
                    or not re.fullmatch('[0-9a-f]{64}', block['sha256'])):
                raise ValueError
            entry['comparison'] = dict(path=comparison_path(block['path']), sha256=block['sha256'])
    except (KeyError, TypeError, ValueError, RecursionError):
        raise ProjectError('Restore the comparison links with their original follow-ups.', 'invalid') from None
    if links:
        note['checksum'] = _checksum(note['checksum'], links)
    return dict(**note, validation=saved['validation']), saved, parents


def recorded(project_id, text, *, expected=None):
    # No project opening or product access is needed for an author's observation.
    note, saved, _ = _parse(project_id, text)
    _require_decision(note, expected)
    return note, saved


def _require_decision(note, expected):
    if expected is not None and note['checksum'] != expected:
        raise ProjectError('The saved decision changed. Read the selected note again before checking.', 'stale')


@dataclass(frozen=True)
class _Comparison:
    path: str
    saved: dict
    study: dict
    digest: str
    revision: str


def _comparison(project, path, expected=None):
    path = comparison_path(path)
    state = project._state()
    root = os.path.join(state['folder'], state['code_root'])
    try:
        revision = snapshot.head(root)
        blob = snapshot.file_at(root, revision, path, operations.RECEIPT_LIMIT, regular_only=True)
    except snapshot.SnapshotError as exc:
        raise ProjectError(str(exc), exc.code) from exc
    if blob is None:
        raise ProjectError('Restore the cited receipt in Git before checking this report.', 'not-found')
    return comparison_document(project.project_id, path, revision, blob[1], expected)


def comparison_document(project_id, path, revision, raw, expected=None):
    digest = hashlib.sha256(raw).hexdigest()
    if expected is None:
        saved, study, _ = delivery(project_id, raw)
    else:
        require_digest(digest, expected)
        # Existing links go straight to inspect_comparison, which checks producer coverage.
        saved, study, _ = read_report(project_id, raw)
    require_validation_receipt(saved)
    return _Comparison(path, saved, study, digest, revision)


def require_digest(digest, expected):
    if digest != expected:
        raise ProjectError('The cited receipt changed. Restore the reviewed file from Git.', 'stale')


def require_validation_receipt(saved):
    if saved['final']:
        raise ProjectError('Choose a validation-only receipt for a follow-up.', 'invalid')


def read_report(project_id, raw):
    """Decode the receipt and any attached decision before touching local products."""
    saved, blocks = replay.read_handoff(project_id, raw, report=True)
    study = blocks.get(STUDY_FENCE) or {}
    case = None
    if not study and any(blocks.values()):
        case, _, _ = _read_case(saved, blocks)
    return saved, study, case


def delivery(project_id, raw):
    """Validate the same note blocks and links as a local reader, with no project opening."""
    saved, study, case = read_report(project_id, raw)
    replay.validate_citations(saved)
    return saved, study, case


def link(project, receipt, followup, path):
    """Bind an existing report to a committed receipt. No evidence is checked here."""
    note, _, parents = _parse(project.project_id, receipt)
    if 'comparison' in _report(note, followup):
        raise ProjectError('This report already has a comparison. Add a new follow-up for new work.', 'conflict')
    return _append_link(receipt, followup, parents[followup - 1], _comparison(project, path))


def _append_link(receipt, followup, checksum, linked):
    content = dict(followup=followup, path=linked.path, sha256=linked.digest)
    block = replay.block(_LINK, _entry(checksum, content))
    draft = _draft(receipt + f'\n\n### Comparison for follow-up {followup} · validation only\n\n' + block)
    return dict(**draft, validation=linked.saved['validation'], runs=linked.saved['runs'])


def check_link(project, note, number, *, connect=None, table=None, from_plans=()):
    citation = _report(note, number).get('comparison')
    if not citation:
        raise ProjectError('This report has no linked comparison. Review its citation separately.', 'invalid')
    linked = _comparison(project, citation['path'], citation['sha256'])
    saved, revision = linked.saved, linked.revision
    result, inspection = replay.inspect_comparison(project, saved, False, study=linked.study, table=table,
                                                   connect=connect, from_plans=from_plans)
    if result['plan'].review['commit'] != revision:
        raise ProjectError('The project changed while reading the citation. Review the comparison again.', 'stale')
    result['citation'] = dict(**citation, followup=number, runs=saved['runs'], revision=revision,
                              studies=_study_views(result, inspection))
    return result


def _study_views(result, inspection):
    studies = {}
    for report in result['assessments']:
        name = report['benchmark']
        doc = inspection.definitions['benchmarks/' + name]
        studies[name] = dict(name=name, title=doc['title'], metrics=doc['metrics'])
    return studies


def open_note(project, text):
    return inspect_note(project, text)[0]


def inspect_note(project, text, *, expected=None, followup=None):
    note, saved = recorded(project.project_id, text, expected=expected)
    return _inspect_case(project, note, saved, followup)


def _inspect_case(project, note, saved, followup):
    if followup is not None:
        return dict(**note, state='unchecked', comparison=check_link(project, note, followup)), None
    result, inspection = inspect_case_report(project, note, saved)
    return result['decision'], inspection


def inspect_case_report(project, note, saved):
    selection, refs = note['selection'], saved['validation']
    result, inspection = replay.inspect_comparison(project, saved, False, study={}, table=_table(refs, selection))
    page = result.pop('table')
    command = None
    if page is not None:
        if _observation(page) != note['observation']:
            raise ProjectError('The local comparison disagrees with the recorded observation.', 'conflict')
        command = inspection.definitions[refs[0]]['run']['command']
    # Replay already reviewed the exact validation pair under this lock.
    rebuild = result['plan'] if result['state'] == 'needs-build' else None
    result['decision'] = dict(**note, state=result['state'], page=page, command=command, rebuild=rebuild)
    return result, inspection
