# R51 · Verify selected saves from successive restarts

## Protocol before implementation

At 6675b8f7, checking a score with `--verify-restores` hashes each
selected checkpoint in series. The [recent review](r43-multiple-saves.md)
can overlap reads from one attempt, but it cannot check a restoration
chain spanning several attempts. Test at most two readers for at
least two selected states of 64 MiB or more on multiple allowed CPUs.
Keep small and single-state reads on the caller. Charge in selection
order before concurrent reads. Never exceed the shared byte budget
or substitute a different save. Preserve order, each error, final
replacement checks and the fallback on a constrained host.

Use the trusted [B48](b48-restore-overlap.md) decoder state at 24.
In three fresh CPU processes, restore 24, 25 and 26 respectively,
advance one update each and save at 25 and 26 under distinct run
IDs. Require exact B48 trace rows through 27, including batch, rate,
loss and gradient. Verify the two selected receipts in child-to-parent
order and the link to 24. Test same-size corruption of either or both
states on disposable copies, a replacement during the other digest,
duplicate selections, refusal to open an over-budget state for hashing,
locks, partial reads, worker failure and thread unavailability.

Measure the selected-file verification stage, from two identified
outputs through the ordered result. Compare 6675b8f7, the candidate
and direct Python with both paths and identities supplied. Give the
control parallel SHA-256 reads on two CPUs. Also test one CPU, plus
one selected plume save at 739 as a small control, 100 calls per
sample there. Warm each method once then use all six permutations
twice with warm filesystem caches. Require identical results on
every clean call. Report median wall and CPU times, range, paired
wins, and process peak RSS. Seek at least 10% less median wall time
on the two-CPU decoder against each baseline separately. Flag other
regressions above 10%. Require peak reader RSS below 64 MiB. Keep
every reading. This excludes run discovery, training, user time and
staging and cannot establish an end-to-end recovery advantage.

Use CPython 3.12 on Linux CPU 4 or 4 and 6, one math thread, 4 GiB,
no swap and CUDA hidden. Keep the trainer package unchanged. Check
the project-facing CLI and Python reports with isolated storage.

## Results on 31 December 2026

At 492b3559 the two-CPU decoder review finished **45.0% sooner**
than the earlier reader on this workstation. All twelve measured
orders favored the change. CPU time rose 6.3% by median. Against
direct parallel Python the median saving was 1.0%, with six wins.
Neither project cleared the competitive target. Direct Python was
about seven times as fast on the small plume state. It knew the
exact file layout, trusted the inputs and skipped locks, schema
checks and final replacement detection.

Elapsed milliseconds per review, with the observed range in
parentheses. The [measurements](r51-times.jsonl) include sample
zero for warmup. Each plume measurement is the average of 100
calls. Peak reader RSS was 24,644 KiB on CPUs 4 and 6, and
22,020 KiB on CPU 4. The host used an Intel Core Ultra 9 275HX.

| Study and CPUs | Original | Revised | Direct | Revised wins vs original / direct |
| --- | ---: | ---: | ---: | ---: |
| Decoder 4,6 | 663.38 (552–714) | 365.07 (298–386) | 368.69 (294–384) | 12 / 6 |
| Decoder 4 | 626.29 (561–679) | 624.44 (545–684) | 629.70 (557–676) | 5 / 6 |
| Plume 4,6 | 0.548 (0.494–0.588) | 0.557 (0.499–0.624) | 0.077 (0.069–0.085) | 6 / 0 |
| Plume 4 | 0.485 (0.460–0.531) | 0.484 (0.466–0.549) | 0.070 (0.068–0.078) | 6 / 0 |

| Median process CPU ms | Original | Revised | Direct |
| --- | ---: | ---: | ---: |
| Decoder 4,6 | 661.37 | 702.89 | 709.87 |
| Decoder 4 | 626.26 | 624.43 | 629.69 |
| Plume 4,6 | 0.548 | 0.557 | 0.077 |
| Plume 4 | 0.485 | 0.484 | 0.070 |

### What the checks establish

The two decoder saves held 606,915,421 bytes each. Restoring in
fresh processes reproduced all three B48 updates exactly twice.
The two step-25 payloads were identical, as were both step-26
payloads. Their hashes also matched the [R43](r43-multiple-saves.md)
states written in a single process. Each replay used new run IDs.
The two selected manifests therefore identified different attempts
even when the state bytes matched. The step-24 starting state came
from the standalone B48 trainer. We checked its link without
inventing a managed run for it.

Flipping one byte with length and modification time preserved
invalidated exactly the affected selections, including simultaneous
damage. Repair restored the original verdict. The controlled
replacement test blocked on the serial reader before the change.
With both readers active it caught a same-byte replacement after
the first digest. A third, over-budget state never reached hashing.
Selection order and results also held with a locked file, partial
reads, duplicate requests, worker errors and refused thread creation.

These observations cover warm files, repeated measurements of the
same two workloads and a shared host. Slow storage or concurrent
training may change the cost of a second reader. Use the result for
the selected-file stage only. A competitive workflow comparison
still needs to include finding the right score, deciding what to
restore and checking the first new update.

The initial suite passed 159 checks plus both isolated disk-full
tests. In tree `0f0943e7` combining `da7b4d93` and `492b3559`, 53
checks passed, including the merged score trace, two-stop histories
and CLI agreement. The final 20 audit and review checks at `0a0d36f9`
also covered replacement before a queued digest and propagation of
an unexpected worker failure.

### Replay

Use the trusted B48 starts directory as STARTS and the R43 plume
output containing checkpoints-v1 as PLUME. Check each against its
retained SHA256SUMS. Set WORK to a new absolute directory outside
the repository. Use the [driver](r51_replay.py) at the repository
root with Python 3.12.3, PyTorch 2.14.0+cpu and NumPy 2.3.5.

```bash
set -eu
umask 077
mkdir "$WORK"
export CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tests" PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
driver=docs/plans/single-computer-ai-research/r51_replay.py
git show 6675b8f7:tuldok_project/checkpoint_selections.py > "$WORK/before.py"
selected_save_trial() {
    systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
        nice -n 10 taskset -c "$cores" python "$driver" "$@"
}
cores=4,6
for step in 25 26 27
do
    selected_save_trial advance "$STARTS" "$WORK" "$step"
done
selected_save_trial faults "$WORK" "$WORK/broken"
for cores in 4,6 4
do
    selected_save_trial compare "$WORK" "$PLUME" > "$WORK/time-$cores.jsonl"
done
```

In an isolated test profile with disposable PostgreSQL 16, run the
following suites. The two private disk tests require their own
8 MiB tmpfs. The private selection-readers-2026-12-31 directory under
Tuldok Research retains logs, timings, both saves and checksums.

```bash
python -m unittest test_checkpoint_audit test_checkpoint_review \
    test_tuldok_project_continuation test_tuldok_project_cli.EntryGuide \
    test_tuldok_checkpoints test_tuldok_checkpoint_stop \
    test_tuldok_checkpoint_training test_checkpoint_intervals \
    test_tuldok_project_offline_evidence_v1
```
