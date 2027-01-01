# B99 · Will this build still answer the matrix question?

## Before implementation

On c2c97950, restore the private decoder child backup in an isolated
PostgreSQL 16 database. On the retained branch at 999c8906, the
ordinary plan offered four validation evaluations. The matrix report
already rejected the generated benchmark. On that branch, changing
both the template and generated command and outputs left the previous
matrix identity in the generated description. Four evaluations had
originally run before we noticed. The separate report check is useful
but also fails on a valid design that has yet to be built.

Let the existing matrix command and Python function return a normal
build plan after the same exact definition checks as the report.
Require the same target and review as ordinary committed planning.
Cover validation, final selection, legacy definitions, unsaved edits,
changed recipes and mismatched identities. Keep final validation gates.
Do not silently fix definitions, build, expose settings or open test
scores to decide a validation question. Keep a saved review usable
through the existing build approval process. Preserve ordinary builds.

## Diagnosis comparison

Use independent working copies of the three B42 Git bundles, the
retained decoder mismatch and the accepted decoder child. With no
execution, decide whether the definitions of an already generated
validation panel match the study. For each B42 project check the
original, then a changed generated recipe and a changed generated
benchmark in separate committed snapshots. Keep one full review
for each valid design. Require refusals to identify the right
definition and all accepted plans to match ordinary planning.
Check plan savings against a plan with no design supplied. Count
pending fit and evaluation launches separately and check unchanged
run history. Require no false refusal or missed mismatch.

Compare against the previous report route (a normal unfinished
build can be not-ready) and direct Python with independently prepared
SHA-256 pins for every generated file from the original checkout.
Give Python the pins for the correct regenerated files for the
decoder mismatch as well. The direct control assumes a stable,
trusted filesystem and a known correct expansion. Measure only
the shared decision, from a warm Python call through encoding the
target, verdict and first conflicting definition. Include opening
the project in the public Tuldok calls. Report correct decisions
and time separately. A competitive time win needs 10% lower median
than both alternatives on the same panel and condition. The direct
control omits producing a build plan, so retain the per-condition
measurements as a lower bound. Do not count saved launches against
a control that also detects the mismatch.

Use all six route orders after one warmup in each condition,
one math thread, CPU affinity 2,4,6,10, 4 GiB, no swap and hidden
CUDA. Do not infer human time, training throughput or a win on the
long GPU workloads. Keep starting digests, checks, raw elapsed times
and any failed attempts.

## Correction during the first run

The first 42 decisions covered the original decoder and an edited
recipe. On changing only the legacy benchmark, using its edited bytes
to choose the comparison format invalidated our prepared recipe pins.
We stopped before measuring that condition. The earlier reader and
the first prototype both blamed an unchanged recipe. The new regression
confirmed this on a separate project. Keep the original checkout as
the source of the direct pins. Check the generated panel before using
its format to judge recipes. Retain wrong answers from the earlier
reader and exclude them from any speed claim. The candidate and pinned
control must still agree with the known edit every time. Repeat from
the start.

## Result on 1 January 2027

Use [matrix planning](../../contracts/project-folder.md#matched-seed-and-ablation-matrices)
after editing a template. On the restored decoder, both the validation
template and the generated panel had the new prediction command and
output. The generated description still named the previous matrix.
The checked plan refused it before proposing any work. Plain planning
offered four evaluations using the existing models. The earlier report
also caught the conflict, but without saying that the identities
differed. We counted no time win for avoiding those evaluations.

Checking the benchmark first also fixed a misleading diagnosis in
ordinary matrix reports. In all three older studies, changing the
benchmark title alone made the previous reader blame a recipe. An
exact match to the old panel had been the signal to use the older
recipe format. Losing that match made unchanged files appear to lack
the newer family links. Keep the exact check and identify the panel
before checking recipes against that choice of format.

### Measured decisions

The checked planner and the prepared Python control each returned
**77 correct answers across 11 conditions**. The earlier report
returned 56. These are repeated software checks, with seven calls per
condition including the warmup. There are three distinct legacy
diagnosis failures. All routes refused incompatible studies. The
difference was which file they identified. No read changed run history.

Median milliseconds after warmup are below. A dash indicates that
the older report blamed the wrong file on every call. The
[observations](b99-results.json) retain those timings too.

| Validation project | Edit | Python with pins | Prior report | Checked plan |
|---|---|---:|---:|---:|
| Byte decoder | None | 0.137 | 4.309 | 6.230 |
| | Recipe | 0.053 | 3.184 | 2.954 |
| | Benchmark | 0.126 | — | 2.827 |
| Character flow | None | 0.134 | 4.921 | 6.220 |
| | Recipe | 0.057 | 2.984 | 3.265 |
| | Benchmark | 0.112 | — | 3.833 |
| Plume | None | 0.107 | 7.600 | 7.544 |
| | Recipe | 0.051 | 4.219 | 4.093 |
| | Benchmark | 0.145 | — | 4.177 |
| Restored decoder | Mismatched identity | 0.128 | 4.067 | 3.052 |
| | Accepted child | 0.148 | 31.112 | 23.104 |

**No competitive time win.** Direct Python compared five already
identified files with prepared hashes. It did not need to open the
database, reconstruct a design or return a plan. We cross-checked
the expected hashes against each original Git snapshot. For the
mismatch the earlier expansion supplied the new identity and we
checked that replacing the old description alone reproduced the
expected bytes. The direct control therefore needs a trusted reference.
The older report read the existing scores on the completed child.
On empty studies we recognized its first missing build as a match
only for these controlled inputs.

### Approval and replay

On a separate recovery of the original decoder parent, the checked
child review matched the ordinary review. Switching back to the
mismatched branch produced no new review and using the existing review
failed before any run was added. Restoring the approved child allowed
the same review to launch four evaluations. The four fit IDs stayed
fixed, all 12 output files matched the earlier child byte for byte,
and the next plan had no builds.

The [ablation example](../../../examples/ablation-matrix/README.md)
used saved build reviews at both stages. Twelve fits and twelve
validation evaluations selected ReLU. It reduced mean absolute error
by 0.203 relative to the baseline on validation and 0.177 on test.
The final plan reused the eight selected fits and ran eight evaluations.
The independent NumPy check agreed on all 2,560 readings within
4.1e-7. Both follow-up plans had no builds. The retained 33-product
backup passed verification.

### Repeat

Use Python 3.12.3 with project dependencies, an isolated PostgreSQL
16 database and private product home. Set WORK to a new directory
outside Git. Use only disposable copies. The [driver](b99_replay.py)
checks out branches and commits title edits on detached heads.
Set B42 to the trusted case-regressions-2026-12-29 directory and
CHILD to the trusted decoder-traces-2027-01-01/child directory.
The local matrix-check-2027-01-01 archive retains both timing
attempts and the managed checks. The candidate was 84c737d7.
The older matrix module uses the same unchanged supporting modules.

```bash
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir -p "$WORK/study"
for project in byte-decoder character-flow plume-world
do
    git clone "$B42/$project/study.bundle" "$WORK/$project"
done
python -m tuldok_project recover-project "$CHILD/backup" "$WORK/study/workspace" \
    --expect 86d6ba48bb8e8bf6175d8f6812a19047841e56cdc6de6f625d0b78bdf7186fa2
git show c2c97950:tuldok_project/matrix.py > "$WORK/previous.py"
systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 2,4,6,10 python docs/plans/single-computer-ai-research/b99_replay.py \
    "$WORK" "$WORK/previous.py" "$WORK/summary.json" > "$WORK/times.jsonl"
```

The matrix, plan, impact and review suites passed 94 tests. CLI,
Python and build requests passed 88. Four focused tests passed after
adding discovery and changed-selection coverage. These overlap the
earlier suites. The headless browser staged both panels, built with
explicit approval and read the results without creating more runs.
All work was CPU only.
