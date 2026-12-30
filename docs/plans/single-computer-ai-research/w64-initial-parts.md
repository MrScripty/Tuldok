# W64 · Which initial weights changed the teacher comparison?

## Decision before training

W63 found a 4.83 point mean change in sharp density error difference
when replacing both sets of initial weights at fixed window stream 97.
Test that selected comparison on CPU, holding stream 97 fixed. Compare
the full JEPA teacher against the center projection. Let G(e,p) be
full minus center mean relative sharp density error in percentage
points for encoder initialization e and predictor initialization p.
Initialize the frozen teacher as a copy of that encoder. Negative G
favors the full teacher. Both students train from scratch.

Use k in 71, 83, 109, 127 and 139. For each k measure changes from
G(97,97) after replacing just the encoder and teacher, just the
predictor or both with k. Also report both minus the two single
changes. This interaction may amplify or cancel the effects.
Report paired absolute errors for each arm. Credit a part with
recovering most of the shift if its mean change exceeds half the
positive joint mean, all five changes are positive, and the same
mean criteria hold after each omission. Both or neither may pass.
Check ordinary density and ordinary and sharp learned edge magnitude
as secondary outcomes. These are targeted interventions on an existing
six-seed panel. No independent replication or population claims.
The teacher copy cannot be separated from the encoder in this design.

Run two seeds for eight updates as a pilot before the full 32 fits.
Keep 687 updates, batch 8, the same windows, algorithm and calibration
as W63. Compare all unchanged pairs against W63, verify the initial
parameter digests and streams, and independently recompute the scores
and readouts within 1e-8. Replay from a bundle and new storage. Require
equal parameters, windows, scores and prediction fields and zero
new builds on repeat plans. Allow at most four concurrent jobs under
a 5 GiB memory limit without swap and with CUDA hidden. Retain the
project, data, results, links, source revisions and failures.

## Reproduction

Use the CPU PyTorch, SafeTensors and NumPy environment from the
[teacher study](w60-teacher-neighborhood.md#reproduce-the-study) with
PostgreSQL 16 and CPython 3.12. Run from a trusted Tuldok checkout.
Set up separate empty project stores for study and replay. The two
Git checkouts have the same project ID. Choose separate database
URLs and storage homes. The full profile uses four one-thread jobs
under a shared 5 GiB memory limit without swap.

```bash
set -e
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
example=examples/plume-jepa
dest=$(mktemp -d)
root="$dest/study"
options=()  # use options=(--quick) for the pilot
python "$example/prepare_initial_parts.py" "$root" "${options[@]}"
git -C "$root" add project code
git -C "$root" commit -m 'Separate encoder and predictor initialization'
git -C "$root" bundle create "$dest/parts.bundle" initial-parts
git clone -q -b initial-parts "$dest/parts.bundle" "$dest/replay"
build_parts() {
  export TULDOK_DATABASE_URL="$1" TULDOK_PROJECT_HOME="$dest/$2-home"
  local project="$dest/$2/project"
  python -m tuldok_project connect "$project" python "$(command -v python)"
  python -m tuldok_project plan "$project" benchmarks/test
  systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 \
    python -m tuldok_project build "$project" benchmarks/test \
    --recipe-jobs 4 --evaluation-jobs 4 --yes
  python -m tuldok_project products "$project" --save-to "$dest/$2-output" --with-lineage
  python -m tuldok_project plan "$project" benchmarks/test
}
build_parts "$STUDY_DB" study
build_parts "$REPLAY_DB" replay
python "$example/verify_initial_parts.py" "$dest/study-output" \
  --replay "$dest/replay-output" "${options[@]}" > "$dest/verified.json"
```

To retain the actual Git parent, add `--bundle PATH` to the preparation
command with the trusted [W63](w63-seed-97.md)
seed-grid bundle at c144b28c for the full build or 33ad948c for the pilot.
Add `--parent PATH` to the verifier with the corresponding exported
products to check the historical controls. Without a bundle the generator
creates a new project from the teacher template. The new project records
design ancestry within the experiment. It has no historical Git parent.

## Results on 30 December 2026

Read the [findings](../../research/jepa-initial-parts.md) and
[full table](../../research/jepa-initial-parts.csv). We used the archived
W63 branch, verified its inputs, committed the protocol to the new project
and ran on CPU with CUDA hidden. The eight-fit pilot at 1a9e7db passed
before the full build at 36f9d39. The pilot and full plans required 10
and 34 steps respectively. Each final plan scheduled zero builds.

In both profiles the verifier rebuilt each starting parameter vector
from intact seeded networks and checked the ordered windows separately.
All 12 full-study fits with unchanged component pairings reproduced the
corresponding W63 tensors and measurements. The full replay used fresh
run IDs and storage. It matched every training report, tensor, prediction
array and result row. Refitting the readouts by augmented least squares
and recomputing the periodic gradients reproduced 32,768 errors within
1e-8. A separate calculation from the exported score rows checked all four
outcomes, single switches, interactions and omissions. Repeated fits do
not add observations to the comparison.

The verified backup restored the initial-parts branch and its seed-grid
parent in a separate store. Reconnecting the environment scheduled no
builds. The recovered export agreed byte for byte with the 65 original
products. The local library retained all 144 entries and added the new
study. The Map shows one design root and all single-factor comparisons.
For example, center-e97-p71 branches from jepa-e97-p71, which branches
from jepa-e97-p97. The `seed` field is the common window-stream anchor.
The two component donors are separate settings. Interpreting the 32
recipes as independent seeds would be incorrect.

The desktop chooser opened the editable project. The Map led back to
the weights-and-windows study through research and Git history. The
installed library refreshed without changes. Browser checks covered
desktop and mobile widths, sign-out, reload and all 64 report views.
The private jepa-initial-parts-2026-12-30 archive contains the source
bundles, products, backups, reports, checksums and verification logs.

We also generated a fresh full project without a parent bundle at
230cffc. Two logging files differed from the historical checkout,
so we rebuilt all 32 fits and evaluations. All dataset arrays, training
reports, tensors, prediction fields and score rows matched the archived
branch exactly. The pilot verifier rejected reuse of its own export as
a replay. The CPU JEPA suite passed 45 tests on this branch and 52 in
a combined checkout with the prior study and the forecast trace change.
