"""A bounded decision view of retained metadata and later attempts; never execution approval.

No logs, commands, environment values or local product paths are exported. Read
snapshots are observational, not an atomic promise about subsequent execution.
"""
import copy
import re

from . import run_states

FORMAT = 'tuldok_decision_review_v1'
_RUN = re.compile(r'[a-f0-9]{32}')
_COMMIT = re.compile(r'[a-f0-9]{40}')


class Refused(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _text(value, limit=2000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise Refused('invalid')
    try:
        value.encode('utf-8')
    except UnicodeError:
        raise Refused('invalid') from None
    if any(not c.isprintable() and c not in '\n\t' for c in value):
        raise Refused('invalid')
    return value


def _run_id(value):
    if not isinstance(value, str) or not _RUN.fullmatch(value):
        raise Refused('invalid-metadata')
    return value


def _commit(value, *, unbound=False):
    # Native scratch without Git and adopted output can record no revision as ''.
    if unbound and isinstance(value, str) and value == '':
        return None
    if value is not None and (not isinstance(value, str) or not _COMMIT.fullmatch(value)):
        raise Refused('invalid-metadata')
    return value


def _flag(value):
    if type(value) is not bool:
        raise Refused('invalid-metadata')
    return value


def _selection(reference, output, next_step):
    from . import documents
    parsed = documents.parse_reference(reference) if isinstance(reference, str) else None
    if not parsed or parsed[0] not in ('steps', 'recipes'):
        raise Refused('invalid-reference')
    _text(reference, 300)
    if output is not None:
        _text(output, 120)
    if next_step is not None:
        _text(next_step)
    return parsed[0]


def compose(reference, products, runs, *, output=None, next_step=None,
            expected_producer=None, expected_latest=None):
    """Project a bounded already-observed snapshot; not a public evidence importer.

    Products/runs must come from the selected profile's authoritative reads.
    This pure helper is for those adapters and tests, not saved report admission.
    """
    kind = _selection(reference, output, next_step)
    if not isinstance(products, list) or len(products) > 1 or not isinstance(runs, list) or len(runs) > 1:
        raise Refused('ambiguous-metadata')
    retained = {'state': 'absent', 'producer': None, 'output': None}
    producer = None
    if products:
        p = products[0]
        if not isinstance(p, dict) or p.get('reference') != reference or p.get('subject', '') != '':
            raise Refused('invalid-metadata')
        producer = _run_id(p.get('run_id'))
        declared_output = None
        if output is not None:
            spec = p.get('outputs', {}).get(output)
            roles = ('file', 'weights') if kind == 'recipes' else ('file',)
            if not isinstance(spec, dict) or spec.get('role') not in roles:
                raise Refused('output-not-found')
            declared_output = {'name': output, 'verification': 'not-read'}
        scratch, adopted = _flag(p.get('scratch')), _flag(p.get('adopted'))
        retained = {'state': 'recorded', 'producer': {
            'run': producer, 'commit': _commit(p.get('commit'), unbound=scratch != adopted),
            'scratch': scratch, 'adopted': adopted,
        }, 'output': declared_output}
    elif output is not None:
        raise Refused('output-not-found')
    latest = {'state': 'absent', 'run': None, 'commit': None, 'exit_status': None,
              'same_as_producer': False}
    latest_id = None
    if runs:
        r = runs[0]
        if (not isinstance(r, dict) or r.get('reference') != reference or r.get('subject', '') != ''
                or r.get('state') not in run_states.PERSISTED):
            raise Refused('invalid-metadata')
        latest_id = _run_id(r.get('id'))
        exit_status = r.get('exit_status')
        if exit_status is not None and (type(exit_status) is not int or not -2147483648 <= exit_status <= 2147483647):
            raise Refused('invalid-metadata')
        adopted = r['state'] == run_states.ADOPTED
        scratch = r.get('scratch')
        unbound = scratch is False if adopted else scratch is True
        latest = {'state': r['state'], 'run': latest_id, 'commit': _commit(r.get('commit'), unbound=unbound),
                  'exit_status': exit_status, 'same_as_producer': latest_id == producer}
    if latest_id is not None and latest_id == producer:
        recorded = retained['producer']
        if (latest['commit'] != recorded['commit'] or
                latest['state'] != (run_states.ADOPTED if recorded['adopted'] else 'succeeded')):
            raise Refused('stale')
    for expected, observed in ((expected_producer, producer), (expected_latest, latest_id)):
        if expected is not None and _run_id(expected) != observed:
            raise Refused('stale')
    relation = ('no-product' if producer is None else 'unknown' if latest_id is None else
                'retained-is-latest' if producer == latest_id else 'different-attempt')
    return {'format': FORMAT, 'reference': reference, 'retained': retained,
            'latest_attempt': latest, 'relation': relation,
            'input_check': {'state': 'not-requested'},
            'proposed_next_step': {'state': 'authored', 'text': next_step} if next_step is not None
                                  else {'state': 'absent', 'text': None},
            'scientific_verification': False,
            'notice': 'Recorded local metadata only; output bytes were not read or verified. '
                      'Input checks do not establish what a run consumed. Proposed actions are authored, '
                      'not approved or executed. Logs and environment are not included.'}


def _observe(call, reference):
    products = call('products', reference=reference)['products']
    # Product listing may include benchmarks; steps and recipes have no subjects.
    runs = call('runs', reference=reference, limit=1)['runs']
    return copy.deepcopy(products), copy.deepcopy(runs)


def _read(call, reference, **options):
    _selection(reference, options.get('output'), options.get('next_step'))
    first = _observe(call, reference)
    result = compose(reference, *first, **options)
    second = _observe(call, reference)
    # Only exported fields decide currentness; secret argv/log changes are not disclosed.
    if compose(reference, *second, **options) != result:
        raise Refused('stale')
    return result


def read_project(project, reference, **options):
    """Service adapter: caller already owns its ordinary read lock/project scope."""
    from . import builds

    def call(operation, **arguments):
        if operation == 'products':
            return {'products': builds.products(project, **arguments)}
        return {'runs': builds.runs(project, **arguments)}
    return _read(call, reference, **options)


def read(project, reference, *, output=None, input_check=None, next_step=None,
         expected_producer=None, expected_latest=None):
    """Trusted local Python adapter using only existing inspect operations.

    input_check is an explicit local selection, never a precomputed check result.
    The GUI/service adapter intentionally does not accept filesystem selections.
    """
    options = dict(output=output, next_step=next_step, expected_producer=expected_producer,
                   expected_latest=expected_latest)
    result = _read(project.call, reference, **options)
    if input_check is not None:
        if (not isinstance(input_check, dict) or set(input_check) -
                {'directory', 'rule', 'comparison_path', 'membership', 'csv_membership'}
                or not {'directory', 'rule'} <= set(input_check)):
            raise Refused('invalid-input-selection')
        from . import decision_rule, snapshot, folder
        try:
            checked = decision_rule.read(input_check['directory'], input_check['rule'],
                                        **{k: v for k, v in input_check.items() if k not in {'directory', 'rule'}})
        except (ValueError, OSError, RecursionError, snapshot.SnapshotError, folder.Unsafe) as error:
            result['input_check'] = {'state': 'refused', 'reason': getattr(error, 'reason', 'input-check-refused')}
        else:
            result['input_check'] = {'state': 'checked', 'result': checked,
                                     'run_association': 'not-established'}
        if _read(project.call, reference, **options) != {**result, 'input_check': {'state': 'not-requested'}}:
            raise Refused('stale')
    return result
