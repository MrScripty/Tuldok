# W60 · Does the teacher's spatial context explain the readout gaps?

## Decision recorded before training

The [spatial access comparison](../../research/jepa-spatial-access.md)
used the original six and twelve paired seeds. On sharp plumes JEPA
lost on density and won when local features predicted signed gradient
components. Test whether removing directional information from the
future patch during training erases most of the latter advantage.

Repeat both historical panels separately. Keep 96 training families,
32 ordinary calibration families, 64 test families, action sequences,
initialization, student, EMA update and sampled windows fixed within
each seed. Repeat direct density training (698 updates) and ordinary
JEPA (687). Fit two more JEPA models from scratch at 687 updates.

* **Radial** averages each first teacher kernel over the four quarter
  turns. This preserves the center, the sum of the axial weights and
  the sum of the diagonal weights. A patch and its quarter turn then
  have the same representation up to floating point error.
* **Center** puts the sum of all nine weights on the central cell.
  The teacher loses even symmetric neighborhood information.

Keep periodic dense convolutions and their declared MAC budget.
Projection arithmetic is outside that budget. Both preserve constant
field response for a fixed teacher but can change signal variance,
frequency response and the subsequent student and teacher trajectory.
An effect would implicate this intervention in this simulator. It
cannot prove a unique mechanism or a general advantage of JEPA.

## Measurements

Use ordinary calibration only, ridge 0.01 with free intercept and
per-future relative L2 error. Average the two futures per family, then
families within each fit. Compare paired seeds within each cohort.
The primary outcome is sharp gradient magnitude from separately
fitted signed components. Let D, J and R be mean errors of direct,
unmodified JEPA and radial. Require D > J and R − J > (D − J)/2
in each cohort and after every single paired seed omission. Report
paired effects, ranges and exceptions. No pooling and no new
independence claim from these previously examined panels.

Apply the same rule descriptively to center and to predicting scalar
magnitude directly. For actual density and magnitude calculated from
predicted density, check J > D and J − R > (J − D)/2, also for
center. Include ordinary panels and failures. A reversal past the
control counts as crossing halfway. Do not select a model on these data.

## Checks

Use CPU only, two cores and 4 GiB per project, one math thread per
worker. Exercise a quick project first. Check historical control
backbones exactly, identical common training prefixes, held errors
against independent least squares and periodic differences within
1e-8 absolute error, and exact scores and tensors after a clean replay.
Retain both study projects with parent revisions and new design edges.
Verify exported products, backup receipts and zero remaining work.

## Reproduce the study

Use CPython 3.12, CPU PyTorch, NumPy, SafeTensors and a configured
local Tuldok project profile. Run from the Tuldok checkout. Give each
run a new empty destination on a disk with space for the plan. Choose
the cohort before training. For the pilot, add `--quick` to preparation
and use `quick` as the verifier profile.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
example=examples/plume-jepa
cohort=six  # or twelve
dest=$(mktemp -d)
root="$dest/workspace"
python "$example/prepare_teacher.py" "$root" "$cohort"
git -C "$root" init -b teacher
git -C "$root" add code project
git -C "$root" commit -m 'Compare the teacher views'
tu() { python -m tuldok_project "$@"; }
tu connect "$root/project" python "$(command -v python)"
tu plan "$root/project" benchmarks/test --impact
tu build "$root/project" benchmarks/test --recipe-jobs 2 --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$dest/outputs" --with-lineage
tu plan "$root/project" benchmarks/test --impact
python "$example/verify_teacher.py" "$dest/outputs" "$cohort"
```

For historical comparison supply `--historical` and the original
six-pair readout or twelve-pair replication product directory.
For replay clone the committed project into fresh storage with a
separate database and project home. Repeat from the connection step
and supply the second export with `--replay` when verifying the first.
The original six-pair export omitted the training-only direct head.
Compare the available backbone, calibration and probe tensors and
the training records. Check all tensors including the head on replay.

The retained projects start with the corresponding historical source
revision as their Git parent. To preserve this link when preparing a
new study with those sources, fetch the trusted parent into the new
repository and set the initial branch to that revision with
`git reset --soft` before staging the complete generated tree with
`git add -A`. Use a new repository only. Project IDs remain distinct.
The Map design links describe controlled changes. Every fit starts
from its own seeded initialization.

## Verification on 30 December 2026

The study ran at 34e9e5a3 after b9760f63 fixed the decision. Use the
[results and interpretation](../../research/jepa-teacher.md) and
[unrounded seed means](../../research/jepa-teacher.csv). Both cohorts
passed the primary rule, including every single deletion. Neither
teacher change explained the learned magnitude advantage or the
density deficit consistently across sharp panels.

| Panel | Project commit | Parent | Fits | Evaluations | Verified runs per copy |
| --- | --- | --- | ---: | ---: | ---: |
| Pilot | 5ad664f | 3c3aca5 | 8 | 8 | 17 |
| Six | d61d794 | 3c3aca5 | 24 | 24 | 49 |
| Twelve | 343206e | 3baf64d | 48 | 48 | 97 |

The first pilot wrapper expected the plan's build count to equal
launches. It stopped before building. The plan counted ten definitions,
including one benchmark that launches eight evaluations. Correcting
the wrapper allowed all 17 runs. Use `plan --impact` for launch limits.

Separate clones and empty PostgreSQL databases repeated the two full
studies. Verifier c9eb7bac checked the historical inputs, network
tensors, paired initial states and window prefixes. Its independent
NumPy least squares and periodic stencils agreed with all 73,728
per-future errors within 1e-8. All replay tensors, predicted fields and
scores matched exactly with distinct run IDs. All four backups verified
and all four plans had zero builds. The 59 JEPA and plume tests passed.

A fresh recovery of the six-pair backup reused all 49 products.
Reconnecting the interpreter and committing a note scheduled nothing.
Changing only the benchmark array writer from compressed to uncompressed
scheduled one definition and 24 launches. All 24 evaluation IDs changed.
The dataset and all 24 training IDs remained identical. Arrays and
scores matched exactly. The first verification wrapper omitted a path
variable. Supplying the original six-pair export fixed the check with
no new runs.

The desktop Map retains both studies and their parents. Search for
**Teacher neighborhood**. Check **Study family** for the earlier
experiments and **Models** for each JEPA control and its three branches.
The private jepa-teacher-2026-12-30 archive includes bundles, profiles'
product exports, backup receipts, browser checks and verification logs.
The pilot and storage-only recovery rehearsal are separate from the
two research entries. This is same-machine evidence.
