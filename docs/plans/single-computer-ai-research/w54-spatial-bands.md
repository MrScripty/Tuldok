# W54 · Which spatial scales carry the change of winner?

The [original readout comparison](../../research/jepa-case-overlap.md)
found a reversal on many of the same plume families. Direct training
often wins on gradient magnitude calculated from density. JEPA often
wins when the readout learns magnitude directly. A spatial derivative
can amplify some errors. Does detail finer than four pixels determine
the difference? Test this retrospectively before inspecting band scores.

## Intervention and decision

Keep the six W17 and twelve W19 pairs separate. Use the frozen fields
from each fit on each of its original 64 families and two futures.
Split each 24 × 24 prediction into a broad component with radial spatial
frequency at most 6 cycles per grid and its complement. The boundary
has wavelength four pixels, where the axial centered difference has
maximum gain. Use the periodic grid and include the mean in the broad
component. Do not tune the boundary or change the truth.

For each pair take both combinations of one model's broad prediction
and the other's fine detail. Swap **before** computing gradient magnitude
on the density route. On the learned route swap the scalar predictions
themselves. Compute relative L2 error per future and weight futures,
families and fits equally. Report density itself separately.

On sharp plumes orient gains from the worse original model towards the
better one expected from previous results, JEPA for learned magnitude,
direct for the density route. Require both original gains to be positive
in each cohort. Call a band sufficient for most of the reversal only
if it delivers **more than half** of each original mean gain in both
cohorts both when swapped first and when swapped second. Evaluate broad
and fine by the same rule. Report interaction and individual fit counts,
including adverse changes. Ordinary plumes are a descriptive check.
Keep the per-future cells for reanalysis. No population or training
mechanism claim. A mixed field need not be realizable by either model.

## Verification

Use CPU with one math thread and CUDA hidden. Verify saved inventories,
seed identities, family order, targets and reconstructed endpoint fields.
Repeat from the separate rebuilds. Require matching decisions and
per-future errors within absolute and relative tolerance 1e-9. Check
the split with a direct trigonometric projection, relative scores with
a separate implementation, and the unmodified contrasts against the
previous family counts. Retain an analysis project linked to both source
studies in the collection. No training or evaluation of new candidates.

## Result and mean control

With the analysis at ce5c9d59, the broad band passed and fine detail
failed. The estimate includes a constant field. The derivative removes
a constant exactly in real arithmetic. On the learned route this part
could reflect a difference in average front strength alone.

Before computing the control, use the same decision and all the
same data. Repeat the donor exchange with only the spatial mean
versus its complement. Also exchange only the varying part of the
broad band, leaving the mean and fine detail together. Require the
varying broad part to pass the original two-order, two-cohort and
two-route decision to say spatial pattern alone suffices. Check that
the mean-only intervention leaves the via-density score unchanged
to 1e-9. This is a follow-up prompted by the result, without a new
holdout. Repeat from both exports with a separate computation.

## Verification on December 29, 2026

[Results](../../research/jepa-spatial-bands.md) and
[all contrasts](../../research/jepa-spatial-bands.csv).
The varying broad component passed. Mean alone failed. Independent
verification of the control first disagreed on one adverse count.
The derivative of a constant is zero, but floating-point differences
changed the sign of a tie. At 6dd94c49 both implementations check the
mean-only derivative scores against their invariant endpoints within
1e-9 before counting exact ties. No such adjustment applies elsewhere.

Both CPU builds then completed in 3.2 s each and planned zero further
work. On Linux with Python 3.12.3, CPU PyTorch 2.14.0 and one math
thread, extracting the original and replay inputs took 18.18 and
13.33 s. Maximum process RSS was 558,016 KiB. Each private Git bundle
is about 77 MiB and retains both source inventories, extracted
predictions and the three analysis revisions. No original fit changed.
The independent real sine and cosine calculation checked 165,888
errors per build at 1e-9 tolerance, the decisions and all 36 prior
per-seed reversal counts. Both exports passed product verification.

## Reproduction

From the application checkout set SIX and TWELVE to the retained W17
and W19 study directories containing outputs. Repeat with their separate
replay directories and a new ROOT and OUT. Keep both private. Preparation
reads the verified inventories, regenerates the test panels, runs the
saved models and checks both endpoint fields. Use the original trainer
environment. The prepared analysis itself requires only NumPy.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python examples/plume-jepa/prepare_bands.py "$ROOT" "$SIX/outputs" "$TWELVE/outputs"
git -C "$ROOT" init
git -C "$ROOT" add project code
git -C "$ROOT" commit -m 'Exchange spatial bands from W17 and W19'
python -m tuldok_project connect "$ROOT/project" python "$(python -c 'import sys; print(sys.executable)')"
python -m tuldok_project plan "$ROOT/project" steps/bands --save-review "$ROOT-plan.json"
python -m tuldok_project build "$ROOT/project" --review "$ROOT-plan.json"
python -m tuldok_project products "$ROOT/project" --save-to "$OUT"
```

Set ORIGINAL to the first project directory, FIRST and SECOND to the
two output exports. Run from the application checkout.

```sh
python examples/plume-jepa/verify_bands.py "$ORIGINAL" "$FIRST" "$SECOND"
python -m unittest discover -s tests -p test_jepa_spatial_bands.py
```

In report.json the selected component is broad, mean or pattern.
The remaining signal is called other. The errors.npz axes are seed,
donor combination, family and future. Donor order DD, DJ, JD, JJ gives
the selected component first and remaining signal second. D denotes
direct and J denotes JEPA. The saved analysis uses a custom step. It
has two source studies and no new training recipe.
