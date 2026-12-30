# B48 · Can the decoder verify a checkpoint while constructing its trainer?

## Before implementation

At ddeaf61a the [B21 startup comparison](plan.md#b21-results-on-december-28-2026)
still spent 449 ms on restore after 715 ms constructing the trainer
with precompiled dependencies. [B33](b33-restart-progress.md) missed
the competitive restart target on the decoder. Test whether hashing
the selected checkpoint can run during independent model and optimizer
setup. Keep the exact receipt, compatibility, file pinning and digest
checks. Never deserialize unverified bytes. No fallback on corruption.
Keep the ordinary sequential reader and arbitrary serialization.
Check setup failure, changes during setup and single-CPU fallback.

Qualify the changed code with L2 verification on CPU, both modes and
engines. Check the original scientific fingerprints, rankings and
training settings. Require exact continuation against a direct fit
with the same new trainer, including a real cancellation during
parallel edits. Code-bound compatibility keys and checkpoint digests
may change. Preserve previous evidence and reject mismatched sources.

Time the standard decoder checkpoint at update 24 on CPUs 4 and 6
with one training thread, CUDA hidden, fresh Python interpreters and
a shared precompiled environment. Require the same next three updates
as the uninterrupted run for every method. Compare sequential Tuldok,
overlapped Tuldok and direct PyTorch with manifest and digest checking.
Use one warmup per method and all six orders once. Record launch
through restoration, step 25 and step 27, plus peak RSS. Stop if
any trace differs or trainer RSS exceeds 3 GiB. Bound each process
to 600 seconds. Use a 4 GiB group limit without swap. Record host
pressure and keep all runs, including misses.

Require 10% less median time through restoration than sequential
Tuldok to call the optimization effective. Require 10% less median
time to step 27 than direct PyTorch for a separate competitive win.
These are trainer timings on a shared host. They exclude project
selection and staging, and cannot establish an end-to-end advantage.
