"""Repeat B93 with a second trusted Tuldok checkout in place of explicit arguments."""
from hashlib import sha256
import importlib.util
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns
from unittest.mock import patch

import b93_replay as pilot
from tuldok_project import integrity, snapshot, v1


def previous(checkout):
    package = Path(checkout)/'tuldok_project/__init__.py'
    spec = importlib.util.spec_from_file_location('prior_project', package)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    from prior_project import integrity, snapshot, v1
    return integrity, snapshot, v1


def trial(repo, root, pin, old, reverse):
    cache, git, prior = old
    ready = pilot.discover(repo, pilot.inventory(root, pin))

    def read(client):
        return client.compare_saved_matrix(repo/'project', root, 'design.json', limit=5, expect_inventory=pin)

    def check(client, module):
        with patch.object(module, '_git', wraps=module._git) as calls:
            report = read(client)
        return report, [call.args[2] for call in calls.call_args_list]

    original, before = check(prior, git)
    current, after = check(v1, snapshot)
    assert current == original
    answer = pilot.compact(original)
    assert len(before) == 7 and len(after) == 5

    def direct(*, prepared=False):
        data = pilot.inventory(root, pin)
        selection = ready if prepared else pilot.discover(repo, data)
        return pilot.direct(root, pin, data, selection)

    methods = dict(prior=lambda: pilot.compact(read(prior)), candidate=lambda: pilot.compact(read(v1)),
                   python=direct, prepared=lambda: direct(prepared=True))
    orders = list(permutations(methods))
    if reverse:
        orders.reverse()
    times = {key: [] for key in methods}
    for order in [orders[0], *orders]:
        for k in order:
            cache._files.close()
            integrity._files.close()
            start = perf_counter_ns()
            actual = methods[k]()
            times[k].append(perf_counter_ns()-start)
            assert actual == answer, k
    return dict(answer=sha256(answer).hexdigest(), before=before, after=after, ns=times,
                medians_ms={k: round(median(v[1:])/1e6, 3) for k, v in times.items()})


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    prior, archive, clones = map(Path, sys.argv[1:])
    old = previous(prior)
    for reverse in (False, True):
        for key in (reversed(pilot.PINS) if reverse else pilot.PINS):
            report = trial(clones/key, archive/key/'lineage', pilot.PINS[key], old, reverse)
            print(json.dumps(dict(key=key, reverse=reverse, **report)), flush=True)
