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

## Results on 30 December 2026

Both timing targets missed. [All 21 launches](b48-starts.json)
reproduced the next three updates exactly. The median fell by 416.5 ms
through restore, a 9.83% reduction from sequential Tuldok. At step 27
the overlapped path took 0.53% longer than the direct control. The
table gives median seconds from process launch, excluding the first
three warmups.

| Method | Restored | Step 25 | Step 27 |
| --- | ---: | ---: | ---: |
| Sequential Tuldok | 4.236 | 6.308 | 10.063 |
| Overlapped Tuldok | 3.819 | 5.779 | 9.320 |
| Direct PyTorch | 3.729 | 5.589 | 9.271 |

The overlap path restored sooner than sequential Tuldok in all six
rotations. It reached step 27 sooner than direct PyTorch in three.
The Linux ten-second CPU pressure reading before timed launches ranged
from 11.50% to 26.62%. Other work included decoder qualification on
CPU 8. Peak RSS was 1,242,348 KiB. Treat this as a shared-host
observation. Startup varied even before choosing the restore method.
The results cannot isolate the effect of the digest thread or establish
a general competitive advantage. Direct PyTorch could also use this
technique. The control uses B33's sequential manifest and digest checks.

The [reader](../../../tuldok_log/checkpoints.py) keeps the selected
file pinned. Only verification can move to a second thread.
`prepare` runs on the caller while PyTorch creates the model,
optimizer and scheduler. The loader sees the stream only after setup,
digest verification and another check of the pinned file metadata.
Small files and single-CPU launches use sequential verification.
The example's compatibility key includes the trainer source. Keep
the matching original code and runtime to resume older studies.

## What changed in the reference?

[Eight fresh CPU fits](b48-decoder.json) each ran 48 updates of
the 50,563,072 parameter reference decoder. Both direct PyTorch and
Tuldok ran the standard and activation recomputation configurations
twice. Data, traces, weights, validation scores, 32-case rankings and
activation storage matched [B39](b39-decoder.json). The checkpoint
digest changed in each mode with the source-bound compatibility key.
Each new digest agreed across the two engines and both repeats.
Use these trials for correctness only. Other jobs ran concurrently.

The first source-history check failed. Reverting the trainer and
reader hashes alone reproduced the current main tree at ddeaf61a
but did not recover B39. That tree also includes the
[memory probe change](https://github.com/MrScripty/Tuldok/pull/552).
Replacing only these three hashes in the generated inventory recovered
the exact B39 digest. The registered record covers the full new tree,
including the memory probe. It says nothing about GPU measurement cost.

## Independent managed continuation

The [managed check](b48-continuation.json) paired decoder 936fe1cb
with the optional timing report in [PR 562](https://github.com/MrScripty/Tuldok/pull/562).
It reused the first uninterrupted direct fit from qualification.
Cancellation after step 26 took 0.871 seconds to reach exit. The last
two updates spanned 3.077 seconds in the parent log. Selection by
identity and by step gave identical reviews. The resumed trainer read
the step 24 checkpoint and repeated exactly those two updates. Setup
took 0.446 seconds, with another 0.449 seconds for restore. The first
new logged update arrived at 7.459 seconds from staging. This clock
includes staging, launcher startup and observation latency. It cannot
be compared directly with the timings above.

The parent commit supplied the original trainer. Separate committed,
staged and unstaged changes survived the build, and an ordinary plan
marked the modified trainer stale. Combined trace, final weights,
validation scores and case rankings matched the reference. Restoring
the original trainer for evaluation left zero builds in the final plan.

A [backup recovery](r19-recover-project.md) into an empty database
and project home retained all four run identities, the cancelled
parent and its checkpoint. The three products exported with lineage
were byte-identical. The child still reported the same restoration
and construction times. The new profile scheduled zero builds.
This is an automated same-machine recovery.

## Reproduction

Use CPython 3.12.3 with CPU PyTorch 2.14.0, NumPy 2.3.5 and the B1
CPU requirements, a fresh external directory OUT and a disposable
TULDOK_DATABASE_URL. Run from the checkout. For the optional display
of construction time include the reporting change in PR 562.
Use only locally produced, trusted checkpoints. With groups limited
to 4 GiB, swap disabled and at least 6 GiB available on disk, run

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
taskset -c 8 python -m scripts.benchmark_decoder_recompute "$OUT/qualification" --core 8 --verify-only
taskset -c 4,6 python -m scripts.benchmark_recovery "$OUT/recovery" --parallel-edits --by-step
taskset -c 4,6 python -m scripts.benchmark_decoder_restore "$OUT/starts" "$OUT/recovery/direct/products"
python -m unittest test_tuldok_byte_decoder test_tuldok_checkpoints \
  test_tuldok_decoder_benchmark test_decoder_restore_overlap
```

The recovery command above recreates the direct control. For the
recorded experiment the first standard L2 direct products were copied
before temporary-directory cleanup and supplied to the restore benchmark.
The managed check called the same interrupt, resume and trace checks
with that retained control and checked the trainer times against both
the service and CLI. The benchmark creates a private bytecode cache
during warmups and disables writes in the timed launches. Compare
the unrounded observations with the two limits in the protocol.
A different runtime or trainer source can invalidate the reference.
