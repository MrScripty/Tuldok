# B67 · Where does a plume restart spend its time?

## Decision before new timings

In [B33](b33-restart-progress.md) the nine CPU plume resumes spent
2.56–5.72 ms restoring state but 1.46–2.54 seconds through update
603. The median Tuldok gap against the faster alternative was 10.7%.
Separate process launch, PyTorch imports, trainer import and setup,
engine preparation, state restoration and the three updates. Keep the
same endpoint, fresh interpreters, trusted input copies, checkpoint
formats and all integrity checks. Use the original generated trainer
and data. Recreate a new save at 600 per engine. Require exact agreement
through the interruption at 602. Use fresh disposable copies for each
launch. Keep copying outside the clock as in B33.

Warm up each engine once. Then use all six permutations of PyTorch,
Accelerate and Tuldok, one fresh process per method per round. Keep
all observations, including busy starts. On every launch require
identical next samples, learning rate, gradient norm and loss through
1200, final model, optimizer, schedule and random state equal to the
uninterrupted reference and detection of one-byte checkpoint damage
after training. Distinguish CPU seconds from elapsed time. Report the
median paired wall difference against each control and both phase
totals. Call a group dominant only when it exceeds half of the total
time in all three engines by median per-launch share, on both clocks.
Sum import and trainer construction for this test. Check whether the
B33 slowdown of at least 10% recurs. A competitive win requires at
least 10% less median time than the faster median control through 603.

Use CPU 4, one math thread, hidden CUDA, CPU PyTorch 2.14.0, Accelerate
1.16.0, Python 3.12, a private 4 GiB scope without swap, at least
3 GiB free on disk and 600 seconds per process. Record Linux CPU and
I/O pressure at launch. Retain raw traces. This measures the checkpoint
layers and does not time choosing the parent, staging, scheduling or
recovery after application loss. These are repeated timings of one fit.
