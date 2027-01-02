"""Measure initial verification and repeat lookups for two complete M15 products."""
from importlib import util
import json
from pathlib import Path
import sys
import threading
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

import m15_drift
from tuldok_project import integrity, saved_products


def timed(root, expected):
    start, cpu = perf_counter_ns(), process_time_ns()
    rows = saved_products.selected_pair(root, 'recipes/local', root, 'recipes/decoder')
    elapsed, work = perf_counter_ns() - start, process_time_ns() - cpu
    if rows != expected:
        raise ValueError('Selected runs changed.')
    return [elapsed, work]


def load(path):
    spec = util.spec_from_file_location('tuldok_project.prior', path)
    reader = util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    return reader


def measure(root, previous, order, bounded, combined):
    inventory = json.loads((root/'products.json').read_bytes())
    by_id = {item['run_id']: dict(item, project_id=inventory['project_id']) for item in inventory['products']}
    expected = [by_id[k] for k in (m15_drift.LOCAL, m15_drift.FULL)]
    methods = [('prior', load(previous)), ('candidate', integrity),
               ('bounded', load(bounded)), ('combined', load(combined))]
    rounds = [[(i+j) % 4 for j in (0, 1, 3, 2)] for i in range(4)] * 3
    if order == 'reverse':
        rounds.reverse()
    elif order == 'baseline':
        rounds = []
    elif order != 'forward':
        raise ValueError('Unknown timing order.')
    for n, indexes in enumerate([[0] if not rounds else range(4), *rounds]):
        records = {}
        for index in indexes:
            key, reader = methods[index]
            reader._files.close()
            reader._buffers = threading.local()
            with patch.object(saved_products, 'integrity', reader):
                records[key] = [timed(root, expected), timed(root, expected)]
        print(json.dumps(dict(order=order, round=n, times_ns=records)), flush=True)


if __name__ == '__main__':
    measure(Path(sys.argv[1]), *sys.argv[2:])
