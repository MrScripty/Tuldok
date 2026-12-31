# R43 · Is the recent checkpoint report still valid after a long read?

## Decision before implementation and timings

At 3abd0cd5 a full review hashes up to eight checkpoints, newest
first, up to 8 GiB. Test whether replacing the newest state or
receipt during an older read or moving the entire checkpoint directory
can leave a verified identity in the returned report. Refuse stale
identities. Preserve the byte limits, output order, lock behavior,
failure statuses and independent rechecks during continuation.

Test a bounded second reader when two large checkpoints qualify.
No additional worker on a single allowed CPU, a single eligible
slot or small states. Require joined readers before releasing the
root lock, bounded memory and a safe fallback when threads are
unavailable. Test one or both damaged states and a partial read.
Watch for an error in one worker hiding another.

Use a new CPU continuation from the B48 decoder at step 24. Publish
25 and 26 with the trainer writer, check both and explicitly restore
26 to reach 27. Require exact agreement with B48 for every update.
Use the retained R21 interrupted plume saves at 600 and 739 as
the small control. Verify archived inputs before use. No training
on the GPU. Limit to logical CPUs 4 and 6, one math thread, hidden
CUDA and 4 GiB with no swap. Stop on a trace or integrity discrepancy.

Measure elapsed and process CPU time for a full in-process report.
Compare 3abd0cd5, the candidate and direct Python with the expected
run and paths already supplied and the same SHA-256 digests. Give
the direct control two parallel readers on the large files too.
Verify every identity, length, order and count against a separate
inventory. One warmup each, then all six orders. One report per
decoder trial and 100 per plume trial. Keep all observations. Repeat
on one CPU. Record peak RSS and method order. Target at least 10%
lower median elapsed time for the two-core decoder against the prior
implementation, at most 15% additional CPU time and peak RSS below
64 MiB for the reader. Report slowdowns over 10% on both controls.
A component win against direct requires 10% less median time as well.
This excludes discovery of the project, human choice, staging, loading
and actual training. Do not count it as a recovery workflow win.

## Results on 30 December 2026

Three regressions reproduced on 3abd0cd5. Editing the newest state
or receipt during an older state read left a verified identity in
the report. Moving the checkpoint directory aside and installing
an empty directory still returned the detached records. On ba5c9431
the first two checks retained the intact step alone. The last refused
the entire inventory. A verifier must still recheck at continuation.

To repeat the state race on real saves, use two disposable copies.
After step 26 finishes hashing, change the first byte of its state
without changing the length. Hold step 25 until the change completes.
The original review returned both identities. The candidate marked
26 invalid, reported 25 verified and withheld 26's identity. Neither
implementation allowed the changed file to reach the trainer through
open_checkpoint. The defect affected review.

The decoder resumed from B48 step 24 and wrote 606,915,421 bytes at
each of 25 and 26. Restoration of step 26 produced exactly the B48
step 27. All three updates matched the recorded stream offsets, loss,
gradient norm and learning rate. The plume control used R21's
interrupted run with two 54,037-byte states. All timed checks agreed
with the expected step numbers, identities, lengths and source run.

Median milliseconds per check follow. CPU time includes both readers.

| History and logical CPUs | Old wall | New wall | Python wall | Old CPU | New CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decoder, 4 and 6 | 771.924 | 402.678 | 389.138 | 770.941 | 767.829 |
| Decoder, 4 | 778.799 | 776.189 | 781.295 | 776.179 | 775.283 |
| Plume, 4 and 6 | 0.8101 | 0.8405 | 0.2273 | 0.8101 | 0.8394 |
| Plume, 4 | 0.8186 | 0.8452 | 0.2263 | 0.8158 | 0.8452 |

Two-core decoder time fell 47.83% against the old implementation.
Peak reader RSS was 28,228 KiB. The candidate still took 3.48% longer
than direct Python. Its range was 325–839 ms, with two observations
above 770 ms. The small control slowed 3.75% and 3.25%. The direct
reader knew both paths, checked manifest and state digests and
returned the run and slot details. It skipped inventory discovery,
locks, schema checks and post-read confirmation. No timing reached
the competitive target. The results measure one host and two sets
of warm files. Disk-bound reviews may behave differently.

## Repeat

Use the trusted B48 starts tree, CPU PyTorch environment and R21
plume checkpoint directory after checking the archive digests. Set
WORK to a fresh private directory and STARTS to the archived starts
folder. Put the R21 checkpoints-v1 directory inside WORK/plume.
Run from the repository root. Allow space for two decoder states.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
git archive 3abd0cd5 tuldok_log | tar -xf - -C "$WORK"
for action in save restore
do
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
    taskset -c 4,6 python "$plan/r43_decoder.py" "$STARTS" "$WORK" "$action"
done
for cpus in 4,6 4
do
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
    taskset -c "$cpus" python "$plan/r43_measure.py" "$WORK" "$WORK"
done
python -m unittest test_checkpoint_review test_checkpoint_audit test_tuldok_checkpoints
```

For the original save process the PYTHONPATH pointed at the extracted
3abd0cd5 library. The new reader was used on restore. The
[raw reports](r43-times.jsonl) include a warmup in group zero and
all six permutations per history and affinity. Divide each wall or
CPU duration by the number of calls, drop group zero and take the
median by method, history and affinity. The private checkpoint-audit
archive holds the fresh states, confirmations, same-size damage check,
source digests, logs, verification scripts and combined revisions.

## Regression checks

[The failure matrix](r43_matrix.py) writes ten slots, with one foreign
run, and reviews the newest eight. Run it on two allowed CPUs with
the same PYTHONPATH as above. Seven damage patterns, 56 byte limits
and four size thresholds gave 1,568 identical serial and candidate
reports. Every one of the 12,544 rows matched the independent budget
and failure rules. The tests also forced two concurrent readers,
a refused worker, read failures and replacement of the root.

The combined tree with the pending latest-selection change passed
51 tests including the three planning scenarios. The two full-volume
tests passed on a separate private 8 MiB tmpfs with writable temporary
storage for CPU PyTorch.

The feature branch ran 115 tests in the following modules. 113 passed
in the regular environment. The only skips were the two private-volume
tests run separately above. Groups overlap. The continuation tests
used a disposable PostgreSQL 16 database on a private Unix socket,
one math thread and CPU PyTorch.

```sh
python -m unittest test_tuldok_project_continuation test_tuldok_checkpoint_training \
  test_tuldok_checkpoint_stop test_checkpoint_review test_checkpoint_audit test_tuldok_checkpoints
```

## Decoder training after the checkpoint reader change

The lightweight CI check caught a change to the generated decoder
bundle. The [new inventory](r43-sources.json) differs from R39 only
in code/tuldok_log/checkpoints.py. We repeated the [eight CPU fits](r43-decoder.json)
at 2dc41230. Each fit used 50,563,072 parameters, saved at step 24
and completed 48 updates. Direct and managed runs each exercised
standard and recomputed activations twice. Both modes reproduced
the corresponding R39 checkpoints, traces, weights, data, scores,
observations, artifacts and all 32 validation ranks exactly.
Seven fits flagged host CPU pressure and one of those also flagged
waiting. The comparison establishes compatibility on these inputs.
It cannot establish a speed advantage.

Use the R39 CPU environment with a disposable database and a new
directory DEST outside Git. The raw report and logs remain in the
private plume-guarded-stop-2026-12-30 archive.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  taskset -c 8 python -m scripts.benchmark_decoder_recompute "$DEST" --core 8 --verify-only
python -m unittest test_tuldok_project_cli.EntryGuide test_tuldok_decoder_benchmark \
  test_decoder_restore_overlap test_tuldok_decoder_gpu_benchmark test_tuldok_restarts \
  test_tuldok_research_benchmark test_checkpoint_audit test_checkpoint_review
```

All 82 checks passed. The application interpreter without PyTorch
also passed the bundled source check and the CLI entry guide.
