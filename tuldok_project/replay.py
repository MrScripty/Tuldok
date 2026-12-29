"""Portable exact comparisons for deterministic script steps and benchmark observations.

A receipt selects declared steps. Only the current project's reviewed plan
and run records supply commands and paths. No receipt authorizes work.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING
import json
import os
import sys

from . import dependencies, documents, integrity, local_inputs, operations, schema_match, scripts, snapshot
from .errors import ProjectError

if TYPE_CHECKING:
    from . import builds, plan

RECENT_EVALUATION_LIMIT = 16


def _targets(validation, final):
    targets = validation + final
    if (not validation or len(targets) > operations.TARGET_LIMIT or len(set(targets)) != len(targets)
            or any(not documents.parse_reference(ref) or not ref.startswith(('steps/', 'benchmarks/')) for ref in targets)):
        raise ProjectError('Choose distinct steps or benchmarks, including validation.', 'invalid')
    return targets


def _inputs(inspection, made, subset, validation, final):
    """Bind the plan to Git while permitting later commits to add notes or independent variants."""
    from . import build_requests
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
        inspection.verify_definitions(code.commit, hashes)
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


def _review(project, validation, final, include_final, *, runtime=None, capture=None, from_plans=()):
    from . import builds
    if capture is None:
        capture = FileCapture(validation + final if include_final else validation)
    inspection = builds.Inspection(project, files=capture, from_plans=from_plans)
    return _review_selection(inspection, validation, final, include_final, runtime)


def _review_selection(inspection, validation, final, include_final, runtime=None):
    from . import plan
    made, subset, inspection = plan.review_comparison(inspection, validation, final if include_final else [],
                                                      runtime=runtime)
    validation_inputs, selected = _inputs(inspection, made, subset, validation, final)
    return _Review(made, subset['steps'], validation_inputs, selected,
                   _expected(inspection.definitions, made['targets']), inspection)


def _key(ref, subject):
    return ref + '#' + subject if subject else ref


def matching_evaluations(project, reference, *, from_plan=None):
    """Read a complete earlier panel against today's inputs without changing product selection."""
    with _matching_read(project, reference, from_plan=from_plan) as (panel, _):
        return panel


def matching_cases(project, benchmark, subject, metric, *, from_plan=None):
    """Inspect one metric inside the same rollback boundary as the verified products."""
    name = documents.bare_name(benchmark, 'benchmarks')
    with _matching_read(project, 'benchmarks/' + name, from_plan=from_plan) as (panel, inspection):
        doc = project._require_benchmark(name, subject, definitions=inspection.definitions)
        spec = next((item for item in doc['metrics'] if item['id'] == metric), None)
        if spec is None:
            raise ProjectError('Choose a metric declared by the benchmark.', 'not-found')
        selected = next(row for row in panel['products'] if row['subject'] == subject)
        better = spec.get('better')
        preview = inspection.measurements.preview(name, subject, metric, selected['run_id'], better)
        if preview is None:
            raise ProjectError('No verified measurements for this subject and metric in the matching plan.', 'not-found')
        return dict(preview, benchmark=name, subject=subject, metric=metric, better=better,
                    checked=panel['checked'], plan_id=panel['plan_id'], run=selected['run_id'],
                    commit=selected['commit'], current=selected['current'])


@contextmanager
def _matching_read(project, reference, *, from_plan=None):
    candidates, limit = _candidates(project, reference, from_plan)
    with _history_read(project, *([plan_id] for plan_id, in candidates)):
        yield _matching_panel(project, reference, candidates, limit)


def _candidates(project, reference, from_plan):
    if not reference or not reference.startswith('benchmarks/') or not documents.parse_reference(reference):
        raise ProjectError('Choose one benchmark such as benchmarks/validation.', 'invalid')
    if from_plan is not None:
        # _history_transaction validates the ID. Inspection checks the benchmark,
        # successful committed runs and their exact input chain.
        return [(from_plan,)], None
    limit = RECENT_EVALUATION_LIMIT
    candidates = project._execute(
        """SELECT plan_id FROM {schema}.runs
           WHERE reference = %s AND state = 'succeeded' AND NOT scratch
           GROUP BY plan_id ORDER BY max(finished_at) DESC NULLS LAST, plan_id LIMIT %s""",
        (reference, limit)).fetchall()
    return candidates, limit


def restore_evaluation(project, reference, *, expect_plan=None, from_plan=None):
    """Make one complete matching benchmark current under the existing project lock."""
    from . import result_rows
    if from_plan is not None and expect_plan is not None:
        raise ProjectError('Choose either --expect-plan or --from-plan.', 'invalid')
    candidates, limit = _candidates(project, reference, from_plan)
    with _history_transaction(project, *([p] for p, in candidates), restore=True):
        panel, inspection = _matching_panel(project, reference, candidates, limit)
        if expect_plan is not None and panel['plan_id'] != expect_plan:
            raise ProjectError('The matching plan differs. Review products --matching again.', 'stale')
        name = reference.split('/')[1]
        subjects = [p['subject'] for p in panel['products']]
        ids = [p['run_id'] for p in panel['products']]
        manual = project._execute(
            """SELECT subject FROM {schema}.result_summaries WHERE benchmark = %s AND subject = ANY(%s)
               AND origin = 'values' AND run_id IS NULL LIMIT 1""", (name, subjects)).fetchone()
        if manual:
            raise ProjectError(f'Cannot replace manually imported values for {manual[0]}. '
                               'Review them before building again.', 'conflict')
        previous = dict(project._execute(
            'SELECT subject, run_id FROM {schema}.products WHERE reference = %s AND current AND subject = ANY(%s)',
            (reference, subjects)))
        project._execute('UPDATE {schema}.products SET current = false '
                         'WHERE reference = %s AND current AND subject = ANY(%s)', (reference, subjects))
        selected = project._execute('UPDATE {schema}.products SET current = true '
                                    'WHERE reference = %s AND run_id = ANY(%s)', (reference, ids))
        if selected.rowcount != len(ids):
            raise ProjectError('The selected products changed. Review products --matching again.', 'stale')
        inspection.measurements.restore(name, subjects)
        current = result_rows.Measurements(project)
        for item in panel['products']:
            subject = item['subject']
            if current.digest(name, subject) != inspection.products[reference, subject]['measurements']:
                raise ProjectError(f'Cannot restore the exact measurements for {subject}.', 'stale')
            item['current'] = True
        try:
            inspection.committed()
        except (snapshot.SnapshotError, OSError) as exc:
            raise ProjectError('Check the committed source and retry the restoration.', 'stale') from exc
        return dict(panel, previous=previous)


def _matching_panel(project, reference, candidates, limit):
    from . import builds
    inspection = None
    for checked, (plan_id,) in enumerate(candidates, 1):
        if inspection is None:
            inspection = builds.Inspection(project, files=FileCapture([reference]), from_plans=[plan_id])
        else:
            inspection.next_history([plan_id])
        try:
            review = _review_selection(inspection, [reference], [], False)
            _files(inspection, review.plan, review.expected)
        except ProjectError as error:
            if error.code not in ('stale', 'blocked'):
                raise
            continue
        # A receipt may describe a displaced fit. An evaluator lookup must use
        # the exact fits and data selected now, even after an identical refit.
        if any(not item['current'] for (ref, _), item in inspection.products.items() if ref != reference):
            continue
        rows = [item for (ref, _), item in inspection.products.items() if ref == reference]
        if not rows:
            continue
        # An extra command-line variable can change a score without changing any tracked file.
        declared = inspection.definitions[reference]['run'].get('env', {})
        if any(not isinstance(row['env'], dict) or builds.extra_variables(inspection.definitions, reference, row['env'])
               or any('{' not in value and row['env'].get(key) != value for key, value in declared.items())
               for row in rows):
            continue
        fields = ('reference', 'subject', 'run_id', 'directory', 'outputs', 'content_sha256',
                  'commit', 'scratch', 'adopted', 'current')
        products = [{k: row[k] for k in fields} for row in sorted(rows, key=lambda r: r['subject'])]
        return dict(plan_id=plan_id, checked=checked, products=products), inspection
    if limit is None:
        raise ProjectError(f'No matching complete evaluation of {reference} in the selected plan. '
                           'Check committed inputs and retained products.', 'not-found')
    hint = (f'For older results, find plan_id in tu runs PROJECT {reference} --json and use --from-plan ID. '
            if len(candidates) == limit else '')
    raise ProjectError(f'No matching complete evaluation of {reference} in {len(candidates)} recent plans '
                       f'(limit {limit}). {hint}Check committed inputs and review a fresh build with tu plan.', 'not-found')


def _expected(definitions, targets):
    expected = {}
    for ref in targets:
        run = definitions[ref]['run']
        if not run.get('outputs'):
            raise ProjectError(f'Declare the case files produced by {ref} first.', 'invalid')
        for subject in definitions[ref].get('subjects', [{'name': ''}]):
            expected[_key(ref, subject['name'])] = set(run['outputs'])
    return expected


def _observations(source):
    """Only the producing revision and clock change on an unchanged results replay."""
    document = source.document
    return dependencies.fingerprint({k: v for k, v in document.items() if k not in ('commit', 'produced')})


OBSERVATION_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class _Output:
    sha256: str | None
    observation_rows: int | None = None
    data: bytes | None = None
    values: list | None = None


class FileCapture:
    """Keep the digest and coverage together. Retain bytes only for requested tables."""

    def __init__(self, targets, selected=(), limit=0, *, observations=False):
        self.targets = set(targets)
        self.selected = selected
        self.limit = limit
        self._outputs = {}
        self._remaining = OBSERVATION_BYTES if observations else None

    def output(self, run, name):
        try:
            return self._outputs[run, name]
        except KeyError:
            raise ProjectError(f'Cannot verify the original output {name} of run {run}. '
                               'Check for missing or damaged files.', 'stale') from None

    def has_observations(self):
        return any(item.observation_rows is not None for item in self._outputs.values())

    def verify(self, product, *, history=None):
        from . import builds, result_rows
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
            data = files[path] if (ref, name) in self.selected else None
            if name in results:
                source = result_rows.ValuesSource(bytes(files[path]))
                try:
                    if self._remaining is not None:
                        self._remaining -= len(source.raw)
                        if self._remaining < 0:
                            raise ProjectError('Selected results exceed 2 MiB. Inspect without observations '
                                               'and use the local result files.', 'unsupported')
                    rows = source.document['values']
                    self._outputs[run, name] = _Output(_observations(source), len(rows), data,
                                                       rows if self._remaining is not None else None)
                except (KeyError, TypeError, ValueError, RecursionError):
                    raise OSError('Invalid measurement output') from None
                if history is not None:
                    values, problem = builds.checked_results(history.project, source, product, outputs,
                                                             definitions=history.definitions)
                    if problem:
                        raise ProjectError(problem, 'stale')
                    history.measurements.load_verified(values, run)
            else:
                self._outputs[run, name] = _Output(leaves[path], data=data)


def committed_run(product):
    return bool(product['commit']) and not product['scratch'] and not product['adopted']


def _files(inspection, made, expected):
    """Use exactly the products status inspected under the project lock."""
    from . import step_outputs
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
            formats = step_outputs.formats(ref, product)
            for name, output in product['outputs'].items():
                path = os.path.join(product['directory'], output['path'])
                captured = inspection.files.output(product['run_id'], name)
                if not captured.sha256:
                    raise ProjectError(f'Check {key} output {name}. Replay requires regular files.', 'invalid')
                digests[name] = captured.sha256
                observations = captured.observation_rows is not None
                files.append({'target': ref, 'subject': subject, 'name': name, 'path': path,
                              'csv': formats.get(name) == 'csv', 'figure': formats.get(name) == 'svg',
                              'comparison': 'observations' if observations else 'bytes',
                              'run': product['run_id'], 'commit': product['commit'], 'sha256': digests[name]})
            runs[key] = {'run': product['run_id'], 'commit': product['commit'], 'files': digests}
    if {key: set(row['files']) for key, row in runs.items()} != expected:
        raise ProjectError('Missing current products. Review all subjects and rebuild.', 'stale')
    return runs, files


def _count_selections(items, runs):
    """Validate the portable selection without opening any omitted final products."""
    seen = set()
    for item in items:
        name, subject, metric, above = (item[k] for k in ('benchmark', 'subject', 'metric', 'above'))
        key = name, subject, metric, above
        if (not all(map(documents.is_name, (name, subject, metric)))
                or _key('benchmarks/' + name, subject) not in runs
                or not -sys.float_info.max <= above <= sys.float_info.max
                or key in seen or len(seen) >= operations.TARGET_LIMIT):
            raise ProjectError('Choose distinct counts with a cited benchmark subject, metric and finite limit.',
                               'invalid')
        seen.add(key)


def _record_counts(saved, checked, items, *, automatic=False):
    from . import assessment
    _count_selections(items, saved['runs'])
    _, totals = assessment.reviewed(checked.inspection, checked.plan, items,
                                    policies=False, allow_incomplete=automatic)
    measured = [dict(item, **total) for item, total in zip(items, totals) if total is not None]
    if measured:
        saved['counts'] = measured


@dataclass(frozen=True)
class _Evidence:
    receipt: dict
    checked: _Review
    page: dict | None
    count_notes: list


def capture_evidence(project, validation, final, *, table=None, trials=(), review=None, count_above=(),
                     automatic_counts=False):
    """Capture one receipt, plan and optional table from the same inspected products."""
    from . import builds, output_tables
    _targets(validation, final)
    capture = table_capture(validation, table) if table is not None else None
    checked = _review(project, validation, final, True, capture=capture)
    if checked.plan['counts']['build']:
        raise ProjectError('Plan and build the selected steps with recovery before recording evidence. '
                           'Preview with tu plan PROJECT TARGET --recover. Recovery may repeat training.', 'not-ready')
    runs, _ = _files(checked.inspection, checked.plan, checked.expected)
    page = output_tables.captured(checked.inspection, capture.selected, table, validate_all=True) if capture else None
    saved = _receipt(project, validation, final, checked.validation_inputs, checked.selected_inputs, runs)
    originals = {}
    if trials:
        if len(trials) > len(validation):
            raise ProjectError('Cite at most one trial per validation step.', 'invalid')
        selected = [builds.trial_product(project, run) for run in trials]
        refs = {product['reference'] for product in selected}
        if (len(refs) != len(selected) or not refs.issubset(validation)
                or any(not product['scratch'] or product['adopted'] or not product['reference'].startswith('steps/')
                       for product in selected)):
            raise ProjectError('Choose distinct working-file runs of the listed validation steps.', 'invalid')
        originals = _trial_records(checked, selected)
    # Finish the receipt before the study checksum or Markdown can depend on it.
    notes = []
    if count_above:
        _record_counts(saved, checked, count_above)
    elif automatic_counts:
        notes = _default_counts(saved, checked)
    if review is not None:
        from . import case_notes
        if case_notes.selection_record(saved, table, variables=review.get('variables', ())) != review:
            raise ProjectError('The selection, inputs or producing runs changed. Review the evidence again.', 'stale')
    return _Evidence(_finish_receipt(saved, originals), checked, page, notes)


def _receipt(project, validation, final, validation_inputs, all_inputs, runs):
    return {'format': 'tuldok_replay_v1', 'project': project.project_id, 'validation': validation, 'final': final,
            'validation_inputs': validation_inputs, 'all_inputs': all_inputs, 'runs': runs}


def evidence(project, validation, final, *, trials=(), count_above=()):
    return capture_evidence(project, validation, final, trials=trials, count_above=count_above).receipt


FENCE = '```tuldok-replay-v1'


COUNT_START = '<!-- tuldok-counts-v1 -->'
COUNT_END = '<!-- /tuldok-counts-v1 -->'


def _default_counts(saved, checked):
    from . import assessment
    if not any(ref.startswith('benchmarks/') for ref in checked.plan['targets']):
        return []
    items = assessment.objective_counts(checked.inspection, checked.plan)
    if not items:
        return ['No absolute upper limits declared. Select cases with `--count-above` if needed.']
    if len(items) > operations.TARGET_LIMIT:
        return ['No counts recorded because there are too many limits. Select fewer with `--count-above`.']
    _record_counts(saved, checked, items, automatic=True)
    notes = ['Automatic counts cover absolute upper limits only. Check relative and lower limits separately.']
    if len(saved.get('counts', ())) < len(items):
        notes.append('Some counts are unavailable because case measurements are incomplete or ambiguous.')
    return notes


def _count_table(saved):
    """Render the same receipt projection when writing and when checking a handoff."""
    if not saved.get('counts'):
        return []
    lines = [COUNT_START, '### Recorded cases strictly above each limit', '',
             '| Panel | Benchmark | Subject | Metric | Limit | Above / total |',
             '| --- | --- | --- | --- | ---: | ---: |']
    for item in saved['counts']:
        name = item['benchmark']
        panel = 'Final' if 'benchmarks/' + name in saved['final'] else 'Validation'
        lines.append(f"| {panel} | `{name}` | `{item['subject']}` | `{item['metric']}` | "
                     f"{item['above']} | {item['count']}/{item['cases']} |")
    return lines + ['', COUNT_END]


def _invalid_table():
    return ProjectError('The count table differs from the receipt. Regenerate the handoff.', 'invalid')


def extension_advice(validation, *, markdown=False):
    """Explain separate authoring paths using only the selected validation references."""
    layout = scripts.experiment_layout('NAME')
    module = layout['command'][-1]
    lines = [
        'Extending this study in parallel? After checking the original, run `tu experiment LABEL` '
        'once from the code root with a lowercase label. This creates a separate directory.',
        f"Use the returned `NAME` for the new validation definition. Keep your code in `{layout['model']}`, "
        f"tests in `{layout['test']}` and findings in `{layout['note']}` to avoid Git conflicts.",
    ]
    if any(ref.startswith('benchmarks/') for ref in validation):
        lines.append('Write the evaluator before previewing a new module. Choose a validation parent and run '
                     f'`tu vary PROJECT benchmarks/PARENT NAME --module {module} --preview`. '
                     "For a literal result name add `--replace 'OLD={benchmark.name}'`. "
                     'Check panel arguments and use `--description` if the inherited claim no longer applies.')
    if any(ref.startswith('steps/') for ref in validation):
        lines.append('To adapt a validation step, use `tu vary` with `--script alternative.py` '
                     f'or `--module {module}`.')
    if markdown:
        return lines
    return [line.replace('`', '') for line in lines]


def handoff(project, validation, final, variables=(), *, study=None, note=None, review=None, trials=(), count_above=()):
    """Draft a replay using recorded evidence. Never include local environment values or logs."""
    from . import case_notes
    filename = case_notes.note_path(note)
    benchmark = review is not None and review['format'] == operations.BENCHMARK_REVIEW_FORMAT
    if review is not None:
        if validation is not None or not study or 'view' in study or final:
            raise ProjectError('Use a review with the study fields alone, without targets or a view.', 'invalid')
        if review['project'] != project.project_id:
            raise ProjectError('Use a review from this project.', 'invalid')
        validation = review['validation']
        if benchmark:
            if variables or trials or count_above:
                raise ProjectError('Use the benchmark review without extra variables, trials or counts.', 'invalid')
            variables, count_above = review['variables'], review['count_above']
        else:
            study = dict(study, view=review['view'])
    if study is not None:
        case_notes.validate_study(study, final)
    elif note is not None:
        raise ProjectError('Supply the five study fields to name a study note.', 'invalid')
    if len(variables) > operations.TARGET_LIMIT or any(
            not local_inputs.valid_name(key) for key in variables):
        raise ProjectError('Use variable names only, without values.', 'invalid')
    view = study.get('view') if study else None
    captured = capture_evidence(project, validation, final, table=view, trials=trials, review=review,
                                count_above=count_above, automatic_counts=not benchmark)
    saved, checked = captured.receipt, captured.checked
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
    if final:
        lines.extend(['', '**Validation alone leaves the final comparison unchecked.**',
                      'For a complete replay, also check the unchanged frozen panel with `--include-final` '
                      'when authorized.'])
    if checked.inspection.files.has_observations():
        lines.extend(['', 'A matched benchmark result checks every unrounded observation row, '
                      'including unavailable entries. The receipt shares digests and producer IDs. Scores stay local.',
                      'For analysis, add `--json --observations` to the preview. Read `files[].values` '
                      'for matched benchmark results up to 2 MiB in total. Keep the JSON private.'])
    lines.extend(['', *extension_advice(validation, markdown=True)])
    for explanation in captured.count_notes:
        lines.extend(['', explanation])
    if saved.get('counts'):
        lines.extend(['', *_count_table(saved), '',
                      'Check the recorded counts on replay. The surrounding prose is unchecked.'])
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
                      'Only for authorized, unchanged replay, preview ' + files(final) + '.', '',
                      '```bash', preview + ' --include-final', '```', '',
                      'Check additional inputs and runtimes before adding `--build` to this preview.',
                      'Look for both `Validation matched` and `Final matched`. Check scientific criteria separately.'])
    else:
        lines.extend(['', 'This receipt covers validation only. It declares no final comparison.'])
    lines.extend(['', 'Preserve the listed inputs and shared files.',
                  'Recheck before staging new notes. If you edited tracked files in the source tree,',
                  'review and commit the changes before checking again.'])
    lines.extend(['', '### Original runs and file checks', '', block(FENCE, saved)])
    markdown = '\n'.join(lines)
    if len(markdown.encode('utf-8')) > operations.RECEIPT_LIMIT:
        raise ProjectError('Select fewer targets or use a separate JSON receipt.', 'invalid')
    return {'markdown': markdown}


def block(fence, value):
    return '\n'.join([fence, json.dumps(value, indent=2, sort_keys=True), '```', ''])


def _blocks(text, fences, *, report=False):
    """Scan once for the block types requested by this reader. Leave other prose alone."""
    blocks = {name: [] for name in fences}
    lines = iter(text.splitlines())
    table = None
    for line in lines:
        if line == COUNT_START:
            if table is not None:
                raise _invalid_table()
            table = [line]
            for row in lines:
                table.append(row)
                if row == COUNT_END:
                    break
            else:
                raise _invalid_table()
        elif line == COUNT_END:
            raise _invalid_table()
        elif line in blocks:
            content = []
            for body in lines:
                if body == '```':
                    break
                content.append(body)
            else:
                raise ValueError
            blocks[line].append(documents.decode('\n'.join(content)))
        elif report and line.strip().startswith('```tuldok-'):
            raise ValueError
    return blocks, table


def validate_citations(saved):
    """Require complete citations for verification. History can still diagnose missing records."""
    # A syntactically valid receipt can omit a target. Do not call that a complete handoff.
    targets = set(saved['validation'] + saved['final'])
    covered = set()
    for key, row in saved['runs'].items():
        ref, separator, subject = key.partition('#')
        benchmark = ref.startswith('benchmarks/')
        if (ref not in targets or benchmark != bool(separator) or (benchmark and not documents.is_name(subject))
                or not all(documents.is_name(name) for name in row['files'])):
            raise ProjectError('Check the receipt targets and output names.', 'invalid')
        covered.add(ref)
    if targets != covered:
        raise ProjectError('Missing target citations.', 'invalid')


def read_handoff(project_id, receipt, *extra, report=False):
    from . import case_notes
    try:
        if isinstance(receipt, bytes):
            receipt = receipt.decode('utf-8')
        if len(receipt.encode('utf-8')) > operations.RECEIPT_LIMIT:
            raise ValueError
        if not extra and receipt.lstrip().startswith('{'):
            saved, blocks, table = documents.decode(receipt), {}, None
        else:
            has_decision = report or any(marker in receipt for marker in case_notes.STUDY_FENCES)
            fences = case_notes.DECISION_FENCES if has_decision else extra
            blocks, table = _blocks(receipt, (FENCE, *fences), report=report)
            saved, = blocks.pop(FENCE)
        if not documents.validator('replay').is_valid(saved):
            raise ValueError
    except (ValueError, RecursionError):
        raise ProjectError('Use one intact handoff block or the original v1 JSON receipt.', 'invalid') from None
    validation, final = saved['validation'], saved['final']
    _targets(validation, final)
    if saved['project'] != project_id:
        raise ProjectError('Check the project and producing runs in the handoff.', 'invalid')
    _validate_trials(saved)
    _count_selections(saved.get('counts', ()), saved['runs'])
    if table is not None and table != _count_table(saved):
        raise _invalid_table()
    if any(blocks.get(marker) for marker in case_notes.STUDY_FENCES):
        blocks = case_notes.study_blocks(saved, blocks)
    return saved, blocks


def read_receipt(project_id, receipt):
    return read_handoff(project_id, receipt)[0]


def resume(project, receipt, include_final=False, *, followup=None, connect=None, table=None, from_plans=None,
           observations=False, report=False):
    if report and (followup is not None or table is not None or connect is not None
                   or from_plans is not None or observations):
        raise ProjectError('Check a report with optional final results only.', 'invalid')
    if observations and (followup is not None or table is not None or connect is not None):
        raise ProjectError('Inspect observations without a follow-up, table or runtime connection.', 'invalid')
    if from_plans is not None and connect:
        raise ProjectError('Inspect historical files without connecting a runtime.', 'invalid')
    return inspect_selected(project, from_plans, lambda plans: _resume(
        project, receipt, include_final, followup, connect, table, plans, observations, report))


def inspect_selected(project, from_plans, inspect):
    """Historical reads share a rollback boundary and never issue a build review."""
    if from_plans is None:
        return inspect(())
    with _history_read(project, from_plans):
        result = inspect(from_plans)
        return dict(result, from_plans=from_plans, plan=dict(result['plan']))


def _history_read(project, *selections):
    return _history_transaction(project, *selections, restore=False)


@contextmanager
def _history_transaction(project, *selections, restore):
    from psycopg.errors import InsufficientPrivilege, ReadOnlySqlTransaction
    valid = schema_match.validator(operations.HISTORY_PLANS).is_valid
    if not all(valid(plans) for plans in selections):
        raise ProjectError('Use distinct full local plan IDs from tu runs PROJECT --json.', 'invalid')
    # Only explicit restoration keeps a selection. All inspections roll back,
    # including when a caller already has an open transaction.
    try:
        with project._connection.transaction(force_rollback=not restore):
            yield
    except (InsufficientPrivilege, ReadOnlySqlTransaction):
        raise ProjectError('Historical inspection needs a local project database that allows temporary tables. '
                           'Check the profile or use ordinary resume.', 'blocked') from None


def _resume(project, receipt, include_final, followup, connect, table, from_plans, observations, report):
    from . import case_notes
    if table and table.get('saved') and (include_final or followup is not None):
        raise ProjectError('Use the saved view with its original validation study only.', 'invalid')
    if followup is not None:
        if include_final:
            raise ProjectError('A case follow-up covers validation only.', 'invalid')
        note, _ = case_notes.recorded(project.project_id, receipt)
        return case_notes.check_link(project, note, followup, connect=connect, table=table, from_plans=from_plans)
    if report:
        saved, study, case = case_notes.read_report(project.project_id, receipt)
        if case:
            return case_notes.inspect_case_report(project, case, saved)[0]
        if not include_final:
            table = {'saved': 'if-present'}
    else:
        saved, blocks = read_handoff(project.project_id, receipt)
        study = blocks.get(case_notes.STUDY_FENCE, {})
    if table and (use_view := table.get('saved')):
        offset = table.get('offset', 0)
        # Only a missing selection is optional. An invalid saved view is never retried as plain evidence.
        required = use_view is True or offset > 0
        if required or study:
            result = case_notes.inspect_study(project, saved, study, view=required or 'view' in study,
                                              offset=offset, connect=connect, from_plans=from_plans)
            return dict(**result, study=study)
        table = None
    return inspect_comparison(project, saved, include_final, study=study, connect=connect, table=table,
                              from_plans=from_plans, observations=observations)[0]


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
    from . import output_tables
    return FileCapture(targets, table_selection(targets, table), output_tables.byte_limit(table))


def inspect_comparison(project, saved, include_final, *, study, connect=None, table=None,
                       from_plans=(), observations=False):
    """Require the decoded study (empty for a bare receipt or case). Keep inspection inside this locked read."""
    from . import output_tables, run_lineage, step_outputs
    validate_citations(saved)
    validation, final = saved['validation'], saved['final']
    targets = validation + final if include_final else validation
    capture = table_capture(targets, table) if table is not None else FileCapture(targets, observations=observations)
    checked = _review(project, validation, final, include_final, runtime=connect() if connect else None,
                      capture=capture, from_plans=from_plans)
    result = _check_receipt(checked, saved, include_final, study)
    inspection = checked.inspection
    result.update(run_lineage.receipt_inputs(inspection, result['files']))
    if table is not None:
        if result['state'] == 'matched':
            result['table'] = output_tables.captured(inspection, capture.selected, table)
        else:
            for ref, output in capture.selected:
                if step_outputs.formats(ref, inspection.definitions[ref]['run']).get(output) != 'csv':
                    raise ProjectError('Choose a named CSV file from the selected step.', 'invalid')
            result['table'] = None
    return result, inspection


def _check_receipt(checked, saved, include_final, study, *, publications=None):
    validation, final = saved['validation'], saved['final']
    made, inspection = checked.plan, checked.inspection
    if checked.selected_inputs != saved['all_inputs' if include_final else 'validation_inputs']:
        raise ProjectError('Study inputs changed. Restore the reviewed definitions and code before replay.', 'stale')
    if prerequisites := study.get('prerequisites'):
        actual = local_inputs.prerequisites(made.input_bindings, prerequisites)
        if actual != prerequisites:
            raise ProjectError('Study prerequisites disagree with the plan. Regenerate the handoff.', 'stale')
        made['prerequisites'] = actual
        made['notes'].extend(local_inputs.advice(actual))
    selected = set(made['targets'])
    for key in saved['runs'].keys() - checked.expected.keys():
        if key.partition('#')[0] in selected:
            raise ProjectError(f'Unexpected citation for {key} in the handoff.', 'invalid')
    for key, outputs in checked.expected.items():
        if key not in saved['runs'] or set(saved['runs'][key]['files']) != outputs:
            raise ProjectError(f'Check the producing run and named files for {key} in the handoff.', 'invalid')
    options = {'publications': publications} if publications is not None else {}
    result, runs = _compare(inspection, made, checked.expected, saved['runs'], validation, final,
                            counts=saved.get('counts', ()), **options)
    # The selection can match even when a frozen final panel was left out.
    result['receipt_check'] = dict(inputs_sha256=checked.selected_inputs,
                                   all_files_matched=result['state'] == 'matched'
                                   and result['coverage']['final'] != 'omitted')
    if result['state'] == 'matched':
        if (study and not inspection.from_plans
                and all(check['state'] == 'matched' for check in result.get('count_checks', ()))):
            from . import case_notes
            hints = [name for name, kind in study.get('prerequisites', {}).items() if kind == 'author']
            review = case_notes.selection_record(dict(saved, runs=runs), None, variables=hints)
            if review:
                result['study_review'] = review
        # Historical selections can share a capture. Count only the selected outputs.
        total = 0
        for file in result['files']:
            if file['comparison'] == 'observations':
                output = inspection.files.output(file['run'], file['name'])
                total += output.observation_rows
                if output.values is not None:
                    file['values'] = output.values
        if total:
            result['receipt_check']['matched_observation_rows'] = total
    if matches := trial_matches(saved):
        result['trial_matches'] = matches
    return result


def compare_selections(project, saved, study, first, second):
    """Two isolated measurement sets over a single locked validation study."""
    from . import assessment, builds, run_lineage
    validate_citations(saved)
    targets = saved['validation']
    publications = assessment._HistoricalPublications()

    def verify(label):
        try:
            checked = _review_selection(inspection, targets, [], False)
            return _check_receipt(checked, saved, False, study, publications=publications)
        except ProjectError as exc:
            raise ProjectError(f'{label} selection. {exc}', exc.code, problems=exc.problems,
                               references=exc.references, files=exc.files) from exc

    with _history_read(project, first, second):
        if set(first) == set(second):
            raise ProjectError('Choose two different sets of local plans.', 'invalid')
        inspection = builds.Inspection(project, files=FileCapture(targets), from_plans=first)
        left = verify('First')
        history = run_lineage.Lineage(inspection)
        inspection.next_history(second)
        right = verify('Second')
        history.include(inspection)
        return _pair(first, second, left, right, history), inspection


def _pair(first, second, left, right, history):

    def key(file):
        return file['target'], file['subject'], file['name']

    def output(file):
        return {k: file[k] for k in ('run', 'commit', 'producer', 'state', 'sha256')}

    def side(plans, result):
        summary = dict(plans=plans, state=result['state'], assessments=result['assessments'])
        if 'count_checks' in result:
            summary['count_checks'] = result['count_checks']
        return summary

    # Each check requires the exact target, subject and output set from the same receipt.
    others = {key(file): file for file in right['files']}
    files, inputs = [], {}
    for a in left['files']:
        b = others[key(a)]
        if a['comparison'] != b['comparison']:
            raise ProjectError('The two builds use different comparison methods.', 'stale')
        if a['run'] != b['run'] and a['run'] not in inputs:
            inputs[a['run']] = history.between(a, b)
        files.append(dict(target=a['target'], subject=a['subject'], name=a['name'], comparison=a['comparison'],
                          expected=a['expected'], first=output(a), second=output(b), agree=a['sha256'] == b['sha256']))
    return dict(first=side(first, left), second=side(second, right), files=files, inputs=list(inputs.values()),
                agree=all(item['agree'] for item in files))


def _producer(citation, run, commit):
    """Compare identities within one target and subject, independently of output hashes."""
    if citation is None:
        return 'no-citation'
    if citation['run'] != run:
        return 'different-run'
    return 'cited-run' if citation['commit'] == commit else 'commit-conflict'


def _checked_producer(citation, run, commit):
    producer = _producer(citation, run, commit)
    if producer == 'commit-conflict':
        raise ProjectError(f"The receipt cites run {run} at a different commit. "
                           'Check the original receipt and local run history.', 'conflict')
    return producer


def pending_producers(inspection, saved):
    """Identify built validation runs in a partial plan without comparing any outputs."""
    found = {}
    validation = set(saved['validation'])
    for key, citation in sorted(saved['runs'].items()):
        ref, _, subject = key.partition('#')
        if ref not in validation:
            continue
        status = inspection.reproduction.get(ref, {})
        if subject:
            status = status.get('subjects', {}).get(subject, {})
        if status.get('state') != 'built':
            continue
        product = inspection.products[ref, subject]
        if not product['current'] or not committed_run(product) or status['run_id'] != product['run_id']:
            continue
        run, commit = product['run_id'], product['commit']
        found[key] = dict(run=run, commit=commit, producer=_checked_producer(citation, run, commit))
    return found


def study_history(project, saved):
    """Annotate local metadata without opening a product or inspecting other panels."""
    from . import builds
    plans = builds.build_history(project, saved['validation'])
    for plan in plans:
        for row in plan['runs']:
            citation = saved['runs'].get(_key(row['reference'], row['subject']))
            row['producer'] = _producer(citation, row['run'], plan['commit'])
    return plans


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


def _check_counts(counts, measured, targets):
    checks = []
    for index, item in enumerate(counts):
        total = measured[index] if measured else None
        if 'benchmarks/' + item['benchmark'] not in targets:
            state = 'omitted'
        elif total is None:
            state = 'unchecked'
        else:
            state = 'matched' if all(item[key] == value for key, value in total.items()) else 'different'
        checks.append(dict(recorded=item, measured=total, state=state))
    return checks


def _compare(inspection, made, expected, originals, validation, final, *, products=None, counts=(),
             publications=None):
    # Both panels share one plan. Until it is ready even built targets remain unchecked.
    from . import assessment
    coverage = dict(validation='unchecked', final='undeclared')
    if final:
        coverage['final'] = 'unchecked' if made['targets'] != validation else 'omitted'
    result = dict(plan=made, state='needs-build', files=[], validation=validation, final=final, coverage=coverage)
    runs = None
    if not made['counts']['build']:
        runs, files = _files(inspection, made, expected)
        for item in files:
            original = originals[_key(item['target'], item['subject'])]
            if products is None:
                item['producer'] = _checked_producer(original, item['run'], item['commit'])
            item['original'] = _original(original, item['name'], products)
            item['expected'] = original['files'][item['name']]
            item['state'] = 'matched' if item['sha256'] == item['expected'] else 'different'
        # _files enforces exact coverage of all declared names before comparison.
        differences = {item['target'] for item in files if item['state'] == 'different'}
        coverage['validation'] = 'different' if differences.intersection(validation) else 'matched'
        if coverage['final'] == 'unchecked':
            coverage['final'] = 'different' if differences.intersection(final) else 'matched'
        result.update(state='different' if differences else 'matched', files=files)
    matched = result['state'] == 'matched'
    options = {'publications': publications} if publications is not None else {}
    result['assessments'], measured = assessment.reviewed(inspection, made, counts if matched else (), **options)
    if counts:
        result['count_checks'] = _check_counts(counts, measured, made['targets'])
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
    files = {name: inspection.files.output(run, name).sha256 for name in sorted(names)}
    if not all(files.values()):
        raise ProjectError(f'Cannot verify the original outputs of {run}. Check for damage or directory outputs. '
                           'Use named regular files.', 'stale')
    return files


def _trial_records(checked, selected):
    from . import builds
    records = {}
    for product in selected:
        ref = product['reference']
        variables = builds.trial_inputs(checked.inspection, product)
        files = _trial_files(checked.inspection, product, checked.expected[ref])
        records[ref] = dict(target=ref, run=product['id'], scratch=product['scratch'],
                            variables=variables, files=files)
    return records


def _trial_binding(saved, ref, run):
    row = saved['runs'][ref]
    checksum = dependencies.fingerprint(['trial-match-v1', saved['project'], saved['validation_inputs'],
                                         ref, run, row['run'], row['commit'], row['files']])
    return dict(run=run, checksum=checksum)


def _finish_receipt(saved, originals):
    """Only the ID and its binding leave the private comparison. Keep the Git producer authoritative."""
    for ref, original in originals.items():
        if original['scratch']:
            row = saved['runs'][ref]
            if original['files'] != row['files']:
                raise ProjectError(f'Trial files differ for {ref}. Inspect check-trials before sharing.', 'stale')
            row['trial'] = _trial_binding(saved, ref, original['run'])
    if len(json.dumps(saved, indent=2)) > operations.RECEIPT_LIMIT:
        raise ProjectError('Select fewer steps to keep the receipt small.', 'invalid')
    return saved


def _validate_trials(saved):
    used = {row['run'] for row in saved['runs'].values()}
    for ref, row in saved['runs'].items():
        if 'trial' in row:
            run = row['trial']['run']
            if (ref not in saved['validation'] or not ref.startswith('steps/') or run in used
                    or row['trial'] != _trial_binding(saved, ref, run)):
                raise ProjectError('Check the original validation trial citations and regenerate the receipt.', 'invalid')
            used.add(run)


def trial_matches(saved):
    return {ref: dict(trial=row['trial']['run'], run=row['run'], commit=row['commit'], files=row['files'])
            for ref, row in saved['runs'].items() if 'trial' in row}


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


def check_trials(project, run=None, control=None, *, review=None, connect=None, cite_trials=False):
    """Compare local exploratory files with Git products. Never relabel a trial as committed."""
    from . import builds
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
    originals = _trial_records(checked, selected)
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
        saved = _receipt(project, targets, [], inputs, inputs, runs)
        result['receipt'] = _finish_receipt(saved, originals if cite_trials else {})
    return result
