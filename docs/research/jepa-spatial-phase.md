# Is the plume forecast in the wrong place?

**A fixed position correction did little.** With the true future in
hand, moving each forecast separately narrowed the sharp-plume error
gap between JEPA and direct training. When we estimated one shift per
model on separate calibration examples, 11 of 12 models in each group
chose zero. The remaining shifts failed to narrow the gap on new scenes.

This tells us which errors we can correct after seeing the answer.
A misplaced front, the wrong shape and a missing peak can all move
the best alignment. This experiment alone cannot distinguish them.

## What changed between the tests?

We kept [the same 12 pairs](jepa-conservation.md) of frozen models
and their density readouts throughout. Each test forecasts step 16
from step 8 for both possible futures of 64 fresh families, with
matched commands for ordinary and sharp plumes. Each score divides
a squared error by the true field's total squared values. Smaller is
better. Gaps are JEPA minus direct. These scores measure **density**.
The earlier front-strength result involved taking a spatial derivative
or estimating its magnitude from local features. Fourier amplitude here
measures the strengths of spatial frequencies, a different quantity.

### 1. Separate errors in amplitude and phase

[Original protocol](../plans/single-computer-ai-research/w40-spatial-phase.md)
on families starting at 72000000. A periodic translation changes
phase while preserving amplitude. We separated mean density error,
amplitude error and the remaining phase contribution. These sum to
the full pixel error. Centered error excludes the mean term.

| Width and readout | Direct total | JEPA total | Amplitude gap | Phase gap |
|---|---:|---:|---:|---:|
| Sharp, raw | .075764 | .099947 | .008177 | .014764 |
| Sharp, projected | .063822 | .090020 | .010207 | .015991 |
| Ordinary, raw | .020807 | .029442 | .003575 | .004864 |
| Ordinary, projected | .019551 | .028148 | .003620 | .004977 |

For sharp raw fields the centered gap was .022941 (95% interval
[.000701, .045180]). Phase accounted for 64% of that mean gap.
The phase gap exceeded the amplitude gap by .006587
[−.000325, .013499]. Both contrasts were positive in 9 of 12 pairs
each. **The primary test missed** because the second interval includes
zero. We cannot conclude that phase explains a majority. The other
rows are descriptive. Projection enforces nonnegative density and mass.

### 2. Let each forecast move using the answer

[First exploratory control](../plans/single-computer-ai-research/w40-translation.md)
on families starting at 73000000. We tried all 9,216 periodic
quarter-cell displacements per field, including zero. We removed
the mean and the two Nyquist lines to allow real fractional shifts.
The removed lines cost .000041 direct and .000040 JEPA on sharp raw
fields. The denominator stayed unchanged.

| Panel and readout | Gap before | Best whole cell | Best quarter cell |
|---|---:|---:|---:|
| Sharp, raw | .020124 | .011843 | .007803 |
| Sharp, projected | .025047 | .016668 | .012766 |
| Ordinary, raw | .008696 | .007289 | .004969 |
| Ordinary, projected | .008892 | .007484 | .005166 |

For sharp raw forecasts the mean gap shrank by 61%. The starting
gap B had interval [−.003481, .043729], the remaining gap A
[−.010413, .026020] and B−2A [−.009739, .018774]. Neither required
lower bound for closing a majority was positive. This correction
uses the target for each prediction and cannot be deployed.

### 3. Learn a fixed correction without the test answers

[Second exploratory control](../plans/single-computer-ai-research/w40-fixed.md).
Minimize mean error over the same grid on families starting at
74000000. Freeze the best displacement separately for each model,
width and readout. Evaluate on families starting at 75000000.

| Sharp raw error | Unshifted | Fixed | Using each answer |
|---|---:|---:|---:|
| Direct | .071565 | .071305 | .055818 |
| JEPA | .091110 | .091141 | .064762 |

The initial gap was .019546 [−.000821, .039912]. With knowledge of
each future the gap shrank by .010602 [.004524, .016680], positive
in 9 pairs. The fixed reduction was −.000290 [−.000859, .000280],
positive in none. Twice the fixed reduction minus the answer-based
reduction was −.011182 [−.016918, −.005446]. Both criteria support
recovering less than half the alignment benefit with a fixed shift.
On ordinary fields every model chose zero. The remaining possibility
of sub-grid bias or scene-dependent motion is worth testing. On fresh
families, does the preferred displacement follow commanded velocity
more closely than rotated commands?

## Scope and replay

[Seed means](jepa-spatial-phase.csv) group the three test panels
in order, from offset through total, excluded through quarter, then
calibrated dy and dx and the three test scores. Each family and command
has equal weight. Intervals are two-sided paired t intervals over 12
seeds on fixed panels, assuming independent, approximately normal paired
differences. The controls reuse the fitted seeds. The intervals do not
cover selection across experiments, new simulations or model families.

Both CPU projects produced identical observation CSVs, 12,288 rows
per test. We independently reconstructed the readouts and projections,
checked the spectrum by dense transform, checked alignment by direct
phase ramps and checked calibration by inverse FFT. Each follow-up
built one step and reused earlier results. Build wall times for the
three stages were 12.0, 13.3 and 44.0 seconds, then 12.5, 15.9 and
38.7 seconds on replay. Both projects retain the protocol at each
cited commit in jepa-spatial-phase-2026-12-29.

To reproduce together, run from the repository root with local
PostgreSQL configured, Python 3.12, NumPy 2.3.5, CPU torch 2.14.0
and safetensors 0.8.0. Set W33 to the verified study/outputs or
replay/outputs export from jepa-conservation-2026-12-28. Set NEW
and OUT to fresh absolute paths outside this repository. This creates
a new project with all protocols together. Use the retained Git bundles
to inspect how the original experiment evolved.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python examples/plume-jepa/prepare_phase.py "$W33" "$NEW" --controls
git -C "$NEW" init
git -C "$NEW" add project code
git -C "$NEW" commit -m 'Freeze forecasts and controls'
tu connect "$NEW/project" cpu "$(command -v python)"
tu plan "$NEW/project" steps/phase steps/alignment steps/fixed
tu build "$NEW/project" steps/phase steps/alignment steps/fixed --yes
tu products "$NEW/project" --save-to "$OUT"
python examples/plume-jepa/verify_phase.py "$W33" "$OUT" "$OUT-phase.csv"
python examples/plume-jepa/verify_phase.py "$W33" "$OUT" "$OUT-aligned.csv" --alignment
python examples/plume-jepa/verify_phase.py "$W33" "$OUT" "$OUT-fixed.csv" --fixed
```
