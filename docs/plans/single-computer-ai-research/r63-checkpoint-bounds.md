# R63 · Bound checkpoint reads when a file keeps growing

## Decision before implementation

At 4d86f8aa the recent audit charges only recorded bytes. Restore,
publication and private staging still hash to EOF. Serial staging
can copy to EOF even after verifying the receipt. A separate writer
can extend the file without taking a lock.

Append a finite tail after the initial size check, including between
verification and a serial copy. Measure bytes consumed per pass and
left in a failed destination. Require rejection before a trainer sees
the changed state or a new receipt is issued. Cap each digest and copy
at the recorded size, or the flushed size after serialization for a
new save. Preserve exact digests, separate readback, short reads,
truncation checks, lock release, thread fallback and parallel reads.
Do not change the wire format or limit a trainer's serialization.

Repeat the fault on disposable decoder and plume states. Require exact
agreement with B48 updates 25 through 27 in R43, and all 600 remaining
updates and final state in a B68 plume recovery with damaged step 602.
Use CPU PyTorch, hidden CUDA, one math thread, a 4 GiB scope without
swap and verified private sources. Check the checkpoint, restart and
decoder regression suites. These are safety and continuation checks.
Measure no competitive timing advantage here.
