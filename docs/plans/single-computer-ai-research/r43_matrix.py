"""Compare complete serial and overlapping reports across bounded failure cases."""

from pathlib import Path
import os
import tempfile
from unittest.mock import patch
from tuldok_log import checkpoints as cp
import json

count = 0
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    run = 'd' * 32
    items = []
    for step in range(1, 11):
        with patch.dict(os.environ, TULDOK_RUN_ID='foreign' if step == 6 else run):
            items.append(cp.publish(root, step, lambda f: f.write(bytes([step]) * step), compatibility='test'))
    for failures in [(), (10,), (9,), (10, 9), (10, 8, 4), (9, 7, 5, 3), tuple(range(1, 11))]:
        for item in items:
            (root / item.path).write_bytes(bytes([0 if item.step in failures else item.step]) * item.step)
        for limit in range(56):
            for threshold in [1, 4, 8, 10]:
                with patch.object(cp, '_AUDIT_BYTES', limit), patch.object(cp, '_PARALLEL_BYTES', threshold):
                    with patch.object(os, 'sched_getaffinity', return_value={4}):
                        a = cp.verify_recent(root, run)
                    b = cp.verify_recent(root, run)
                assert a == b and b['omitted'] == 2 and b['count'] == 10 and b['status'] == 'incomplete'
                budget = limit
                for row, item in zip(b['checkpoints'], items[::-1][:8], strict=True):
                    if item.step == 6:
                        status = 'wrong-run'
                    elif item.step > budget:
                        status = 'over-budget'
                    else:
                        budget -= item.step
                        status = 'invalid' if item.step in failures else 'verified'
                    expected = dict(step=item.step, status=status)
                    if status == 'verified':
                        expected.update(identity=item.identity, bytes=item.size)
                    assert row == expected
                count += 1
print(json.dumps(dict(cases=count, comparisons=count * 8)))
