"""Check quiet workspace reads in a disposable project. Choose the checkout with PYTHONPATH."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
from time import monotonic
from unittest.mock import patch

from tuldok_project import builds, dependencies, service, snapshot, store


def measure(folder, combined):
    actor = dict(kind='owner', scopes=['inspect'])
    reader = service.Service(folder)
    names = ('runs', 'build_requests', 'status', 'environments')
    output = {}

    def call(name, **args):
        return reader.call(name, args, actor)

    def individual(mode):
        values = {name: call(name) for name in (names[:2] if mode == 'activity' else names)}
        if mode != 'activity':
            result = call('summary', workspace='overview', known_view=key if mode == 'due' else '')
            if 'map' in result:
                values['map'] = result.pop('map')
                values['definitions'] = {'definitions': result.pop('definitions')}
            values['summary'] = result
        return values

    def refresh(mode):
        if not combined:
            return individual(mode)
        args = dict(workspace='overview', mode='inspect')
        if mode == 'activity':
            args.update(mode='activity', known_activity=first['activity_key'])
        if mode == 'due':
            args.update(known_view=key, known_sources=first['sources_key'])
        response = call('workspace_refresh', **args)
        if response['inspected'] != (mode != 'activity') or response['activity_key'] != first['activity_key']:
            raise ValueError('Unexpected activity or inspection.')
        return response['reads']

    try:
        expected = individual('force')
        key = expected['summary']['view_key']
        if combined:
            first = call('workspace_refresh', mode='inspect', workspace='overview')
            if first['reads'] != expected:
                raise ValueError('Opening differs from individual reads.')
        for mode in ('activity', 'due', 'force'):
            times = []
            for _ in range(5):
                start = monotonic()
                reads = refresh(mode)
                times.append(monotonic() - start)
                expected_names = set(expected)
                if mode == 'activity':
                    expected_names = set() if combined else set(names[:2])
                elif mode == 'due':
                    expected_names -= {'map', 'definitions'}
                if reads != {name: expected[name] for name in expected_names}:
                    raise ValueError('A project answer changed or is incomplete.')
            with patch.object(store, 'open_project', wraps=store.open_project) as opens, \
                    patch.object(snapshot, 'proposed', wraps=snapshot.proposed) as proposals, \
                    patch.object(builds, 'status', wraps=builds.status) as checks, \
                    patch.object(store, '_list_definitions', wraps=store._list_definitions) as definitions, \
                    patch.object(store, '_list_results', wraps=store._list_results) as files:
                refresh(mode)
            output[mode] = dict(seconds=times, median=median(times), opens=opens.call_count,
                                checks=checks.call_count, proposals=proposals.call_count,
                                definitions=definitions.call_count, files=files.call_count)
        # Opaque hints can change with their coverage. Check them within
        # each revision above, then compare all displayed data across versions.
        expected['summary'].pop('view_key')
        return dict(cases=output, answer=dependencies.fingerprint(expected))
    finally:
        reader.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder')
    parser.add_argument('--compare', type=Path, help='Measure combined reads against a control JSON file')
    args = parser.parse_args()
    if not os.environ.get('TULDOK_DATABASE_URL') or not os.environ.get('TULDOK_PROJECT_HOME'):
        parser.error('Use a disposable database and private store.')
    measured = measure(args.folder, args.compare is not None)
    if args.compare and json.loads(args.compare.read_text())['answer'] != measured['answer']:
        raise ValueError('Answers differ across revisions.')
    print(json.dumps(measured))
