"""Check that G47 preserves admission and running decisions using artificial measurements."""

from collections import Counter
from importlib import util
from itertools import product
import os
import sys
from types import SimpleNamespace
from unittest.mock import patch

from tuldok_project import gpu_guard as new

if not __debug__:
    raise SystemExit("Enable assertions to check admission.")
spec = util.spec_from_file_location("tuldok_project.previous_guard", sys.argv[1])
old = util.module_from_spec(spec)
spec.loader.exec_module(old)
MiB = new.MIB
sizes = [
    0,
    1,
    44 * MiB,
    64 * MiB,
    64 * MiB + 1,
    84 * MiB,
    128 * MiB,
    128 * MiB + 1,
    646 * MiB,
]
count = Counter()


def test(module, free, utilization, compute, running):
    monitor = module.Monitor(
        dict(reserve_mib=6144, limit_mib=4608, background_mib=128), None
    )
    if running:
        monitor.background = {pid: 15 for pid, _ in compute}
    probe = SimpleNamespace(
        read=lambda: (24463 * MiB, free * MiB, utilization, compute)
    )
    try:
        monitor.sample(probe, running=running)
    except module.Stop as error:
        state = error.code
        if module is new:
            if not running and state == "background":
                sizes = [used for pid, used in compute]
                assert error.background == dict(
                    client_count=len(sizes),
                    largest_client_bytes=max(sizes),
                    excess_bytes=sum(sizes) - 128 * MiB,
                )
            else:
                assert error.background is None
    else:
        state = "passed"
    return state, monitor.report


with (
    patch.object(new.launcher, "process_status", return_value=(15, False)),
    patch.object(new.time, "sleep"),
    patch.object(new.os, "stat", return_value=SimpleNamespace(st_uid=os.getuid())),
):
    for a, b, free, busy, running in product(
        sizes,
        sizes,
        [6143, 6144, 10751, 10752, 22000],
        [0, 10, 11, 20, 21, 96, None],
        [True, False],
    ):
        rows = [[pid, n] for pid, n in ((123, a), (234, b)) if n]
        actual = test(new, free, busy, rows, running)
        assert actual == test(old, free, busy, rows, running)
        count[running, actual[0]] += 1
print(sum(count.values()), count)
