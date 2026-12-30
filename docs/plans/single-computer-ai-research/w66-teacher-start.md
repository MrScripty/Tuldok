# W66 · Does the seed 97 advantage follow the starting teacher or the student?

## Decision before training

The [weight and window intervention](w63-seed-97.md) reset the student
and its moving-average teacher together. Separate them on the same
ordered stream of training windows (97). Cross six intact student
draws (encoder and predictor together) with six initial teacher draws
from seeds 71, 83, 97, 109, 127 and 139. For every cell train both the
full and center-projected teacher variants from scratch. Use the same
687 updates, EMA rate 0.01, calibration families and evaluation as W63.
Only the starting target network changes at fixed student and view.

Let G(s,t) be the full minus center relative sharp density error in
percentage points. Negative favors full. For each other seed k compare
G(k,97), G(97,k) and G(k,k) to G(97,97). Record the student, teacher
and joint shifts and the joint shift minus both single shifts. Credit
a component with most of the shift only if all five single shifts are
positive, the mean joint shift is positive and the mean single shift
exceeds half the joint mean both overall and after every donor omission.
Both or neither may pass. Also average each component over all six
settings of the other. Compare mismatched versus matched absolute
errors separately for each arm, weighting the 30 and 6 cells equally
within each group. A mismatch changes the starting alignment too.

Ordinary density and ordinary and sharp learned edge magnitude are
secondary. This is a targeted follow-up on selected fits with shared
cases and a single window order. Avoid population and independent
replication claims.

Pilot two seeds at eight updates before the full study. Require exact
W63 matched controls, independent checks of initial weights and ordered
windows, readout and field error checks within 1e-8, replay from a Git
bundle in new storage with fresh run IDs, equal reports, tensors,
forecasts and scores, and zero planned rebuilds. Use CPU with CUDA
hidden, four single-thread jobs and a shared 5 GiB limit without swap.
Retain projects, backups, ancestry, results and failures.

## Reproduction

Use the [teacher study CPU environment](w60-teacher-neighborhood.md#reproduce-the-study)
with PostgreSQL 16. From the repository root provide STUDY_DB and REPLAY_DB
as distinct empty database URLs. This example generates a new project.
To reproduce the archived branch with its Git parent instead, add
`--bundle PATH` pointing at the trusted W63 seed-grid bundle for the
selected profile. Add `--parent DIRECTORY` to the verifier for the
corresponding W63 product export.

```bash
set -eo pipefail
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=""
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
ex=examples/plume-jepa
dest=$(mktemp -d)
options=()  # use options=(--quick) for the eight-update pilot
python "$ex/prepare_teacher_start.py" "$dest/study" "${options[@]}"
git -C "$dest/study" add code project
git -C "$dest/study" commit -m 'Cross teacher and student starts'
git -C "$dest/study" bundle create "$dest/project.bundle" teacher-start
git clone -q -b teacher-start "$dest/project.bundle" "$dest/replay"
run_teacher_grid() {
  export TULDOK_DATABASE_URL="$1" TULDOK_PROJECT_HOME="$dest/$2-home"
  local project="$dest/$2/project"
  python -m tuldok_project connect "$project" python "$(command -v python)"
  systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 \
    python -m tuldok_project build "$project" benchmarks/test \
      --recipe-jobs 4 --evaluation-jobs 4 --yes
  python -m tuldok_project products "$project" --save-to "$dest/$2-export" --with-lineage
  python -m tuldok_project plan "$project" benchmarks/test
}
run_teacher_grid "$STUDY_DB" study
run_teacher_grid "$REPLAY_DB" replay
python "$ex/verify_teacher_start.py" "$dest/study-export" "${options[@]}" \
  --replay "$dest/replay-export" > "$dest/results.json"
```

## Evidence on 30 December 2026

[Results and limitations](../../research/jepa-teacher-start.md) ·
[All 144 comparisons](../../research/jepa-teacher-start.csv)

The protocol at ca58147f preceded training. Its original label W65
also appears in the immutable study note. The merged
[paired switch comparison](https://github.com/MrScripty/Tuldok/pull/573)
already used W65, so this study is indexed as W66.

The pilot completed 17 runs. Study 593e6c6 on branch `teacher-start`
descends from c144b28 on `seed-grid`. The study and bundle replay each
completed 145 runs with isolated PostgreSQL 16 databases and product
homes. The pilot verifier rejected its own export as a replay.
Verification with 8296a4dc checked the initial parameter vectors and
ordered windows, matched all 12 diagonal fits to W63 and compared
the loss and gradient norm at every step. Every training report,
tensor, forecast array and score row matched the replay. A separate
least-squares fit and periodic finite differences reproduced all
73,728 errors within 1e-8. A second reader recomputed the four
outcomes, interventions, omissions and decisions from exported rows.

The post hoc [first batch check](w66_first_batch.py) reproduced every
logged first loss exactly. It compares two forward passes with the
original training loss. The study and replay returned identical tables.

```bash
PYTHONPATH="$PWD:examples/plume-jepa" python \
  docs/plans/single-computer-ai-research/w66_first_batch.py "$dest/study-export"
python -m tuldok_project compare-saved-switches "$dest/study/project" "$dest/study-export" \
  test sharp_field --arms objective center jepa --factors seed teacher_seed \
  --anchor 97 --average-over future continue turn --majority increase --json
```

The generic offline comparison at d890c694 reproduced both arm means,
gaps, changes, interactions, averages, omissions and decisions on all
four outcomes in both exports. All 1,224 numerical checks agreed within
6e-11 percentage points. The paired switches use only the anchor and
15 combinations. The mismatch averages in the study use all 36 cells.

The verified backup recovered the branch and its Git parent with all
145 products byte-identical after export and no planned builds. The
desktop collection retained all 145 earlier entries and added the new
study. The JEPA chooser opened the editable project. In Chromium at
390 and 1440 pixels, Map led from Small research experiments to this
study through library search. The study links back to the weights and
windows experiment. It has six design roots, one per student. The path
from center-s97-t71 to jepa-s97-t71 to jepa-s97-t97 changes one setting
at a time. Refresh found no library changes. The local report passed
all 144 selections at each width. No human navigation time was measured.

After integrating the encoder and predictor controls, 56 CPU JEPA tests
passed at 161d4d2c. The shared generator reproduced both W64 and W66
project definitions for both profiles, with and without the historical
parent, excluding the new project ID. We rebuilt all 72 fits and
evaluations on a newly generated project at 3ddfd86. The data arrays,
reports, complete loss and gradient traces, tensors, forecasts and scores
matched the archived study. Four verified backups and the local checks
are retained under `jepa-teacher-start-2026-12-30`. These repeats add
no independent evidence for either teacher.
