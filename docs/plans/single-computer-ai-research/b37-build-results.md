# B37 · Get exact evaluation outputs without a second command

## Protocol fixed before implementation

At a12d6981 the B23 timing includes a second CLI launch to find the
current products after a build. Another build could have changed them.
Provide an opt-in local result identifying the actual runs from this
request. Keep normal CLI output, refusal, confirmation, scope, recovery
and review semantics. Keep an exploratory result distinct from evidence.
Test a new build, no work, evaluator-only edits, mixed reused and fresh
subjects, supersession, parallel CPU subjects, a failed run and scratch.
Do not echo commands, runtime variables or trainer logs in the result.

Compare time from command launch through independent verification of
the new validation ranking. Use one seed-17 CPU fit per project and the
same saved data and model for all routes. Run the reference decoder and
pilot character and plume projects with CUDA hidden, one training
thread and a 4 GiB group ceiling. Also time direct Python with the
correct saved inputs supplied. Exclude editing, Git commits, training
and external measurement checks from the edit times.

Request counts 2, 4, 8, 6, 4, 2, 6 and 8. Alternate the original
build plus products query and a single build result, reversing which
starts for the second project. Each sees all four edits once.
Alternate the order of manual and managed evaluation within each
route. Each edit must launch only the evaluator and reproduce every
score, ranked case and sample. Check unchanged dataset and model file
identities and original producer IDs. Require a 10% lower median than
the two-command path to claim an improvement on a project. Separately
compare to manual selection using the same threshold. Report every
miss. One local series does not establish researcher time saved.

## December 29, 2026

The initial tests reproduced the missing option on a12d6981. With
fd99b5ba the foreground build identifies producers by run ID. One test
publishes a new result for the same reference from the completion
callback. The first command still returns its own output. Other checks
cover limits on new work, saved review, explicit approval, connection,
scratch reuse, failures and the separate sweep run ID.

The initial fits used a12d6981. Both managed paths used the same
candidate code for the edits. The machine ran Linux on a Core Ultra 9
275HX with Python 3.12.3, torch 2.14.0+cpu and a dedicated PostgreSQL
16.15 cluster. The regression suite ran concurrently on CPUs 6 and 8
for part of the series. Timing varied with order. For instance, direct
decoder observations ranged from 9.05 to 11.96 seconds.

Repeat with a private test database in TULDOK_DATABASE_URL, a new
destination and a local copy of the four KMNIST arrays.

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4 \
  "$CPU" -m scripts.benchmark_build_results "$OUT" --kmnist "$KMNIST"
```

To compare both routes after preparing the initial fits separately,
use `--prepared` on those untouched projects in place of `--kmnist`.
Keep the database and project locations fixed.

### Time through verified ranking

[Raw timings](b37-timing.json) include four requests per managed path
and eight direct Python calls for each project. Times are median seconds.

| Study | Build plus query | Build with JSON | Direct Python | Reduction vs two commands |
| --- | ---: | ---: | ---: | ---: |
| Byte decoder | 12.486 | 12.307 | 10.534 | 1.4% |
| Character flow | 5.266 | 4.885 | 3.644 | 7.2% |
| Plume world | 4.656 | 4.432 | 3.188 | 4.8% |

All three missed both 10% targets. With the right inputs supplied,
direct Python was fastest each time by median. The single-command path
provides precise producer selection and avoids the later lookup race.
One fewer launch does not establish a substantial speed advantage.
Measure how much of the remaining time goes to validating unchanged
inputs before changing the validation path.

All 24 managed edits ran exactly one evaluator each. All scores,
artifacts and rankings matched direct execution. No data or fit files
changed. The private build-results-2026-12-29 archive holds the Git
projects, outputs, raw checks and database dump. After restoring into
a second database we checked all 33 managed runs against the same
files, including the eight evaluation revisions per project and all
24 direct controls. This is a history check on the same disk.

The build, build-request, sweep, v1, benchmark, CLI and new result
suites passed 223 tests. After adding checks for scratch reuse, scope,
sweep inspection and timing records, a focused run passed 27 tests.
Ruff passed on all changed Python files.
