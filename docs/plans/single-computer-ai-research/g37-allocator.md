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
