"""Exploratory views of named CSV outputs, independent of assessed benchmark observations."""
import csv
from decimal import Decimal, InvalidOperation
import io

from . import operations, step_outputs, table_controls
from .errors import ProjectError

ROWS = 20_000
PREVIEW_ROWS = 250_000
PREVIEW_BYTES = 32 * 1024 * 1024
COLUMNS = 64
CELL = operations.TABLE_CELL_SIZE


def captured(inspection, selections, args, *, validate_all=False):
    """Read the named step outputs collected by this comparison, without reopening any files."""
    selected = []
    for ref, name in selections:
        product = inspection.products[ref, '']
        selected.append(step_outputs.source(dict(product, id=product['run_id']), name, 'csv'))
    return inspect(selected, args, captured=inspection.files, validate_all=validate_all)


def _preview(args):
    return not any(key in args for key in ('compare', 'columns', 'controls'))


def byte_limit(args):
    return PREVIEW_BYTES if _preview(args) else step_outputs.BYTES


def _lines(stream):
    # Bound malformed lines before csv.reader can expand millions of empty cells.
    # Allow 64 quoted cells of escaped quotes, delimiters and a final CRLF.
    limit = (2*CELL + 3)*COLUMNS + 2
    while line := stream.readline(limit+1):
        if len(line) > limit:
            raise ProjectError('Check CSV column count and cell lengths.', 'invalid')
        limit -= len(line)
        yield line


def _rows(stream):
    # A record can contain many quoted newlines. Reset the budget only between records.
    while (row := next(csv.reader(_lines(stream), strict=True), None)) is not None:
        yield row


def _records(raw, limit):
    try:
        with io.TextIOWrapper(io.BytesIO(raw), encoding='utf-8-sig', newline='') as stream:
            reader = _rows(stream)
            columns = next(reader, [])
            if (not 1 <= len(columns) <= COLUMNS or len(set(columns)) != len(columns)
                    or any(not name.strip() or len(name) > 200 or '\0' in name for name in columns)):
                raise ProjectError('Use a CSV header with 1 to 64 unique, nonempty names up to 200 characters.', 'invalid')
            yield columns
            for line, row in enumerate(reader, 2):
                if line-1 > limit:
                    raise ProjectError(f'Preview a smaller output with at most {limit:,} records.', 'unsupported')
                if len(row) != len(columns) or any(len(cell) > CELL or '\0' in cell for cell in row):
                    raise ProjectError(f'Check CSV record {line} for missing or extra cells, NUL or text over 1024 '
                                       'characters.', 'invalid')
                yield row
    except (UnicodeError, csv.Error):
        raise ProjectError('Use a UTF-8 CSV with comma separators and valid quoting.', 'invalid') from None


def _parse(raw):
    records = _records(raw, ROWS)
    return next(records), list(records)


def _read(selected, captured):
    for source, (columns, rows) in step_outputs.read(selected, _parse, captured=captured):
        yield dict(source, columns=columns, rows=len(rows)), rows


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


def _predicate(columns, conditions):
    """Select physical rows in file order. Repeated examples stay separate."""
    matches, differences = [], []
    for rule in conditions:
        name = rule['column']
        if name not in columns or ('different_from' in rule and rule['different_from'] not in columns):
            raise ProjectError('Choose existing CSV columns to filter rows.', 'invalid')
        index = columns.index(name)
        if 'value' in rule:
            matches.append((index, rule['value']))
        else:
            if name == rule['different_from']:
                raise ProjectError('Choose two different columns to compare values.', 'invalid')
            differences.append((index, columns.index(rule['different_from'])))

    def accept(row):
        return (all(row[i] == value for i, value in matches)
                and all(row[i] != row[j] for i, j in differences))
    return accept


def _scan(raw, args, offset, end):
    records = _records(raw, PREVIEW_ROWS)
    columns = next(records)
    accept = _predicate(columns, args['where']) if 'where' in args else None
    page = []
    count = total = 0
    for row in records:
        count += 1
        if accept is None or accept(row):
            if offset <= total < end:
                page.append(row)
            total += 1
    return columns, count, total, page


def _page(source, baseline, columns, counts, summary, rows, total, offset, limit):
    end = offset + limit
    return dict(exploratory=True, source=source, baseline=baseline, columns=columns, counts=counts,
                summary=summary, rows=rows, total=total, offset=offset,
                previous=max(0, offset - limit) if offset else None, next=end if end < total else None)


def inspect(selected, args, *, captured=None, validate_all=False):
    if 'compare' not in args and ('outcome' in args or 'case' in args):
        raise ProjectError('Select both prediction columns before filtering cases.', 'invalid')
    offset = int(args.get('offset', 0))
    limit = int(args.get('limit', operations.TABLE_PAGE_SIZE))
    end = offset + limit
    if _preview(args):
        def scan(raw):
            return _scan(raw, args, offset, end)
        (meta, (columns, count, total, rows)), = step_outputs.read(
            selected, scan, captured=captured, limit=byte_limit(args))
        return _page(dict(meta, columns=columns, rows=count), None, columns, None, None,
                     rows, total, offset, limit)
    tables = list(_read(selected, captured))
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
    page = _page(source, baseline, columns, counts, summary, rows[offset:end], len(rows), offset, limit)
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
