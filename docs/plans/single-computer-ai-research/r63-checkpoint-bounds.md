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

## Results with the bounded reads at f85480ee

Both versions rejected growth. Only the new one limited the failed
copy to the approved size. These [observations](r63-continuation.json)
come from appending 8 MiB to each disposable source immediately
after the successful source digest. Neither copy had a receipt.

| CPU checkpoint | Recorded bytes | Copied before | Copied after |
| --- | ---: | ---: | ---: |
| Decoder step 24 | 606,915,037 | 615,303,645 | 606,915,037 |
| Plume step 600 | 54,037 | 8,442,645 | 54,037 |

The same problem affected hashing. With an eight-byte state and a
six-byte append, restore, publication and destination readback each
consumed 14 bytes at 4d86f8aa and eight after the change. The new
reader stops at the checked length, fails on premature EOF and
preserves the independent stamp and digest checks. Serial copying
now uses the same bounded positional reads as parallel copying.
The measurements establish a per-pass byte bound. They exclude the
trainer's own I/O, elapsed time waiting for storage and disk space
used by another writer.

[Decoder continuation](r43_decoder.py) published 25 and 26 from
the trusted B48 step 24. After verifying both saves, restoring 26
produced step 27 with loss 3.1215322017669678. All three updates
matched the recorded loss, gradient, learning rate and offsets.
[Plume recovery](b68_trials.py) rejected the corrupted step 602,
explicitly selected step 600 and reproduced every remaining update
through 1200 and the final state. Neither procedure loads damaged
state or changes a retained study.

## Repeat

Use the B48 starts directory as DECODER and the original B68
archive as PLUME after verifying both checksum lists. Use a new
private WORK directory, Python 3.12.3 with the B68 CPU packages
and an isolated PostgreSQL 16 database for project tests. Keep
scratch space outside the study archives. Use a separate checkout
of 4d86f8aa for BEFORE. From the new checkout run

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 HF_HUB_OFFLINE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
export PYTHONPATH="$PWD:$PWD/tests:$PWD/$plan"
export TMPDIR="$WORK"
bounded_cpu() {
    systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
      nice -n 10 taskset -c 6,10 python "$@"
}
PYTHONPATH="$BEFORE" bounded_cpu "$plan/r63_growth.py" before --decoder "$DECODER" "$PLUME/saves/tuldok"
bounded_cpu "$plan/r63_growth.py" after --decoder "$DECODER" "$PLUME/saves/tuldok"
bounded_cpu "$plan/r43_decoder.py" "$DECODER" "$WORK" save
bounded_cpu "$plan/r43_decoder.py" "$DECODER" "$WORK" restore
cp -r "$PLUME/plume-world" "$WORK/"
mkdir "$WORK/plume"
bounded_cpu -c '
from pathlib import Path
import sys, b68_trials as b
work, saved = map(Path, sys.argv[1:])
root = work / "plume-world"
print(b.trial(root, saved, work / "plume", b.check(root), "tuldok", 1))
' "$WORK" "$PLUME/saves"
```

## Follow-up before the disk test

Would those extra bytes obscure the reason a resume failed? Repeat
the same plume append with the source outside a separate empty 8 MiB
tmpfs and only the staged copy inside. Require a private namespace,
verify the mount and capacity before writing, and destroy it on exit.
Compare 4d86f8aa and f85480ee. Expect ENOSPC on the old reader. Require
the new reader to reject a changed size, leave the payload at 54,037
bytes, keep at least 7 MiB available and publish no receipt. Run both
[R8](plan.md#r8-linux-verification) disk tests on a fresh private mount.

### What the stopped run reported

The old reader filled the volume, left 8,388,608 bytes and reported
ENOSPC. The bounded reader left 54,037 bytes, reported the size
change at step 600 and preserved 8,331,264 bytes of free space. No
receipt survived. In a separate mount, both tests for genuine disk
exhaustion passed. This distinguishes growth from an actual shortage
in this interleaving. An undersized destination can still fill before
the copy reaches its limit.

Repeat in a private user and mount namespace with scratch outside
the mount. A failed mount must stop the test.

```sh
(
  set -eu
  volume=$(mktemp -d /tmp/tuldok-pressure.XXXXXXXX)
  trap 'rmdir "$volume"' EXIT
  export volume plan PLUME
  for reader in before after
  do
    tree=$PWD
    if [ "$reader" = before ]; then tree=$BEFORE; fi
    PYTHONPATH="$tree" systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
      nice -n 10 taskset -c 6 unshare --user --map-root-user --mount --propagation private -- sh -ec '
        mount -n -t tmpfs -o size=8m,mode=0700,nosuid,nodev tmpfs "$volume"
        exec python "$plan/r63_growth.py" "$1" --private-plume-volume "$volume" "$PLUME/saves/tuldok"
      ' sh "$reader"
  done
)
```

## Decoder qualification and regression checks

The [generated inventory](r63-sources.json) differs from
[G52](g52-sources.json) only in the checkpoint helper. In
[eight fresh CPU runs](r63-decoder.json), both direct and managed
training reproduced the G52 checkpoint within each mode. The
50,563,072-parameter decoder trained for 48 updates per run with
a save at 24. Standard training and activation recomputation
preserved the data, update trace, final weights, validation scores,
case order, prediction trace and saved activation storage. Peak
trainer RSS was 1,225,472 KiB. Seven runs had host pressure flags.
These runs verify correctness only.

Use the [B1 CPU packages](b1-cpu.json), a disposable database,
an empty destination outside Git and the CPU environment above.
The test database user must also be explicit when mapping the
private mount namespace to root.

```sh
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 2,4,6,10 python -m scripts.benchmark_decoder_recompute \
  "$WORK/fits" --verify-only --core 4
python -m unittest test_checkpoint_audit test_checkpoint_intervals \
  test_checkpoint_review test_checkpoint_staging_benchmark test_decoder_empty_restore \
  test_decoder_restore_overlap test_decoder_staged_recovery test_plume_restart_times \
  test_plume_damage_times test_restart_trace test_run_publication_continuation \
  test_tuldok_checkpoint_stop test_tuldok_checkpoint_training test_tuldok_checkpoints \
  test_tuldok_project_continuation test_tuldok_restarts
python -m unittest test_tuldok_decoder_benchmark test_tuldok_decoder_gpu_benchmark \
  test_tuldok_byte_decoder test_tuldok_decoder_audit test_tuldok_decoder_pilot \
  test_tuldok_decoder_diagnostics test_tuldok_decoder_sensitivity
```

The first group passed 201 tests with the two private-volume tests
passing separately. An earlier run exposed a test injecting a write
failure into the former serial copy routine. It now exercises the
shared copy path. The helper inventory also passed with site packages
disabled. Both retained input archives passed their source checks
before and after the trials.

All 93 tests in the second group passed. The private archive
`checkpoint-bounds-2027-01-01` retains the full decoder report,
test logs, both fault trials and replay outputs. The next recovery
comparison still needs an end-to-end timing advantage over the
fastest applicable control for the decoder and plume.
