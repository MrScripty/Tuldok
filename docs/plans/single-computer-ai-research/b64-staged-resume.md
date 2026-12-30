# B64 · How long until the decoder makes progress after staging?

## Questions and decision rules

At 2a10bdf3 the restart comparisons exclude copying a checkpoint into
private storage. The [first allocation trial](https://github.com/MrScripty/Tuldok/pull/606)
also omits Accelerate. Test whether the empty decoder still gains 10%
on **median time through update 27 including staging**, compared with
ordinary Tuldok. To claim a competitive improvement require 10% less
time than the fastest median of four controls. Keep the two decisions
separate. Report restoration, first repeat, catch-up and first new
update with and without staging, all rounds, CPU and I/O pressure
and peak trainer RSS.

Use the trusted [B48](b48-restore-overlap.md) 50.56M CPU decoder
at update 24, including the generated source files and reference
trace, on CPUs 4 and 6 with one math thread, CUDA hidden and
Accelerate 1.16.0. Retain the checkpoint identity checks. Convert
the same state to Accelerate format once outside timing. Verify
the model, optimizer, scheduler, RNG, key and step across conversion
and at update 27. Compare steps 25–27 exactly against the original
uninterrupted trace. Stop on any difference, peak trainer RSS above
3 GiB, or a child timeout of 600 seconds. Use a 4 GiB scope without
swap and a fresh Python process per launch with shared bytecode.

Use ordinary and empty allocation on **each** of managed, direct
PyTorch and Accelerate. Materialize the empty model on CPU from meta
before constructing AdamW. Keep strict loading, RNG restoration and
the original trainer for all methods. For managed launches start
the clock before receipt inspection, stage a separate verified
checkpoint with the production copy routine and resume from that
copy using overlapped setup. The two external readers use verified
manifests in place. Supply the same selected source to everyone.
Exclude discovery, admission, full project launch, later publication
and post-timing fingerprinting. This measures a specific recovery task
and cannot establish an end-to-end researcher advantage by itself.

Warm each method once. Use the Williams order 0 1 5 2 4 3 and its
five rotations by method number. Keep every observation on this
shared workstation, including busy starts. Use no pressure filter
for this comparison. Keep it separate from the quiet-start repeat.
Require a timed pass on all six methods in each of the six rounds.

## Results on 30 December 2026

Both thresholds missed. Empty allocation reduced the Tuldok median
through step 27 by **1.84%**. It took **7.49% longer** than Accelerate
with empty allocation, the fastest control. The fastest control
finished sooner in all six measured rounds. Keep ordinary construction
in the example. A change to allocation alone cannot be justified by
this comparison.

All [42 launches](b64-results.json) matched the original three steps
and agreed on the six final state fingerprints. Those fingerprints
also matched the first allocation experiment at ef1f6dc3. The
Accelerate conversion preserved the same six components at step 24.
Peak trainer RSS was 1,243,204 KiB. Across measured launches the
ten-second CPU pressure ranged from 0.06% to 17.80% and I/O pressure
from 3.06% to 7.49%. Treat these as repeated measurements on one host.

Median seconds including the verified copy where used follow.
Step 25 repeats work, 26 catches up and 27 makes new progress.
Each total uses that launch's own staging time before taking medians.

| Method | Copy | Restored | Step 25 | Step 26 | Step 27 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tuldok | 0.451 | 2.741 | 4.048 | 5.290 | 6.503 |
| Tuldok empty | 0.423 | 2.629 | 3.962 | 5.172 | 6.383 |
| PyTorch | 0 | 2.422 | 3.679 | 4.900 | 6.076 |
| PyTorch empty | 0 | 2.248 | 3.556 | 4.770 | 5.965 |
| Accelerate | 0 | 2.388 | 3.710 | 5.003 | 6.258 |
| Accelerate empty | 0 | 2.134 | 3.450 | 4.709 | 5.938 |

The trainer-only medians through step 27 were 6.024 and 5.902 seconds
for ordinary and empty Tuldok. Even excluding the copy, the 36 ms
lead over Accelerate falls short of 10%. The private copy protects
the original checkpoint from writes by arbitrary trainer code.
Removing it would lose that property. Future comparisons should also
measure how often a researcher needs to repeat work after cancellation
and how quickly they can identify the right parent.

## Repeat

Use a local copy of the trusted B48 starts directory after checking
the original checksum list. Set SOURCE to that copy and DEST to a new
directory outside the repository and the input directory. Use
CPython 3.12.3, torch 2.14.0+cpu, NumPy 2.3.5, SafeTensors 0.8.0 and
Accelerate 1.16.0. Accelerate checkpoints can contain pickled data.
Run only with trusted sources and private storage.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests" HF_HUB_OFFLINE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4,6 \
  python -m scripts.benchmark_decoder_staging "$SOURCE" "$DEST"
python -m unittest test_decoder_staged_recovery test_decoder_restore_overlap \
  test_tuldok_restarts test_tuldok_decoder_benchmark
```

All 46 tests passed. The private decoder-cpu-recovery-2026-12-30
archive retains the predeclared decisions at b4ed8a9f, copied inputs,
converted state, launch log and complete report. The separate
quiet-start admission attempt ended before its first launch.
