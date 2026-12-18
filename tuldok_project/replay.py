"""Portable exact comparisons for deterministic script steps and benchmark observations.

A receipt selects declared steps. Only the current project's reviewed plan
and run records supply commands and paths. No receipt authorizes work.
"""
from dataclasses import dataclass
import hashlib
import json
import os

from . import assessment, build_requests, builds, dependencies, documents, folder, integrity, local_inputs, operations, output_tables, plan, result_rows, snapshot
from .store import ProjectError


def _targets(validation, final):
    targets = validation + final
    if (not validation or len(targets) > operations.TARGET_LIMIT or len(set(targets)) != len(targets)
            or any(not documents.parse_reference(ref) or not ref.startswith(('steps/', 'benchmarks/')) for ref in targets)):
        raise ProjectError('Choose distinct steps or benchmarks, including validation.', 'invalid')
    return targets


def _inputs(inspection, made, subset, validation, final):
    """Bind the plan to Git while permitting later commits to add notes or independent variants."""
    state = inspection.state
    root = state['folder']
    definitions = inspection.definitions
    hashes = made.review['definitions']
    validation_refs = build_requests.covered_references(subset, definitions)
    if set(final).intersection(validation_refs):
        raise ProjectError('Validation depends on a final step. Separate the two before sharing.', 'invalid')
    try:
        code = inspection.committed()
        if snapshot.head(root) != code.commit or made.review['commit'] not in (None, code.commit):
            raise ProjectError('Review the project and source at one Git revision.', 'stale')
        made.review['commit'] = code.commit
        limits = {folder.PROJECT_FILE: folder.PROJECT_LIMIT}
        limits.update({ref + '.json': folder.DEFINITION_LIMIT for ref in hashes})
        entries = snapshot.files_at(root, code.commit, limits)
        manifest = next(entries)
        if not manifest or documents.decode(manifest[1]) != state['project']:
            raise ProjectError('Commit the current project manifest first.', 'stale')
        for ref, digest in hashes.items():
            entry = next(entries)
            if not entry or hashlib.sha256(entry[1]).hexdigest() != digest:
                raise ProjectError(f'Save and commit {ref} before reviewing the handoff.', 'stale')
        sources = {}
        for step in made['steps']:
            if step['kind'] == 'environment':
                continue
            ref = step['reference']
            if step.get('subjects', {}).get('skipped'):
                raise ProjectError(f'Restore the blocked subjects of {ref} before sharing.', 'blocked')
            if step['step'] or not step['command'] or step['annotations']:
                raise ProjectError(f'{ref} needs a separate input review. Use ordinary command steps.', 'invalid')
            sources[ref], _ = inspection.capture(ref, code)

        def fingerprint(selected, captured):
            return dependencies.fingerprint([validation, final, selected, captured, state['code_root'],
                                             state['project'].get('code_paths')])

        selected = fingerprint(hashes, sources)
        if made['targets'] == validation:
            return selected, selected
        if set(validation_refs).difference(hashes):
            raise ProjectError('Review the validation dependencies again before sharing.', 'stale')
        validation_hashes = {ref: hashes[ref] for ref in validation_refs}
        validation_sources = {ref: sources[ref] for ref in validation_refs if ref in sources}
        return fingerprint(validation_hashes, validation_sources), selected
    except snapshot.SnapshotError as exc:
        if exc.code == 'dirty' and exc.files:
            raise ProjectError('The code has changes that are not committed. Review and commit them '
                               'or use a clean worktree, then check the receipt again.', exc.code,
                               files=exc.files) from None
        raise ProjectError(str(exc), exc.code, files=exc.files) from None
    except (OSError, documents.DocumentError) as exc:
        raise ProjectError(f'Cannot check committed study inputs. {exc}', 'stale') from None


@dataclass(frozen=True)
class _Review:
    plan: plan.ReviewedPlan
    validation_steps: list
    validation_inputs: str
    selected_inputs: str
    expected: dict
    inspection: builds.Inspection


def _review(project, validation, final, include_final, *, runtime=None, capture=None):
    if capture is None:
        capture = FileCapture(validation + final if include_final else validation)
    made, subset, inspection = plan.review_comparison(project, validation, final if include_final else [],
                                                      runtime=runtime, files=capture)
    validation_inputs, selected = _inputs(inspection, made, subset, validation, final)
    return _Review(made, subset['steps'], validation_inputs, selected,
                   _expected(inspection.definitions, made['targets']), inspection)


def _key(ref, subject):
    return ref + '#' + subject if subject else ref


def _expected(definitions, targets):
    expected = {}
    for ref in targets:
        run = definitions[ref]['run']
        if not run.get('outputs'):
            raise ProjectError(f'Declare the case files produced by {ref} first.', 'invalid')
        for subject in definitions[ref].get('subjects', [{'name': ''}]):
            expected[_key(ref, subject['name'])] = set(run['outputs'])
    return expected


def _observations(raw):
    """Only the producing revision and clock change on an unchanged results replay."""
    document = documents.decode(bytes(raw))
    return dependencies.fingerprint({k: v for k, v in document.items() if k not in ('commit', 'produced')})


class FileCapture:
    """One verified product at a time. Retain only receipt hashes and requested case files."""

    def __init__(self, targets, selected=(), limit=0):
        self.targets = set(targets)
        self.selected = selected
        self.limit = limit
        self.data = {}
        self.digests = {}

    def verify(self, product):
        ref, run = product['reference'], product['run_id']
        outputs = product['outputs']
        leaves = dict.fromkeys(output['path'] for output in outputs.values())
        results = {name for name, output in outputs.items() if product['subject'] and output['role'] == 'results'}
        paths = [output['path'] for name, output in outputs.items() if name in results or (ref, name) in self.selected]
        limit = result_rows.VALUES_LIMIT if results else self.limit
        try:
            files = integrity.verified_files(product['directory'], product['content_sha256'], paths,
                                              limit=limit, digests=leaves)
        except ValueError:
            raise ProjectError(f'Choose a file no larger than {limit} bytes.', 'unsupported') from None
        for name, output in outputs.items():
            path = output['path']
            if (ref, name) in self.selected:
                self.data[run, name] = files[path]
            if name in results:
                try:
                    self.digests[run, name] = _observations(files[path])
                except (ValueError, RecursionError):
                    raise OSError('Invalid measurement output') from None
            else:
                self.digests[run, name] = leaves[path]


def committed_run(product):
    return bool(product['commit']) and not product['scratch'] and not product['adopted']


def _files(inspection, made, expected):
    """Use the same current products status inspected under the project lock."""
    runs, files = {}, []
    selected = {ref: [] for ref in made['targets']}
    for (ref, subject), product in inspection.products.items():
        if ref in selected:
            selected[ref].append((subject, product))
    for ref, products in selected.items():
        for subject, product in sorted(products):
            key = _key(ref, subject)
            if (key not in expected or not committed_run(product)
                    or (not subject and product['run_id'] != made.review['products'].get(ref))):
                raise ProjectError(f'Review and rebuild {ref} from Git before sharing.', 'stale')
            digests = {}
            csv_outputs = output_tables.names(ref, product)
            for name, output in product['outputs'].items():
                path = os.path.join(product['directory'], output['path'])
                observations = subject and output['role'] == 'results'
                digests[name] = inspection.files.digests.get((product['run_id'], name))
                if not digests[name]:
                    raise ProjectError(f'Check {key} output {name}. Replay requires regular files.', 'invalid')
                files.append({'target': ref, 'subject': subject, 'name': name, 'path': path,
                              'csv': name in csv_outputs, 'comparison': 'observations' if observations else 'bytes',
                              'run': product['run_id'], 'commit': product['commit'], 'sha256': digests[name]})
            runs[key] = {'run': product['run_id'], 'commit': product['commit'], 'files': digests}
    if {key: set(row['files']) for key, row in runs.items()} != expected:
        raise ProjectError('Missing current products. Review all subjects and rebuild.', 'stale')
    return runs, files


def capture_evidence(project, validation, final, *, table=None):
    """Capture one receipt, plan and optional table from the same inspected products."""
    _targets(validation, final)
    capture = table_capture(validation, table) if table is not None else None
    checked = _review(project, validation, final, True, capture=capture)
    if checked.plan['counts']['build']:
        raise ProjectError('Plan and build the selected steps with recovery before recording evidence.', 'not-ready')
    runs, _ = _files(checked.inspection, checked.plan, checked.expected)
    page = output_tables.captured(checked.inspection, capture.selected, table, validate_all=True) if capture else None
    saved = _receipt(project, validation, final, checked.validation_inputs, checked.selected_inputs, runs)
    return saved, checked, page


def _receipt(project, validation, final, validation_inputs, all_inputs, runs):
    result = {'format': 'tuldok_replay_v1', 'project': project.project_id, 'validation': validation, 'final': final,
              'validation_inputs': validation_inputs, 'all_inputs': all_inputs, 'runs': runs}
    if len(json.dumps(result, indent=2)) > operations.RECEIPT_LIMIT:
        raise ProjectError('Select fewer steps to keep the receipt small.', 'invalid')
    return result


def evidence(project, validation, final):
    return capture_evidence(project, validation, final)[0]


FENCE = '```tuldok-replay-v1'


def handoff(project, validation, final, variables=(), *, study=None, note=None, review=None):
    """Draft a replay using recorded evidence. Never include local environment values or logs."""
    from . import case_notes
    filename = case_notes.note_path(note)
    if review is not None:
        if validation is not None or not study or 'view' in study or final:
            raise ProjectError('Use a table review with the study fields alone, without targets or a view.', 'invalid')
        if review['project'] != project.project_id:
            raise ProjectError('Use a table review from this project.', 'invalid')
        validation = review['validation']
        study = dict(study, view=review['view'])
    if study is not None:
        case_notes.validate_study(study, final)
    elif note is not None:
        raise ProjectError('Supply the five study fields to name a study note.', 'invalid')
    if len(variables) > operations.TARGET_LIMIT or any(
            not local_inputs.valid_name(key) for key in variables):
        raise ProjectError('Use variable names only, without values.', 'invalid')
    view = study.get('view') if study else None
    saved, checked, _ = capture_evidence(project, validation, final, table=view)
    if review is not None and case_notes.selection_record(saved, view) != review:
        raise ProjectError('The selection, inputs or producing runs changed. Inspect the table again.', 'stale')
    # The receipt covers final work too. The generated command selects validation only.
    bindings = local_inputs.bindings(checked.validation_steps) if final else checked.plan.input_bindings
    required = local_inputs.prerequisites(bindings, variables)
    try:
        _, prefix = snapshot._repository(project._state()['folder'])
    except snapshot.SnapshotError as exc:
        raise ProjectError(str(exc), exc.code) from None
    # Both shell commands and file references start at the Git root.
    # Unusual paths stay out of the generated shell syntax.
    variable = bool(prefix) and not all(documents.is_name(part) for part in prefix.split('/'))
    path = '"$PROJECT"' if variable else prefix or '.'
    base = '$PROJECT' if variable else prefix
    destination = 'HANDOFF.md' if study is None else f'{path}/notes/{filename}'
    preview = f'tu resume {path} {destination}' + (' --view' if view else '')

    def files(references):
        directory = base + '/' if base else ''
        return ', '.join(f'`{directory}{ref}.json`' for ref in references)

    lines = ['## Reproduce the comparison', '',
             'From the Git root, use `tu` for `python -m tuldok_project` in a private profile.']
    if study is not None:
        lines[:0] = case_notes.study_intro(saved, study, path, required, filename)
    if variable:
        lines.append('Set PROJECT to the folder containing tuldok.json.')
    lines.extend(['', '### Inspect validation', '',
                  'Review ' + files(validation) + ' and the external inputs.',
                  'For inspection alone, preview without connecting a runtime or running project code.', '',
                  '```bash', preview, '```', '',
                  'If the files already match, skip the build. Stop on a difference.',
                  'Read any reported assessments. A matched file can still accompany a missed objective.',
                  'For studies without a report, check the scientific criteria separately.', '',
                  '### Rebuild missing validation products', ''])
    runtimes = [step['reference'] for step in checked.validation_steps if step['kind'] == 'environment']
    args = [preview, '--build']
    if len(runtimes) == 1:
        name = runtimes[0].split('/')[1]
        lines.append('Set CPU to a trusted installed Python matching ' + files(runtimes) + '.')
        args.append(f'--connect {name}="$CPU"')
    elif runtimes:
        lines.append('Connect these runtimes first with `tu connect`. ' + files(runtimes))
    if required:
        lines.extend(local_inputs.advice(required))
        for (key, _), users in bindings.items():
            sources = files(step['reference'] for step in users)
            lines.extend(['', f'Reviewed definition · see `run.local_inputs.{key}` in {sources}.'])
        if bindings:
            lines.extend(['', 'The preview shows the expected digest from each definition. '
                          'The receipt records the outputs.'])
        args.extend(f'--env {key}="${{{key}:?}}"' for key in required)
    if 'multiple' in required.values():
        lines.append('Build steps with different input pins separately using `tu build`, then repeat the preview.')
    else:
        lines.extend(['The build shows the current plan and asks for confirmation.',
                      'Closed input declines the build. For noninteractive use, review `tu resume --help` '
                      'and confirm only with local authorization.', '',
                      '```bash', ' '.join(args), '```'])
    lines.extend(['', 'Expect `Validation matched`. Stop on a difference.'])
    if final:
        lines.extend(['', '### Check the frozen final comparison', '',
                      'Validation alone leaves the final comparison unchecked.',
                      'Only for authorized, unchanged replay, preview ' + files(final) + '.', '',
                      '```bash', preview + ' --include-final', '```', '',
                      'Check additional inputs and runtimes before adding `--build` to this preview.',
                      'Look for both `Validation matched` and `Final matched`. Check scientific criteria separately.'])
    else:
        lines.extend(['', 'This receipt covers validation only. It declares no final comparison.'])
    lines.extend(['', 'Keep changes on validation in new steps. Preserve the listed inputs.',
                  'Recheck before staging new notes. If you edited tracked files in the source tree,',
                  'review and commit the changes before checking again.'])
    lines.extend(['', '### Original runs and file checks', '', block(FENCE, saved)])
    markdown = '\n'.join(lines)
    if len(markdown.encode('utf-8')) > operations.RECEIPT_LIMIT:
        raise ProjectError('Select fewer targets or use a separate JSON receipt.', 'invalid')
    return {'markdown': markdown}


def block(fence, value):
    return '\n'.join([fence, json.dumps(value, indent=2, sort_keys=True), '```', ''])


def _blocks(text, fences):
    """Scan once for the block types requested by this reader. Leave other prose alone."""
    blocks = {name: [] for name in fences}
    lines = iter(text.splitlines())
    for line in lines:
        if line in blocks:
            content = []
            for body in lines:
                if body == '```':
                    break
                content.append(body)
            else:
                raise ValueError
            blocks[line].append(documents.decode('\n'.join(content)))
    return blocks


def read_handoff(project_id, receipt, *extra):
    from . import case_notes
    try:
        if isinstance(receipt, bytes):
            receipt = receipt.decode('utf-8')
        if len(receipt.encode('utf-8')) > operations.RECEIPT_LIMIT:
            raise ValueError
        if not extra and receipt.lstrip().startswith('{'):
            saved, blocks = documents.decode(receipt), {}
        else:
            has_decision = any(marker in receipt for marker in case_notes.STUDY_FENCES)
            fences = case_notes.DECISION_FENCES if has_decision else extra
            blocks = _blocks(receipt, (FENCE, *fences))
            saved, = blocks.pop(FENCE)
        if not documents.validator('replay').is_valid(saved):
            raise ValueError
    except (ValueError, RecursionError):
        raise ProjectError('Use one intact handoff block or the original v1 JSON receipt.', 'invalid') from None
    validation, final = saved['validation'], saved['final']
    _targets(validation, final)
    if saved['project'] != project_id:
        raise ProjectError('Check the project and producing runs in the handoff.', 'invalid')
    if any(blocks.get(marker) for marker in case_notes.STUDY_FENCES):
        blocks = case_notes.study_blocks(saved, blocks)
    return saved, blocks


def read_receipt(project_id, receipt):
    return read_handoff(project_id, receipt)[0]


def resume(project, receipt, include_final=False, *, followup=None, connect=None, table=None):
    from . import case_notes
    use_view = table and table.get('saved')
    if use_view and (include_final or followup is not None):
        raise ProjectError('Use the saved view with its original validation study only.', 'invalid')
    if followup is not None:
        if include_final:
            raise ProjectError('A case follow-up covers validation only.', 'invalid')
        note, _ = case_notes.recorded(project.project_id, receipt)
        return case_notes.check_link(project, note, followup, connect=connect, table=table)
    saved, blocks = read_handoff(project.project_id, receipt)
    study = blocks.get(case_notes.STUDY_FENCE, {})
    if use_view:
        result = case_notes.inspect_study(project, saved, study, view=True, offset=table.get('offset', 0),
                                          connect=connect)
        return dict(**result, study=study)
    return inspect_comparison(project, saved, include_final, runtime=connect() if connect else None, table=table,
                              prerequisites=study.get('prerequisites'))[0]


def table_selection(targets, table):
    """Resolve only the outputs the reader selected, preserving prediction and control order."""
    selections = []
    for spec in (table, table.get('compare')):
        if not spec:
            continue
        ref = documents.reference('steps', documents.bare_name(spec['target'], 'steps'))
        if ref not in targets:
            raise ProjectError('Choose a step explicitly named in the selected comparison. '
                               'Use the step name or steps/NAME.', 'invalid')
        selections.append((ref, spec['output']))
    return selections


def table_capture(targets, table):
    return FileCapture(targets, table_selection(targets, table), output_tables.BYTES)


def inspect_comparison(project, saved, include_final, *, runtime=None, table=None, prerequisites=None):
    """Share the inspection only within this locked read. Never return it to a client."""
    validation, final = saved['validation'], saved['final']
    targets = validation + final if include_final else validation
    capture = table_capture(targets, table) if table is not None else None
    checked = _review(project, validation, final, include_final, runtime=runtime, capture=capture)
    made, inspection = checked.plan, checked.inspection
    if checked.selected_inputs != saved['all_inputs' if include_final else 'validation_inputs']:
        raise ProjectError('Study inputs changed. Restore the reviewed definitions and code before replay.', 'stale')
    if prerequisites:
        actual = local_inputs.prerequisites(made.input_bindings, prerequisites)
        if actual != prerequisites:
            raise ProjectError('Study prerequisites disagree with the plan. Regenerate the handoff.', 'stale')
        made['prerequisites'] = actual
        made['notes'].extend(local_inputs.advice(actual))
    for key, outputs in checked.expected.items():
        if key not in saved['runs'] or set(saved['runs'][key]['files']) != outputs:
            raise ProjectError(f'Check the producing run and named files for {key} in the handoff.', 'invalid')
    result, _ = _compare(inspection, made, checked.expected, saved['runs'], validation, final)
    if table is not None:
        if result['state'] == 'matched':
            result['table'] = output_tables.captured(inspection, capture.selected, table)
        else:
            for ref, output in capture.selected:
                if output not in output_tables.names(ref, inspection.definitions[ref]['run']):
                    raise ProjectError('Choose a named CSV file from the selected step.', 'invalid')
            result['table'] = None
    return result, inspection


def _original(original, name, products):
    """A receipt can cite a producer. Only an inspected local run can supply a path."""
    run = original['run']
    if products is None:
        return dict(source='receipt', run=run, commit=original['commit'], path=None)
    product = products[run]
    scratch = product['scratch']
    return dict(source='working-files' if scratch else 'git', run=run,
                commit=None if scratch else product['commit'],
                path=os.path.join(product['directory'], product['outputs'][name]['path']))


def _compare(inspection, made, expected, originals, validation, final, *, products=None):
    # Both panels share one plan. Until it is ready even built targets remain unchecked.
    coverage = dict(validation='unchecked', final='undeclared')
    if final:
        coverage['final'] = 'unchecked' if made['targets'] != validation else 'omitted'
    result = dict(plan=made, state='needs-build', files=[], validation=validation, final=final, coverage=coverage)
    runs = None
    if not made['counts']['build']:
        runs, files = _files(inspection, made, expected)
        for item in files:
            original = originals[_key(item['target'], item['subject'])]
            item['original'] = _original(original, item['name'], products)
            item['expected'] = original['files'][item['name']]
            item['state'] = 'matched' if item['sha256'] == item['expected'] else 'different'
        # _files enforces exact coverage of all declared names before comparison.
        differences = {item['target'] for item in files if item['state'] == 'different'}
        coverage['validation'] = 'different' if differences.intersection(validation) else 'matched'
        if coverage['final'] == 'unchecked':
            coverage['final'] = 'different' if differences.intersection(final) else 'matched'
        result.update(state='different' if differences else 'matched', files=files)
    result['assessments'] = assessment.reviewed(inspection, made)
    return result, runs


def _trial_files(inspection, product, names):
    """Current products have already gone through this inspection. Check displaced trials once."""
    ref, run = product['reference'], product['id']
    current = inspection.products.get((ref, ''))
    if set(product['outputs']) != names:
        raise ProjectError(f'Check the original output names for {ref}.', 'stale')
    if not current or current['run_id'] != run:
        try:
            inspection.files.verify(dict(product, run_id=run, subject=''))
        except OSError:
            raise ProjectError(f'Cannot verify the original product of {run}. Restore the trial files.', 'stale') from None
    files = {name: inspection.files.digests.get((run, name)) for name in sorted(names)}
    if not all(files.values()):
        raise ProjectError(f'Cannot verify the original outputs of {run}. Check for damage or directory outputs. '
                           'Use named regular files.', 'stale')
    return files


def _trial_review(project, made, inputs, trials, previous):
    """Bind the original ordered pair to its inputs. Completed work can replace planned jobs."""
    selected = dict(format='tuldok_trial_review_v1', project=project.project_id, run=trials[0]['run'])
    if len(trials) == 2:
        selected['control'] = trials[1]['run']

    def record(plan_id):
        return dict(selected, plan=plan_id, checksum=dependencies.fingerprint([selected, plan_id, inputs, trials]))

    if previous is None:
        return record(made['review'])
    original = record(previous['plan'])
    if original != previous:
        raise ProjectError('Trial selection or inputs changed. Preview the original runs again.', 'stale')
    if previous['plan'] == made['review']:
        return original
    if made['counts']['build']:
        raise ProjectError('The work needed changed. Preview the remaining plan before building.', 'stale')
    return record(made['review'])


def check_trials(project, run=None, control=None, *, review=None, connect=None):
    """Compare local exploratory files with Git products. Never relabel a trial as committed."""
    if review is not None:
        if run is not None or control is not None or review['project'] != project.project_id:
            raise ProjectError('Use a review from this project without other selectors.', 'invalid')
        run, control = review['run'], review.get('control')
    selected = [builds.trial_product(project, run)]
    if control is not None:
        selected.append(builds.trial_product(project, control))
    if not selected[0]['scratch']:
        raise ProjectError('Choose a trial built from working files as the selected run.', 'invalid')
    if any(p['adopted'] or not p['reference'].startswith('steps/') for p in selected):
        raise ProjectError('Choose completed validation command steps with recorded outputs.', 'invalid')
    targets = _targets([p['reference'] for p in selected], [])
    checked = _review(project, targets, [], False, runtime=connect() if connect else None)
    made, inputs, expected, inspection = checked.plan, checked.validation_inputs, checked.expected, checked.inspection
    originals = {}
    for product in selected:
        ref = product['reference']
        variables = builds.trial_inputs(inspection, product)
        files = _trial_files(inspection, product, expected[ref])
        originals[ref] = dict(target=ref, run=product['id'], scratch=product['scratch'],
                              variables=variables, files=files)
    trials = list(originals.values())
    selection = _trial_review(project, made, inputs, trials, review)
    result, runs = _compare(inspection, made, expected, originals, targets, [],
                            products={product['id']: product for product in selected})
    notes = ['Compare validation outputs only. A file match cannot establish the original source, data or claim.']
    if control is None:
        notes.append('No separate control selected. Check the baseline before drawing conclusions.')
    if any(origin['variables'] for origin in originals.values()):
        notes.append('Review the extra variable names. Supply local inputs separately. Values are never copied.')
    result.update(trials=trials, notes=notes, receipt=None, review=selection)
    if result['state'] == 'matched':
        result['receipt'] = _receipt(project, targets, [], inputs, inputs, runs)
    return result
