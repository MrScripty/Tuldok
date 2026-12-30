# G37 · How much of the cost comes from reading CUDA counters?

## Before changing the reader

At 0a3c9c48 the logger needs four integers per CUDA device and phase.
The installed PyTorch 2.10.0+cu128 flattens and sorts the entire stats
tree in Python, including unrelated pools, with a recursive closure.
2.14.0+cpu also flattens and sorts. The public nested reader exposes
the same source data. Check whether bypassing this conversion helps
and how much time that could account for in [the two completed
sessions](https://github.com/MrScripty/Tuldok/pull/585).

Keep CUDA hidden. Replay all eight phase records through each installed
formatter with a stub returning prepared nested data. Exercise minimal
trees and expanded fixtures with the recorded counters plus unrelated
allocation, pool and event statistics. Time four reads per update.
Use Python 3.12, one CPU, one thread, 5 GiB memory and no swap. Alternate
which reader goes first and alternate source sessions independently of
order. Take 20 warmups then 200 timed pairs per shape on each build.
Include validation, exclude fixture creation, require exact agreement
with each recorded counter on every call. Require 10% lower median
time for expanded fixtures on both builds. Report minimal results,
paired differences and both orders. Compare with the measured cost of
a sampled decoder update. Do not infer actual GPU overhead from this
CPU isolation. Keep the original continuous targets unchanged.

Require one read per initialized CUDA device per sample and no forced
initialization, synchronization or peak resets. Keep the flat path for
bindings without the nested API. A malformed or failed read must
remain unavailable and never trigger a second observation. Check CPU
reports against the original decoder and combine with the proposed
storage changes in an isolated checkout. No CUDA workloads in this test.

## Results on 30 December 2026

1378b130 reads the public nested tree once and selects only the current
and peak totals for allocated and reserved bytes. The flat path remains
for bindings without that API. Tests include a changed second snapshot,
partial and invalid counters, a nondefault device, a private pool and
allocator failure. No second call on failure.

Both expanded cases exceeded the target. On the installed CUDA build
the median paired saving was **0.251 ms across four calls**. This is
small compared with the 12.682 ms median paired update difference in
the earlier continuous session. These fixtures cannot explain that
measurement. They use synthetic pool and event fields. They exclude
native counter collection, storage traversal, training and GPU work.

Median microseconds per group of four calls. Savings use paired
differences. The last two columns split the same differences by
which implementation ran first.

| Installed torch | Shape | Flat | Nested | Saved | Flat first | Nested first |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2.10.0+cu128 | Minimal | 25.62 | 8.60 | 17.07 | 16.46 | 17.52 |
| 2.10.0+cu128 | Expanded | 261.86 | 9.90 | 251.32 | 250.81 | 252.69 |
| 2.14.0+cpu | Minimal | 28.29 | 9.27 | 18.96 | 18.49 | 19.49 |
| 2.14.0+cpu | Expanded | 273.45 | 8.91 | 264.27 | 263.57 | 265.77 |

All 7,040 calls including warmups returned the expected readings.
The reduced CPU decoder reproduced the four original memory phases
with this change and again with [the storage change](https://github.com/MrScripty/Tuldok/pull/587)
at afa21301. Both checked 56 paired training updates. The isolated
combination passed 33 memory, logger, graph and decoder pilot tests.

## Reproduce

Use trusted checkouts and the original sessions from c3f5cf1b.
Repeat with each installed Python environment. The [reader](g37_replay.py)
stubs the two bindings for the native data source and the initialization
flag. It leaves the installed formatting function intact. Each
[timing pair](g37-timings.json) is flat then nested in nanoseconds.
The first entry in each array ran flat first. Other CPU tests shared
the host on separate cores.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
git show 0a3c9c48:tuldok_log/memory.py > "$WORK/previous.py"
git show "c3f5cf1b:$plan/g35-sessions.json" > "$WORK/g35.json"
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 6 \
  python "$plan/g37_replay.py" "$WORK/previous.py" "$WORK/g35.json"
```
