"""Replay allocator snapshots with CUDA hidden and actual PyTorch formatting code."""
import importlib.util
import json
import os
from pathlib import Path
import sys
from time import perf_counter_ns
from unittest.mock import patch

if os.environ.get('CUDA_VISIBLE_DEVICES') != '' or not __debug__:
    raise RuntimeError('Hide CUDA and enable assertions before running this check.')

import torch  # noqa: E402
from tuldok_log import memory  # noqa: E402


def fixture(record, expanded):
    stats = {name: {'all': {'current': record[name], 'peak': record['peak_' + name]}}
             for name in ('allocated_bytes', 'reserved_bytes')}
    if expanded:
        for name in ('allocation', 'allocated_bytes', 'segment', 'active', 'active_bytes',
                     'inactive_split', 'inactive_split_bytes', 'requested_bytes', 'reserved_bytes'):
            counters = stats.setdefault(name, {})
            for pool in ('all', 'small_pool', 'large_pool'):
                counts = counters.setdefault(pool, {'current': 12, 'peak': 16})
                counts.update(allocated=counts['peak'], freed=counts['peak'] - counts['current'])
        stats.update(num_alloc_retries=0, num_ooms=0, num_sync_all_streams=0, num_device_alloc=1)
    return stats


def measure(records, readers, expanded):
    data = [[fixture(record, expanded) for record in session] for session in records]
    calls = 0

    def read(device):
        nonlocal calls
        assert device == 'cuda:0'
        calls += 1
        return snapshot

    # The flat function resolves its nested reader in torch.cuda.memory.
    # Replace that binding and the exported alias. Leave the formatter intact.
    with (patch.object(torch.cuda, 'is_initialized', lambda: True),
          patch.object(torch.cuda.memory, 'memory_stats_as_nested_dict', read),
          patch.object(torch.cuda, 'memory_stats_as_nested_dict', read)):
        pairs = []
        for index in range(220):
            times = [None, None]
            session = (index // 2) % 2
            for mode in (index % 2, 1 - index % 2):
                reader = readers[mode]
                outputs = []
                start = perf_counter_ns()
                for snapshot in data[session]:
                    outputs.append(reader(torch, 'cuda:0'))
                times[mode] = perf_counter_ns() - start
                assert outputs == records[session]
            if index >= 20:
                pairs.append(times)
    assert calls == 220 * 2 * 4
    return pairs


if __name__ == '__main__':
    assert not torch.cuda.is_initialized()
    spec = importlib.util.spec_from_file_location('tuldok_log.previous', sys.argv[1])
    previous = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    sessions = json.loads(Path(sys.argv[2]).read_bytes())['sessions']
    records = [[s['devices']['cuda:0']['allocator'] for s in run['memory_report']['samples']]
               for run in sessions if run['state'] == 'succeeded']
    assert len(records) == 2 and all(len(group) == 4 for group in records)
    readers = [previous._allocator, memory._allocator]
    results = {name: measure(records, readers, expanded) for name, expanded in [('minimal', False), ('expanded', True)]}
    assert not torch.cuda.is_initialized()
    print(json.dumps(dict(torch=torch.__version__, **results), separators=(',', ':')))
