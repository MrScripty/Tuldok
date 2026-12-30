# R39 · Stop during a scheduled checkpoint

At 08999d2b the three reference trainers check for a stop after
an update, before starting a scheduled save. A request during that
write can trigger an extra optimizer step and another save. If the
next step is terminal, training can finish without acknowledging
the request. This matters when time to save is limited.

## Protocol before the change

Register a request while the trainer is actually serializing state.
Require exit 75 with a matching receipt for that same scheduled step,
a single write, no final model, no extra updates, and a resumable
checkpoint with the original measured prefix. Preserve requests
during warmup and between saves. Resume from the exact identity and
compare every trace byte and final tensor with direct CPU training.
Exercise all three quick examples. Repeat the stop in a committed
project through the launcher and verify the final product and reuse.

Qualify the new generated reference decoder on CPU with L2 verification
only. Require all eight fits, both engines and both activation modes.
Compare data, training, weights, scores, ranking and saved activation
storage with the previous record. Only source-bound checkpoint digests
may differ. Check the full generated inventory. Hide CUDA, use a
private PostgreSQL 16 socket, one math thread per trainer, CPU 8 for
qualification and 4 GiB without swap per scope. This measures the
work avoided at a particular boundary. It cannot establish competitive
restart performance or a guaranteed deadline.

## Two full CPU decoder runs

During serialization at update 24, a separate observer called the
public checkpoint stop API. The output file grew during each call.
After each call, the file was still in the temporary slot, well
short of its final 606,915,037 bytes. The launcher verified the
checkpoint before recording cancellation. Each continuation used a
new plan reviewed against the chosen identity.

| Observation | Previous trainer | Corrected trainer |
| --- | ---: | ---: |
| Bytes before request | 3,993,216 | 3,145,728 |
| Bytes after request | 122,569,536 | 119,537,664 |
| Last parent update | 25 | 24 |
| First child update | 26 | 25 |
| Repeated updates | 0 | 0 |
| Request through builder return, seconds | 8.641 | 5.167 |
| Child build through first observed trace, seconds | 15.347 | 21.500 |

The corrected trainer acknowledged the existing save. That removed
one extra checkpoint write. It moved update 25 to the continuation.
Both runs still needed 48 updates. These single observations used
different cores on a shared workstation with concurrent work. The
later first trace on the corrected path and the earlier parent exit
cannot establish a timing advantage.

The [run records](r39-continuation.json) include both attempts for
each project. Each trace matched uninterrupted PyTorch byte for byte.
Final model tensors, training data, 32 validation observations and
effective work matched across both trainers. The compatibility keys
include the trainer source. Keep the original commit for continuing
older runs. Each private backup recovered four runs, one checkpoint
and three products on a fresh local database with no planned builds.
The saved product exports including lineage matched after recovery.

The quick decoder, character flow and plume tests reproduced two
writes at steps 8 and 9 before the fix. Requests inside the step 8
and penultimate step 15 writes each stopped on that exact update after
the fix. A gradient accumulation test also triggered the request
when logging step 8, before the next microbatch. The corrected example
resumed with identical gradients, optimizer, scaler and sampling state.
A request after the new check may still wait for another safe point.

## Repeat the live test

Use the [R21 CPU environment](r21-measured-stop.md), the application
and tests on PYTHONPATH and fresh storage outside Git. Run from the
checkout with the original memory logger update from
[PR 587](https://github.com/MrScripty/Tuldok/pull/587) included.
For the previous trainer, use 462f376c and the same absolute path
to [the observer](r39_replay.py) with an extra `--prior` argument.
Set TULDOK_DATABASE_URL to a separate disposable database for each.
A run that misses the write fails the check.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 HF_HUB_OFFLINE=1
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4 \
  python "$OBSERVER" "$DEST"
```

The previous trainer used core 6. The corrected trainer used core 4
with the generated code from 101f9ead combined with 462f376c.
The private decoder-stop-2026-12-30 archive keeps both source
bundles, request histories, controls, database dumps, backup receipts
and the recovered product inventories. In the desktop library search
for **Stop during a scheduled save** and open **Compared studies**.

## Qualifying the generated decoder

On the combined tree, [eight CPU fits](r39-decoder.json) with
50,563,072 parameters each completed 48 updates, saving at step 24.
Each engine ran twice with ordinary activations and twice with
recomputation. Relative to [G39](g39-decoder-helpers.md), the only
change in the [generated code inventory](r39-sources.json) was
`code/train.py`. Both modes preserved data, trace, weights, validation
scores, case ranking and saved activation storage. The two checkpoint
digests changed with the source key. Each standard digest matched its
corresponding uninterrupted control in the live stop experiment.
Peak trainer RSS reached 1,233,460 KiB. Seven fits had host pressure
flags. Use this result for correctness only.

Use the same environment as above with an empty destination, a fresh
database and a separate 4 GiB scope for the qualification.

```sh
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 8 \
  python -m scripts.benchmark_decoder_recompute "$DEST/qualification" --core 8 --verify-only
python -m unittest test_tuldok_decoder_benchmark test_decoder_restore_overlap \
  test_tuldok_decoder_gpu_benchmark test_tuldok_restarts \
  test_tuldok_research_benchmark test_checkpoint_audit
```

On the trainer branch 255 of 259 tests passed on the initial run.
All four skipped tests passed separately with the verified KMNIST
cache and the [private full-volume setup](plan.md). The six modules
above passed all 74 tests on the combined CPU tree. With the
application interpreter alone, 30 decoder benchmark tests passed
and the CPU template check required the training interpreter.
