"""Exploratory views of named CSV outputs, independent of assessed benchmark observations."""
import csv
from decimal import Decimal, InvalidOperation
import io

from . import builds, integrity, operations, table_controls
from .store import ProjectError

BYTES = 2 * 1024 * 1024
ROWS = 20_000
COLUMNS = 64
CELL = 1024


def names(reference, product):
    """One eligibility rule for run details, the baseline chooser and inspection."""
    if not reference.startswith('steps/') or not product:
        return []
    return [name for name, spec in product['outputs'].items()
            if spec['role'] == 'file' and spec['path'].lower().endswith('.csv')]


def sources(project, args):
    """Resolve the selected outputs under one project lock, without reading their files."""
    runs = {}
    selected = []
    for spec in (args, args.get('compare')):
        if not spec:
            continue
        key = spec['run']
        if key not in runs:
            runs[key] = builds.inspection_product(project, key)
        selected.append(source(runs[key], spec['output']))
    return selected


def source(run, name):
    if name not in names(run['reference'], run):
        raise ProjectError('Choose a named CSV file from a completed step run.', 'not-found')
    return run, name, run['outputs'][name]['path']


def captured(inspection, selections, args, *, validate_all=False):
    """Read the named step outputs collected by this comparison, without reopening any files."""
    selected = []
    for ref, name in selections:
        product = inspection.products[ref, '']
        selected.append(source(dict(product, id=product['run_id'], current=True), name))
    return inspect(selected, args, captured=inspection.files, validate_all=validate_all)


def _parse(raw):
    try:
        reader = csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True)
        columns = next(reader, [])
        if (not 1 <= len(columns) <= COLUMNS or len(set(columns)) != len(columns)
                or any(not name.strip() or len(name) > 200 or '\0' in name for name in columns)):
            raise ProjectError('Use a CSV header with 1 to 64 unique, nonempty names up to 200 characters.', 'invalid')
        rows = []
        for line, row in enumerate(reader, 2):
            if len(rows) >= ROWS:
                raise ProjectError('Preview a smaller output with at most 20,000 records.', 'unsupported')
            if len(row) != len(columns) or any(len(cell) > CELL or '\0' in cell for cell in row):
                raise ProjectError(f'Check CSV record {line} for missing or extra cells, NUL or text over 1024 '
                                   'characters.', 'invalid')
            rows.append(row)
        return columns, rows
    except (UnicodeError, csv.Error):
        raise ProjectError('Use a UTF-8 CSV with comma separators and valid quoting.', 'invalid') from None


def _read(selected, captured):
    tables = {}
    for run, _, _ in selected:
        key = run['id']
        if key in tables:
            continue
        names_by_path = {path: name for other, name, path in selected if other['id'] == key}
        if captured is not None:
            # Replay verified both bytes and file hashes in the same walk.
            try:
                files = {path: captured.data[key, name] for path, name in names_by_path.items()}
                digests = {path: captured.digests[key, name] for path, name in names_by_path.items()}
            except KeyError:
                raise ProjectError('The selected run changed. Review the current products again.', 'stale') from None
        else:
            digests = dict.fromkeys(names_by_path)
            try:
                files = integrity.verified_files(run['directory'], run['content_sha256'], names_by_path,
                                                  limit=BYTES, digests=digests)
            except ValueError:
                raise ProjectError('Choose a CSV no larger than 2 MiB.', 'unsupported') from None
            except OSError:
                raise ProjectError(f'Cannot verify the product of run {key}. Check the files or review a rebuild.',
                                   'stale') from None
        tables[key] = {path: (*_parse(raw), digests[path]) for path, raw in files.items()}
    result = []
    for run, name, path in selected:
        columns, rows, file_sha256 = tables[run['id']][path]
        meta = dict(run=run['id'], output=name, reference=run['reference'], columns=columns, rows=len(rows),
                    current=run['current'], scratch=run['scratch'], adopted=run['adopted'],
                    commit=run['commit'], content_sha256=run['content_sha256'], file_sha256=file_sha256)
        result.append((meta, rows))
    return result


def _keyed(table, key_name, names):
    meta, rows = table
    columns = meta['columns']
    if key_name in names or not {key_name, *names}.issubset(columns):
        raise ProjectError(f"Check the case ID and selected columns in {meta['reference']}.", 'invalid')
    key = columns.index(key_name)
    indices = [columns.index(name) for name in names]
    indexed = {}
    for line, row in enumerate(rows, 2):
        if not row[key].strip() or not all(row[i].strip() for i in indices):
            raise ProjectError(f"Missing case, reference, prediction or control at record {line} in {meta['reference']}.",
                               'invalid')
        if row[key] in indexed:
            raise ProjectError(f"Choose a unique case ID. Record {line} repeats one in {meta['reference']}.", 'invalid')
        indexed[row[key]] = tuple(row[i] for i in indices)
    return indexed


def _pairs(tables, spec, checks):
    names = [item['column'] for item in checks]
    if spec['truth'] in [*names, spec['prediction'], spec['baseline']]:
        raise ProjectError('Choose prediction and control columns distinct from the reference label.', 'invalid')
    current = _keyed(tables[0], spec['key'], [spec['truth'], spec['prediction'], *names])
    control = _keyed(tables[1], spec['key'], [spec['truth'], spec['baseline'], *names])
    for key in dict.fromkeys([*current, *control]):
        truth, prediction, *left = current.get(key, (None, None))
        reference, baseline, *right = control.get(key, (None, None))
        if truth is None or reference is None:
            outcome = 'unpaired'
        elif truth != reference:
            raise ProjectError(f'Conflicting reference labels for case {key!r}. Check the split and case IDs.',
                               'conflict')
        elif prediction == truth:
            outcome = 'both_correct' if baseline == truth else 'improved'
        else:
            outcome = 'regressed' if baseline == truth else 'both_wrong'
        if checks and outcome != 'unpaired':
            table_controls.observe_pair(checks, key, truth, left, right)
        yield [key, truth or reference, baseline, prediction, outcome]


def _summary(counts, spec):
    matched = sum(counts.values()) - counts['unpaired']
    baseline = counts['improved'] + counts['both_wrong']
    selected = counts['regressed'] + counts['both_wrong']
    return dict(columns={name: spec[name] for name in ('key', 'truth', 'baseline', 'prediction')},
                matched=matched, baseline_errors=baseline, selected_errors=selected,
                baseline_rate=baseline / matched if matched else None,
                selected_rate=selected / matched if matched else None)


def _percentage(value, name):
    try:
        number = Decimal(value)
    except InvalidOperation:
        number = None
    if number is None or not number.is_finite() or abs(number.adjusted()) > 308:
        raise ProjectError(f'Choose a finite fraction column for percentages. Check {name!r}.', 'invalid')
    if number and number.adjusted() < -6:
        return f'{number.scaleb(2):.4e}%'
    return f'{number:.4%}'


def _display(page, args, validate_rows):
    selection, percent = args['columns'], args.get('percent', [])
    columns = page['columns']
    if not set(selection).issubset(columns):
        raise ProjectError('Choose existing CSV columns for the saved view.', 'invalid')
    indices = [(columns.index(name), name, name in percent) for name in selection]
    # At handoff reject bad percentages on later pages without retaining formatted rows.
    for i, name, convert in indices:
        if convert:
            for row in validate_rows:
                _percentage(row[i], name)
    return dict(columns=selection, rows=[
        [_percentage(row[i], name) if convert else row[i] for i, name, convert in indices] for row in page['rows']])


def inspect(selected, args, *, captured=None, validate_all=False):
    if 'compare' not in args and ('outcome' in args or 'case' in args):
        raise ProjectError('Select both prediction columns before filtering cases.', 'invalid')
    tables = _read(selected, captured)
    source, rows = tables[0]
    baseline, columns, counts, summary = None, source['columns'], None, None
    controls = args.get('controls')
    if 'compare' in args:
        baseline = tables[1][0]
        counts = dict.fromkeys(operations.TABLE_OUTCOMES, 0)
        columns = ['case', 'reference', 'baseline', 'prediction', 'outcome']
        rows = []
        outcome, case = args.get('outcome'), args.get('case')
        checks = table_controls.agreement(controls['agreement'] if controls else ())
        for row in _pairs(tables, args['compare'], checks):
            counts[row[-1]] += 1
            if (outcome is None or row[-1] == outcome) and (case is None or row[0] == case):
                rows.append(row)
        summary = _summary(counts, args['compare'])
    offset = int(args.get('offset', 0))
    limit = int(args.get('limit', operations.TABLE_PAGE_SIZE))
    end = offset + limit
    page = dict(exploratory=True, source=source, baseline=baseline, columns=columns, counts=counts,
                summary=summary, rows=rows[offset:end], total=len(rows), offset=offset,
                previous=max(0, offset - limit) if offset else None, next=end if end < len(rows) else None)
    if controls:
        if 'compare' in args:
            page['controls'] = table_controls.paired(checks)
        else:
            limits = controls['limits']
            fields = list(dict.fromkeys(part['column'] for rule in limits
                                        for part in (rule, rule.get('fallback')) if part))
            index = _keyed(tables[0], controls['key'], fields)
            page['controls'] = table_controls.numeric(index, fields, limits)
    if 'columns' in args:
        page['display'] = _display(page, args, rows[end:] if validate_all else ())
    return page
