"""Measure first and subsequent validation reads against B95 and both Python controls."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns
from unittest.mock import patch

import b93_replay as pilot
from b95_replay import previous
from tuldok_project import integrity, saved_matrix, snapshot, v1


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
    saved_matrix._paths.clear()
    current, first = check(v1, snapshot)
    repeat, after = check(v1, snapshot)
    assert current == repeat == original
    answer = pilot.compact(original)
    assert len(before) == len(first) == 5 and len(after) == 3

    def direct(*, prepared=False):
        data = pilot.inventory(root, pin)
        selection = ready if prepared else pilot.discover(repo, data)
        return pilot.direct(root, pin, data, selection)

    methods = dict(prior=lambda: pilot.compact(read(prior)), first=lambda: pilot.compact(read(v1)),
                   repeat=lambda: pilot.compact(read(v1)),
                   python=direct, prepared=lambda: direct(prepared=True))
    names = list(methods)
    # Each method appears equally often at each position and after each other method.
    orders = [tuple(names[(offset+i*stride) % 5] for i in range(5))
              for stride in range(1, 5) for offset in range(5)]
    if reverse:
        orders.reverse()
    times = {key: [] for key in methods}
    for order in [orders[0], *orders]:
        for k in order:
            cache._files.close()
            integrity._files.close()
            if k == 'first':
                saved_matrix._paths.clear()
            start = perf_counter_ns()
            actual = methods[k]()
            times[k].append(perf_counter_ns()-start)
            assert actual == answer, k
    return dict(answer=sha256(answer).hexdigest(), before=before, first=first, after=after, ns=times,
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
