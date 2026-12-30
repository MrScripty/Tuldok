# B38 · What makes evaluation-only edits expensive?

## Protocol before profiling

At ebb29268 prepare one fresh B1 seed-17 CPU project for each of the
decoder, character flow and plume trainers. Use a disposable PostgreSQL
database with the retained Python 3.12 CPU environment. Hide CUDA, limit
math to one thread and pin the study to CPU 8 with a 4 GiB memory limit
and no swap. Keep the fits, Git projects and run history.

Change only the number of ranked validation cases. Profile the foreground
build separately from the later products lookup. Separate waiting on the
evaluator from validation, staging and publication where observable.
Check what is actually repeated before optimizing. Inspect the three
profiles separately. Profile times include instrumentation. Use fresh
unprofiled runs for any speed comparison. Never skip an input check based
on a path, size or modification time alone.

For any change compare the old and new implementation interleaved on
the same three studies. Both must execute only the evaluator, retain the
same upstream producers and bytes and match every score, ranking and
artifact. Keep failures visible. Require 10% lower median launch through
verified results on a project before claiming a meaningful win. Include
direct Python with the correct input directories already supplied.

## Follow-up fixed before changing evaluator threads

The first three builds kept the original dataset and fit and matched
direct evaluation on 32, 70 and 72 measurements. The decoder evaluator
took most of the profiled command time. Its definition and evaluator
both explicitly choose **four** threads despite CPU affinity of one.
This overrides the one-thread environment in the protocol above.
Training did run with one thread. Preserve the original observations.

Warn before a pending command asks for more threads than this process
can run simultaneously. Cover benchmark subjects, sweep trials, blocked
and reused commands, unavailable affinity and unchanged review identity.
Keep the declaration advisory. Do not silently rewrite a project.

Test the response to the warning on the decoder only. The two other
evaluators already request one thread. Compare counts 4, 8, 6 and 2
on the same CPU, alternating which thread setting runs first. For each
count use the original four-thread evaluator and an edit selecting one
thread in PyTorch, the declaration, OMP and MKL. Alternate direct and
managed order. Time each through independent ranking verification.
Use the same checkout for both. Inspect plan advice outside timing.
Keep edits and commits outside timing. Preserve original fingerprints.
Report any numerical drift separately even if the ranking is unchanged.
Measure three further evaluator edits each on the two unaffected
projects as controls for reuse and warning specificity. Do not infer
a cross-engine speed advantage from changing thread counts.

### Where time went

At ebb29268 each project ran a single new evaluation using its saved
fit. The foreground CLI ran under cProfile with TULDOK_USAGE_LOG set.
The times include instrumentation. Command time includes waiting for
the evaluator. File time includes the cost of verifying inputs. The
other columns omit database, Git and unassigned application work.
The separate lookup happened after the build.

| Project | Build | Startup | Files | Command | Products lookup |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decoder | 15.664 s | 492 ms | 458 ms | 14.339 s | 558 ms |
| Character flow | 4.559 s | 429 ms | 77 ms | 3.641 s | 556 ms |
| Plume transport | 3.922 s | 459 ms | 64 ms | 3.036 s | 573 ms |

These source runs disabled bytecode writes. On a separate profile
with a copy of the application runtime and a restored B37 database,
the installer cache cut the median lookup from 788 to 369 ms on the
decoder, 802 to 375 ms on images and 804 to 382 ms on plume. Each
pair used the same profile and application interpreter with and without
the private cache option. Six pairs per project alternated order on CPU
6. All 36 returned the same products within project including the final
B37 evaluation ID. This tested lookup only. The cache already ships
with new profiles.

### Does changing threads help?

The [records](b38-evaluator-profile.json) cover the live check at
b4e7ccb6. Training had already finished. For each edit the managed
time includes the foreground build and products lookup. Both routes
include independent verification. The direct command received the exact
input paths. Git commits, initial planning and subsequent checks of
run IDs and file identities were outside timing. Times varied on the
shared workstation with CPU tests on other cores. The edits reused one
seed per project and cannot establish independent training effects.

| Project | Evaluator threads | Edits | Median managed | Median direct |
| --- | ---: | ---: | ---: | ---: |
| Decoder | 4 | 4 | 22.181 s | 19.264 s |
| Decoder | 1 | 4 | 20.627 s | 20.217 s |
| Character flow | 1 | 3 | 6.043 s | 4.243 s |
| Plume transport | 1 | 3 | 4.652 s | 3.242 s |

The managed decoder median fell 7.0%. Direct Python took 4.9% longer
with one thread. Neither cleared the improvement target. All 14 managed
calls ran only the evaluator. At each thread setting, the results matched
direct Python on every score, ranked case and deterministic artifact.
The data, fit, file identities and upstream producers stayed unchanged.

**Changing threads changed every decoder loss.** The largest absolute
difference was 4.80 × 10⁻⁸ nats. The full ordering of the 32 cases and
the generated bytes stayed identical. Keep the same thread setting for
exact reproduction. The evidence supports a warning and explicit choice.
It does not justify automatically capping trainer or evaluator threads.

The decoder plan for the first edit with four threads had the same
review ID and payload except for notes on one logical CPU and on four.
No one-thread edit warned. The first wording began with a number and
a CLI check interpreted it as a step row. At 5282a643 the note begins
with “Check CPU affinity” and mentions possible numerical changes.
The timing series used the earlier wording.

### Replay

Use the private evaluator-profile-2026-12-29 archive with trusted Git
projects, raw profiles, direct controls, inspection scripts and a
PostgreSQL 16 dump. The study used Python 3.12.3, torch 2.14.0+cpu and
the local KMNIST cache. Both the original database and an empty database
restored from the dump passed the independent history and file audit of
26 runs. The audit produced identical JSON. This checks a new database
on the same host and paths. Separately, all 33 earlier B37 runs passed
the lookup study's verifier against the restored profile.

To repeat the B38 measurements use a fresh directory outside the checkout
and an empty private database. Copy prepare.py, inspect_cost.py, paired.py
and build_results.py from the archive to that directory. The last file
is the B37 driver from 3abd1ec3. Set TULDOK_DATABASE_URL and use this
checkout on PYTHONPATH. Run preparation and inspection at ebb29268 and
the paired edits at b4e7ccb6.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
run_study() {
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 8 "$CPU" "$@"
}
run_study "$OUT/prepare.py" "$KMNIST"
run_study "$OUT/inspect_cost.py" byte-decoder character-flow plume-world
run_study "$OUT/paired.py" byte-decoder character-flow plume-world
```

Search the local Map for **Evaluator cost**. The four-thread decoder
has the one-thread revision as its Git parent. The **Evaluator lookup**
links are follow-ups to separate studies with their own fits.

At 5282a643 all 223 selected tests passed with a disposable PostgreSQL
database, CUDA hidden, a 3 GiB memory limit and two logical CPUs.
The first run at b4e7ccb6 passed 222 with the text layout error above.

```bash
PYTHONPATH="$PWD:$PWD/tests" python -m unittest -v test_tuldok_project_plan \
  test_tuldok_project_build_requests test_tuldok_project_cli \
  test_tuldok_project_sweeps test_tuldok_project_builds
```
