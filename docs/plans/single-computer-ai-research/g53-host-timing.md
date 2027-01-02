# G53 · Why did a decoder update take longer?

## Protocol before decomposing the timings

Elapsed forecasts on identical workloads have missed in both
directions. Check whether a calling thread waiting for CPU time
can account for most of a large change. A busy host alone cannot
establish this. Neither historical restart log has per-step scheduler
readings. Do not assign either of those misses a cause.

Use all 32 completed 50,563,072-parameter CPU fits in the local
paired-clocks-2027-01-01 archive. Keep the four code inventories
separate. Within each compare the two repeats of each engine and
activation mode. Require identical training inputs and scientific
fingerprints within each pair. Use the existing profile_decoder
window, from after warmup through the last update. A difference
of at least 15% of the faster window is large. Report all 16 pairs,
including missing counters. Orient from faster to slower. Attribute
a majority to recorded runnable wait only when the increase exceeds
half the elapsed difference. Also report the change in scheduled
runtime and the residual. Do not sum process CPU or system pressure
with these terms. These runs overlapped and used verification mode.
No engine ranking or independent replication claim.

## Controlled test

Can an ordinary trainer distinguish extra CPU work, deliberate sleep
and CPU competition with numeric readings in its existing training
log? Use a private project based on the quick byte decoder on CPU
with one math thread, BF16, seed 17, batch 2 and context 128. Use
four rotations of four 12-update blocks in the order ordinary,
extra CPU, sleep and competition. Add 25 ms of calling-thread
work or sleep per update. For competition run one bounded peer
on the same logical CPU during the block. Limit the process group
to one logical CPU and 4 GiB without swap, lower its priority and
hide CUDA. Keep checkpoints outside the measured update.

Discard the first two updates of every block for timing only.
Compare medians at identical block positions across rotations.
Require identical complete training traces, decoded weights and
checkpoint bytes across rotations. Require at least three of four
positions to distinguish each intervention from ordinary training.

* Extra CPU must add at least 18 ms of thread time.
* Sleep must add at least 18 ms of elapsed time outside thread CPU
  and measured runnable wait, with less than 10 ms of extra thread CPU.
* Competition must add at least 8 ms of runnable wait.

Read the metrics through Tuldok's existing training reader. Verify
missing and invalid counter handling, including a measured zero.
Measure the cost of reading clocks separately against 1% of an
ordinary update. Keep the probe optional. No automatic changes to
the forecast, workload, default logging or checkpoint key.
