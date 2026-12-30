# W63 · Does seed 97 follow the starting weights or the training windows?

## Decision before training

In the [training-scene exchange](https://github.com/MrScripty/Tuldok/pull/551)
one of the six paired seeds, 97, consistently favored the full JEPA
teacher on sharp density. Diagnose this selected example in the
[original six-pair project](w60-teacher-neighborhood.md). Keep its
96 training families, 32 calibration families, 64 test families,
optimizer, learning rate and 687 updates. Cross all six starting
weight seeds with all six original sampling streams (generator seed
one greater than the stream label). Fit both full and center-only
teachers in each cell. Keep order fixed within a stream. A stream
changes which windows occur, their frequency and their order.

Define G as full minus center relative density field error, in
percentage points on sharp plumes. Positive favors center. Average
the two futures within each family, then average across families.
For each other seed k compare four cells. The original difference
is G(k,k) − G(97,97). Change initialization alone to get G(k,97)
or sampling alone to get G(97,k). Report each change from G(97,97),
their interaction and the mean of each change over the five k.

Call a single switch sufficient to recover most of the difference
only when the mean original difference is positive, the switch
recovers strictly more than half of that mean and the change is
positive for all five alternatives. Require the first two conditions
again after dropping each k. Both or neither may qualify. Also show
the entire grid and the matched averages across all six settings of
the other factor. Report ordinary density and learned edge magnitude
as secondary checks. No additional test families, independent
replicates or statistical significance claims. This cannot establish
the cause of the entire six-versus-twelve comparison.

Use a separate two-by-two quick rehearsal first. Then run on CPU with
CUDA hidden, at most four jobs, one math thread each and a shared
5 GiB ceiling with swap off. Require historical diagonal agreement,
identical initialization hashes down each fixed-initialization group
and window hashes across each fixed stream, and exact replay from
a clean bundle and fresh storage. Independently recalculate scores
from the saved predictions and refit readouts by augmented least
squares within 1e-8. Retain the Git projects, outputs, study links,
replay instructions and verified backups. Check that a repeat plan
schedules nothing.

## Reproduce the experiment

Use a local Tuldok profile with PostgreSQL, CPython 3.12, CPU PyTorch,
NumPy and SafeTensors. Start at the Tuldok checkout. Generate and
build the [W60 teacher](w60-teacher-neighborhood.md#reproduce-the-study)
for six pairs, keeping its Git branch named `teacher` and exporting
the benchmark products. Use the same checkout for both projects.
For the two-seed pilot, generate that teacher with `six --quick` and
choose `profile=quick` below. Set TEACHER to the teacher repository
root and ORIGINAL to its exported products directory.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
example=examples/plume-jepa
dest=$(mktemp -d)
profile=six
options=()
if [ "$profile" = quick ]; then options=(--quick); fi
git -C "$TEACHER" bundle create "$dest/teacher.bundle" teacher
root="$dest/workspace"
python "$example/prepare_seed_grid.py" "$dest/teacher.bundle" "$root" --generated "$profile"
git -C "$root" add project
git -C "$root" commit -m 'Cross initial weights with sampled windows'
git -C "$root" bundle create "$dest/project.bundle" seed-grid
run_grid() {
  python -m tuldok_project connect "$1/project" python "$(command -v python)" &&
  python -m tuldok_project plan "$1/project" benchmarks/test --impact &&
  python -m tuldok_project build "$1/project" benchmarks/test --recipe-jobs 4 --evaluation-jobs 4 --yes &&
  python -m tuldok_project products "$1/project" --save-to "$2" --with-lineage &&
  python -m tuldok_project plan "$1/project" benchmarks/test --impact
}
run_grid "$root" "$dest/outputs"
python "$example/verify_seed_grid.py" "$dest/outputs" "$ORIGINAL" "${options[@]}"
```

Use trusted local inputs. The generated path compares files under code
and project against the current template, ignoring just the project ID.
The archived experiment used the W60 pilot at 5ad664f or the six-pair
teacher at d61d794 directly. For those two Git bundles omit `--generated`.
The archived grid also includes the original decision in project notes.
A new template reproduction tests its own teacher controls. It need
not recreate a historical Git identity or runtime library.

For replay switch to an empty database, project home and settings
file in the same shell. Keep the same interpreter and thread limits.
Apply the memory ceiling to the whole build, including its workers.

```bash
git clone -b seed-grid "$dest/project.bundle" "$dest/replay"
run_grid "$dest/replay" "$dest/repeated"
python "$example/verify_seed_grid.py" "$dest/outputs" "$ORIGINAL" \
  "${options[@]}" --replay "$dest/repeated" > "$dest/verified.json"
```

The verifier checks all product digests, distinct replay runs, exact
teacher controls on the diagonal, matched initial and window hashes
off the diagonal, and recomputed per-future errors. The returned
`cells` contain error fractions. The [CSV](../../research/jepa-seed-97.csv)
multiplies them by 100 and subtracts center from full before rounding.
`results` records individual changes, averages, all five omissions,
row and column means and the decision for each target. A two-seed
pilot cannot check omissions and returns no decision.

## Results on 30 December 2026

[Seed 97's advantage followed the initial weights](../../research/jepa-seed-97.md).
The weight switch recovered 4.833 of 5.591 points on sharp density.
The stream switch recovered 0.402 points. Only the weight switch
passed the declared rule. The ordinary magnitude check passed neither
switch. The selected pair cannot explain the whole cohort difference.

Protocol ef1c2b65 preceded training on CPU with CUDA hidden, one math
thread per job, four jobs and a shared 5 GiB ceiling without swap.
The pilot completed 17 runs. Full project c144b28 and its fresh clone
each completed 145 runs with separate PostgreSQL databases and product
homes. All three plans subsequently needed zero builds. Three backups
verified without warnings. All 307 run IDs were distinct.

Verifier d61f07c7 matched the 12 original diagonal models, every
initialization and sampling hash, and all replay tensors, prediction
fields, training reports and score rows. Independent least squares
and periodic stencils reproduced all 73,728 per-future errors within
1e-8. A separate reader averaged the saved rows and checked every
omission and decision. Passing the same pilot export twice was refused.

The first combined test run exposed a native PyTorch reimport when
a temporary module patch ended. Loading the native libraries first
fixed the fixture. All 48 tests matching `test_*jepa*.py` passed
on the branch and with main at ddeaf61a. A generated six-pair bundle
produced the same recipes as the historical study. Its new ID and
the historical protocol note differ. Only the archived inputs
underwent the full training and replay above.

A separate recovery into empty storage retained the Git parent,
active branch and all 145 exported products byte for byte. After
reconnecting the environment it scheduled no builds. The local
library retained the original 143 entries and added one study.
Desktop checks followed both study and Git ancestry and the design
path from center-i97-w71 through jepa-i97-w71 to jepa-i97-w97.
The chooser opened the new checkout. Refresh left the map unchanged.
Browser checks covered search, reload, sign-out and all four report
views at 390 and 1440 pixels. The private jepa-seed-97-2026-12-30
archive contains the bundles, exports, receipts and checks.
