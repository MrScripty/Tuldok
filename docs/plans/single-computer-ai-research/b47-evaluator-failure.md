# B47 · Recover a failed evaluator without repeating training

## Protocol before testing

Use f4daed12 and the B1 CPU workflow generator. Compare local
Metaflow 2.19.41, Tuldok and explicit Python commands. Use the
same study code, CPU PyTorch interpreter, math threads, data,
seed 17, settings and output declarations within a project. Give
the manual control the commands and correct paths in advance.
Give Metaflow a local flow with file products and pass its failed run
ID to resume. No remote service or experiment tracking integration.
Keep the network disabled during all three workflows. Only Tuldok
uses PostgreSQL, over a private socket.

Insert a deliberate failure after writing validation outputs.
Confirm the exact error and preserve the failed files. Remove the
fault and commit the corrected evaluator. Require an initial data
and fit launch once each and two evaluator launches per route.
Require unchanged data and fit files, exact training traces, tensor
values, scores, case rankings and comparable validation artifacts
across routes. Check failed results as well as repaired ones.
Reject publication of a failed Tuldok evaluation. Record how the
other routes isolate failed files. Do not give a failed attempt
credit for a successful result.

Use the three quick CPU profiles and rotate engine order through
three rounds in new repositories after an untimed rehearsal. Record
time from launch to failure and from corrected request to successful
exit, separately. Include interpreter and orchestration startup.
Exclude initial installation, template creation, common verification,
Git edits, and the researcher's time to diagnose the failure. Record
setup and any extra file handling separately. Use warm local caches,
one CPU, 5 GiB, no swap and no CUDA. Run a fresh process per request.
Require no repeated fit, identical evidence and at least 10% less
median recovery time than the fastest other route for a speed win.
With three observations under load report descriptive results only.
These short fits exercise orchestration and cannot measure long-run
training efficiency or human usability.

## Reproduction

Use CPython 3.12.3 on Linux with the B1 packages including PyTorch
2.14.0+cpu. Install metaflow==2.19.41 in a separate virtual environment
and set MF to its absolute Python executable path. Set KMNIST to
the folder of four verified archives. Supply a disposable local
PostgreSQL 16 socket in TULDOK_DATABASE_URL and an empty OUT outside
Git. The recorded commands used one logical CPU. The decoder evaluator
requested four CPU threads and all three routes shared that affinity
constraint. Other jobs were active on other cores.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
for run in rehearsal rounds; do
  flags=()
  if [[ "$run" == rehearsal ]]; then flags+=(--rehearse); fi
  systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 \
    taskset -c 14 unshare --user --map-current-user --net -- \
    python "$plan/b47_replay.py" "$OUT/$run" "$MF" "$KMNIST" "${flags[@]}"
  python "$plan/b47_check.py" "$OUT/$run" "${flags[@]}" > "$OUT/$run.csv"
done
```

The [driver](b47_replay.py) derives all commands from B1.
The [flow](b47_flow.py) invokes the same direct commands at start,
fit and end. Each project has its own local product directory.
The adapter records actual stage launches. Direct and Metaflow jobs
write ordinary files which the harness moves aside after the failure.
Tuldok retains a separate run directory and publishes only the two
upstream products. The two controls use the trainers' bare route.
This comparison gives the manual operator the correct data and model
locations and the exact command to retry. It excludes tracking
integration, storage loss and upstream changes.

The [file check](b47_check.py) compares both sets of raw values and
all 16 updates against the recorded fingerprints. It checks the
cloned Metaflow tasks, Tuldok's run count and the single evaluation
on each retry. The first rehearsal lost the Metaflow failure marker
from a truncated traceback. The adapter now retains task stderr.
The second expected a current flag on the products list. Instead
check published run IDs against the successful runs. Restarted the
rehearsal in fresh repositories. In disposable copies of those
completed projects, adding a fit launch, changing a failed result
key and damaging a training step each caused rejection on all three
projects. Replacing the affected files restored identical receipts.

## Results on December 30, 2026

All 27 measured recoveries and nine rehearsals ran one fit apiece
and retried only the evaluator. Dataset, update trace, checkpoint,
weights, case scores, ranking and comparable artifact hashes agreed
across routes and rounds. The raw failed and repaired panels contained
the same 32, 70 and 72 observations respectively. File contents alone
could not tell a recipient which evaluation had exited successfully.

[All timings](b47-timing.csv) include per-trial setup and file handling.
Each cell below is the median of three requests in seconds, in the
order **direct Python / Metaflow / Tuldok**. Setup includes repository
creation, command preparation and any adapter or connection setup.

| CPU study | Setup | Start to failure | Repaired request |
| --- | --- | --- | --- |
| Byte decoder | 0.02 / 0.03 / 0.89 | 6.84 / 8.59 / 7.37 | 2.48 / 3.65 / 3.19 |
| Character flow | 0.71 / 0.71 / 1.61 | 6.17 / 7.70 / 6.85 | 2.78 / 3.79 / 3.70 |
| Plume | 0.03 / 0.03 / 1.09 | 7.08 / 8.10 / 8.97 | 3.24 / 4.88 / 3.84 |

The fastest control was direct Python. Tuldok took 28.9%, 33.2%
and 18.5% longer respectively. All three missed the speed target.
Against this Metaflow adapter Tuldok took 12.6%, 2.5% and 21.4%
less time. Individual observations overlap and the ordering can
change with host load. The direct control required an explicit
choice of inputs to reuse and files to move. No route was charged
for human judgment. The local evaluation-failure-2026-12-30
archive includes the repositories, failed files, database dump,
Metaflow metadata, checker output and dependency versions.
