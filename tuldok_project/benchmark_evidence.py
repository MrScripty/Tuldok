"""Read a benchmark's pinned result document and retained worst-output slices."""
import hashlib
import math
import os
import posixpath
import re
import sys

from . import documents, folder, inside_archive, inside_arrays
from .errors import ProjectError

RESULT_BYTES = 16 * 1024 * 1024
FIELDS_BYTES = 128 * 1024 * 1024
SHA256 = re.compile('[a-f0-9]{64}')


def _content(root, path, limit):
    inside_archive.address_parts(path, archives=0)
    *directories, name = path.split('/')
    try:
        fd = os.open(root, folder.DIRECTORY_FLAGS)
        try:
            for part in directories:
                child = os.open(part, folder.DIRECTORY_FLAGS, dir_fd=fd)
                os.close(fd)
                fd = child
            raw = folder.read(fd, name, limit)
        finally:
            os.close(fd)
    except (OSError, folder.Unsafe) as error:
        raise ProjectError(f'The retained benchmark evidence file is unavailable: {error}', 'not-found') from error
    return raw


def _snapshot(root, path, digest, limit):
    if not isinstance(digest, str) or not SHA256.fullmatch(digest):
        raise ProjectError('Retained benchmark evidence needs an exact SHA256.', 'invalid')
    raw = _content(root, path, limit)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ProjectError('The retained benchmark evidence SHA256 differs from the declared identity.', 'invalid')
    return raw


def _document(raw, result_format):
    try:
        result = documents.decode(raw)
        if result.get('format') != result_format:
            raise ProjectError('This retained benchmark result format is unsupported.', 'unsupported')
        for key in ('cases', 'subjects', 'results'):
            if not isinstance(result[key], list) or not all(isinstance(item, dict) for item in result[key]):
                raise ValueError(key)
        if not isinstance(result['suite'], dict) or not isinstance(result['suite'].get('id'), str):
            raise ValueError('suite')
    except (KeyError, ValueError, RecursionError) as error:
        raise ProjectError('The retained benchmark result has an invalid structure.', 'invalid') from error
    return result


def _indexed(rows, keys):
    indexed = {}
    for row in rows:
        identity = tuple(row.get(key) for key in keys)
        if any(not isinstance(value, str) or not value for value in identity) or identity in indexed:
            raise ProjectError('The result has a missing or duplicate subject or case ID.', 'invalid')
        indexed[identity] = row
    return indexed


def _score(row, metric):
    values = row.get('values')
    if not isinstance(values, dict) or metric not in values:
        raise ProjectError('The case does not declare a value or null for the ranking metric.', 'invalid')
    value = values[metric]
    if value is None:
        return None
    if type(value) not in (int, float) or not -sys.float_info.max <= value <= sys.float_info.max:
        raise ProjectError('The case has an invalid ranking metric value.', 'invalid')
    return value


def _archive(root, directory, fields):
    path = fields.get('path')
    inside_archive.address_parts(path, archives=0)
    if not path.endswith('.npz'):
        raise ProjectError('Retained field output must be an NPZ archive.', 'invalid')
    raw = _snapshot(root, posixpath.join(directory, path), fields.get('sha256'), FIELDS_BYTES)
    blob = inside_archive.Blob(memoryview(raw), ('benchmark-fields', fields['sha256']))
    return blob, inside_archive.archive(blob)


def _listed_components(archive, source):
    return [{'id': component, 'title': title} for component, title in source['components'].items()
            if all(f'{role}_{component}.npy' in archive.members for role in ('reference', 'predicted'))]


def _slice(blob, archive, component, plane):
    arrays = {}
    for role in ('reference', 'predicted'):
        name = f'{role}_{component}.npy'
        member = archive.members.get(name)
        if member is None:
            raise ProjectError(f'The retained fields do not contain {name}.', 'not-found')
        if member.size > FIELDS_BYTES:
            raise ProjectError(f'{name} exceeds the field read limit.', 'too-large')
        place = inside_archive.Place(name, 'file', parent=blob, member=member)
        header = inside_arrays.read_header(place)
        if header.problem or header.kind != 'f' or len(header.shape) != 3 or not all(header.shape):
            raise ProjectError(f'{name} must contain a nonempty 3D floating-point array.', 'invalid')
        data = place.blob()
        inside_arrays.check_length(data, header, name)
        arrays[role] = data, header
    shape = arrays['reference'][1].shape
    if arrays['predicted'][1].shape != shape:
        raise ProjectError('Prediction and reference shapes differ for this component.', 'invalid')

    index = [shape[0] // 2 if plane is None else plane, 0, 0]
    planes = {}
    for role, (data, header) in arrays.items():
        axes, _, rows, columns, stride, values = inside_arrays.slice_values(data, header, role, axes=[1, 2], index=index)
        planes[role] = values
    differences = [predicted - reference for predicted, reference in zip(planes['predicted'], planes['reference'])]
    finite = [v for values in planes.values() for v in values if math.isfinite(v)]
    return {'shape': shape, 'rows': rows, 'columns': columns, 'stride': stride, 'axes': axes,
            'axis': 0, 'index': index, 'mean_free': False,
            'range': [min(finite), max(finite)] if finite else None,
            'error_limit': max((abs(v) for v in differences if math.isfinite(v)), default=None),
            'reference_f32': inside_arrays.float32_base64(planes['reference']),
            'predicted_f32': inside_arrays.float32_base64(planes['predicted']),
            'error_f32': inside_arrays.float32_base64(differences)}


def current_product(project, name, definition, subject):
    """Resolve only named outputs from current builds, never a client-supplied path."""
    from . import builds

    selector = definition.get('evidence', {}).get('local')
    if not selector:
        raise ProjectError('This benchmark does not declare local evidence.', 'not-found')
    reference = 'benchmarks/' + name
    subject = subject or definition['subjects'][0]['name']
    status = builds.status(project, reproduction_targets=[reference], recover=True)
    entry = status.get(reference, {}).get('subjects', {}).get(subject, {})
    if entry.get('state') != 'built' or entry.get('scratch'):
        raise ProjectError(f'Build {reference} from committed code to inspect this subject.', 'stale')
    producer, output, owner = reference, selector.get('output'), subject
    if 'input' in selector:
        source = definition['run']['inputs'][selector['input']]
        producer, output, owner = source['from'], source['output'], ''
    for product in builds.products(project, producer):
        if (product['subject'] or '') != owner or product['scratch'] or product['adopted']:
            continue
        item = product['outputs'].get(output)
        if item and item['path'].endswith('.json'):
            return dict(directory=product['directory'], path=item['path'], run_id=product['run_id'],
                        benchmark=name, subject=owner)
    raise ProjectError('The current run has no matching local JSON output.', 'not-found')


def read(root, definition, *, result_sha256, code_root=None, subject=None, case=None, component=None, plane=None,
         product=None, local_sha256=None, retained_root=None):
    source = definition.get('evidence')
    if source is None:
        raise ProjectError('This benchmark declares no retained evidence.', 'not-found')
    if source['sha256'] != result_sha256:
        raise ProjectError('The benchmark now names a different retained result.', 'invalid')
    path = source['path']
    if not path.startswith('notes/benchmark-evidence/') or not path.endswith('.json'):
        raise ProjectError('Benchmark evidence must be a JSON document under notes/benchmark-evidence/.', 'invalid')
    if product is None:
        raw = _snapshot(root, path, source['sha256'], RESULT_BYTES)
    else:
        root, path = product['directory'], product['path']
        raw = _content(root, path, RESULT_BYTES)
        if component is not None and hashlib.sha256(raw).hexdigest() != local_sha256:
            raise ProjectError('The local result changed. Reload the case before reading a slice.', 'stale')
    result = _document(raw, source['result_format'])
    metric = source['metric']
    definitions = {item['name']: item for item in definition['subjects']}
    subjects = _indexed(result['subjects'], ('id',))
    cases = _indexed(result['cases'], ('id',))
    rows = _indexed(result['results'], ('subject', 'case'))
    expected = set(definitions)
    if product is not None:
        if result['suite']['id'] != product['benchmark']:
            raise ProjectError('The local result belongs to another benchmark.', 'invalid')
        if product['subject']:
            if subject is None:
                subject = product['subject']
            if product['subject'] != subject or subject not in definitions:
                raise ProjectError('The local result belongs to another subject.', 'invalid')
            expected = {subject}
    if expected != {name for name, in subjects} or any(
            (name,) not in subjects or (case_id,) not in cases for name, case_id in rows):
        raise ProjectError('The retained result subject or case identities differ from the benchmark.', 'invalid')

    if (case is not None or component is not None or plane is not None) and subject is None:
        raise ProjectError('Choose the exact subject for a retained case.', 'invalid')
    if (component is not None and case is None) or (plane is not None and component is None):
        raise ProjectError('Choose the exact case and component for a retained slice.', 'invalid')
    if subject is None:
        subject = next(iter(definitions), None)
    if subject not in definitions:
        raise ProjectError('There is no retained evidence for this subject.', 'not-found')
    ranked = []
    for (name, case_id), row in rows.items():
        if name == subject:
            score, failure = _score(row, metric['id']), row.get('failure')
            if failure is not None and not isinstance(failure, str):
                raise ProjectError('A retained failure must be a reason or null.', 'invalid')
            ranked.append({'id': case_id, 'score': score, 'failure': failure})
    direction = -1 if metric['worse'] == 'higher' else 1
    ranked.sort(key=lambda item: (item['score'] is None, direction * (item['score'] or 0), item['id']))
    if case is None and ranked:
        case = ranked[0]['id']
    if case is not None and (subject, case) not in rows:
        raise ProjectError('There is no retained evidence for this subject and case.', 'not-found')

    row = rows.get((subject, case), {})
    fields = row.get('fields')
    if fields is not None and (not isinstance(fields, dict) or type(fields.get('output')) is not int
                               or fields['output'] < 1):
        raise ProjectError('The result has an invalid retained output.', 'invalid')
    field_info = None
    if fields is not None:
        field_info = {'output': fields['output'], 'sha256': fields.get('sha256'), 'components': []}
        try:
            try:
                blob, archive = _archive(root, posixpath.dirname(path), fields)
            except ProjectError as error:
                if product is not None or not retained_root or error.code != 'not-found':
                    raise
                blob, archive = _archive(retained_root, posixpath.dirname(path), fields)
            field_info['components'] = _listed_components(archive, source)
        except ProjectError as error:
            if component is not None:
                raise
            field_info['problem'] = ('The original field is not stored here. Build and select local results to inspect regenerated fields.'
                                     if error.code == 'not-found' and product is None and source.get('local') else str(error))
    if component is not None:
        if field_info is None:
            raise ProjectError('This case has no retained field output.', 'not-found')
        if not any(component == field['id'] for field in field_info['components']):
            raise ProjectError('This case has no retained pair for the selected component.', 'not-found')
        return {'slice': _slice(blob, archive, component, plane)}

    replay = row.get('replay')
    if replay is None and product is None and case is not None and code_root is not None and source.get('case_replay'):
        values = {'{result}': os.path.relpath(os.path.join(root, path), code_root),
                  '{subject}': subject, '{case}': case}
        replay = {'working_directory': 'project code root',
                  'argv': [values.get(token, token) for token in source['case_replay']]}
    if replay is not None:
        replay_scope = 'case'
    else:
        replay = result.get('replay')
        replay_scope = 'benchmark' if replay is not None else None
    return {'subjects': [{'id': name, 'title': item.get('title', name)} for name, item in definitions.items()],
            'subject': subjects[(subject,)], 'recipe': definitions[subject].get('recipe'),
            'cases': ranked, 'case': cases.get((case,)), 'worst_case': ranked[0]['id'] if ranked and ranked[0]['score'] is not None else None,
            'metric': metric, 'axes': source['axes'], 'fields': field_info,
            'result_sha256': hashlib.sha256(raw).hexdigest(), 'run_id': product['run_id'] if product else None,
            'produced': result.get('produced'), 'git_commit': result.get('git_commit'), 'git_dirty': result.get('git_dirty'),
            'suite': result['suite']['id'], 'observations': row.get('values'),
            'replay': replay, 'replay_scope': replay_scope}
