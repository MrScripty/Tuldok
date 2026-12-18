"""Count locked service work for a timer sequence observed in the browser."""
import argparse
from collections import Counter
import json
import os
import sys
from time import monotonic

from tuldok_project import builds, integrity, result_rows, results, service, snapshot, store


def measure(folder, operations, *, conditional=False):
    """Trace reads on a local study. Exclude progress for a specific live run."""
    functions = (store.open_project, store.Project._create_schema, store._list_definitions,
                 store._list_results, builds.status, integrity.tree_digest, snapshot.proposed,
                 result_rows.measurement_digest, result_rows.file_texts, results.write_results)
    tracked = {f.__code__: f.__name__ for f in functions}
    calls = Counter({f.__name__: 0 for f in functions})

    def observe(frame, event, _):
        if event == 'call' and frame.f_code in tracked:
            calls[tracked[frame.f_code]] += 1

    reader = service.Service(folder)
    actor = dict(kind='owner', scopes=['inspect'])
    arguments = {}
    try:
        if conditional:
            first = reader.call('summary', dict(workspace='overview', known_view=''), actor)
            arguments = dict(workspace='overview', known_view=first['view_key'])
            if 'status' in operations:
                reader.call('status', {}, actor)
        start = monotonic()
        sys.setprofile(observe)
        for name in operations:
            answer = reader.call(name, arguments if name == 'summary' else {}, actor)
            if conditional and name == 'summary' and (
                    'map' in answer or 'definitions' in answer or answer.get('view_key') != arguments['known_view']):
                raise ValueError('The workspace changed during the inspection.')
        elapsed = monotonic() - start
    finally:
        sys.setprofile(None)
        reader.close()
    return dict(operations=operations, calls=calls, seconds=round(elapsed, 3))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder')
    parser.add_argument('--conditional', action='store_true')
    parser.add_argument('operations', nargs='+', choices=['summary', 'status', 'build_requests', 'environments', 'runs'])
    args = parser.parse_args()
    if not os.environ.get('TULDOK_DATABASE_URL') or not os.environ.get('TULDOK_PROJECT_HOME'):
        parser.error('Use a disposable database and private store.')
    print(json.dumps(measure(args.folder, args.operations, conditional=args.conditional)))
