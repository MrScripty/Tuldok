# Does the calibration data explain the JEPA ranking reversal?

## W27 protocol

The [six pairs](jepa-readouts.md) and [twelve pairs](../../examples/plume-jepa/REPLICATION.md)
both used ordinary plumes to fit the final readouts. An ordinary
calibration set might disadvantage JEPA on narrower plumes. Test
that explanation by changing only the width of the 32 calibration
families to half their original value. Regenerate exactly the same
family IDs and commanded motions. Require distinct initial fields,
disjoint test families and exact reproduction of the ordinary
inputs. Use both original test widths without changing any cases.
This intervention changes the density profile and its consequences
throughout simulation, including total mass.

Freeze all 36 predictors and keep the original ridge penalty of 0.01
and free intercept. Learn gradient magnitude or learn density then
compute the gradient magnitude. Measure relative L2 error on the
same fronts. Also score the predicted density against density itself.
Average both futures equally within each family and families equally
within each seed. Compare JEPA minus direct for each readout.

The primary estimate is the change in the sharp test gap between
readouts (density route minus magnitude route) from ordinary to
sharp calibration on the twelve pairs. A negative value indicates
attenuation. Report the paired two-sided 95% t interval over seeds,
conditional on the panels and assuming roughly normal independent
seed contrasts. Require attenuation greater than one percentage point
and an interval below zero to support a meaningful reduction.
Check separately if the two mean rankings still reverse. Describe
the six-pair result and other outcomes separately. No pooling or tuning.

Use one CPU thread and hide CUDA. Verify all original forecasts,
compare a second solve and gradient calculation for every error to
1e-8 tolerance and run on the replay exports. Replays count once.
Keep individual scores. This test can identify sensitivity to readout
calibration. It leaves the effect of changing the data used to train
the underlying predictors unresolved.

## What changed when the calibration plumes matched?

**Both models improved on sharp plumes. The average winner still
depended on the readout.** The twelve-pair reversal grew from 9.21
to 10.57 percentage points. The change was +1.36 points (paired 95%
interval −0.29 to +3.01). This failed the planned attenuation test.
For six pairs the change was +1.98 points (−1.46 to +5.42). Neither
interval establishes that matching widths increases the reversal.

The table reports mean relative error on sharp test plumes in percent.
The first two measures estimate the strength of the same front. The
last column asks a different question, how close the recovered
density field is to its true value. Each cell shows **JEPA / direct**.

| Pairs | Calibration | Magnitude learned directly | Magnitude from density | Density itself |
| ---: | --- | ---: | ---: | ---: |
| 6 | Ordinary | 54.93 / 57.51 | 35.13 / 30.62 | 30.18 / 25.54 |
| 6 | Sharp | 46.84 / 51.33 | 33.47 / 28.90 | 27.68 / 23.45 |
| 12 | Ordinary | 54.79 / 59.07 | 35.48 / 30.54 | 31.18 / 26.94 |
| 12 | Sharp | 46.74 / 52.00 | 34.94 / 29.63 | 29.40 / 25.04 |

The largest gains came from learning magnitude on matching data.
That same intervention raised ordinary test error for both methods
in both cohorts. For example, twelve-pair JEPA magnitude error rose
from 45.94% to 52.27%. A narrower calibration distribution has a cost
outside that distribution. See [all seed means](jepa-calibration.csv)
in fractional units.

The data used to fit the probe explain some of the absolute error.
An ordinary-to-sharp mismatch is unnecessary for the reversal. The
[spatial intervention](https://github.com/MrScripty/Tuldok/pull/411)
shows how a probe can change the winner even on fixed features.
The [objective intervention](https://github.com/MrScripty/Tuldok/pull/414)
shows that a change in learning signal can shift which information
the probe recovers. These experiments leave room for an interaction
with the training distribution or architecture. All use one simulator.

## Reproduction

Protocol 454dea3d preceded the intervention at 9f68bf1d. On December
28, 2026 CPU PyTorch 2.14.0 reproduced both cohorts' original fields.
The NumPy check used augmented least squares and wrapped padding,
sharing the frozen forward pass. All 55,296 per-future errors agreed
within tolerance. Repeating on the separate replay exports produced
byte-identical score arrays and summaries. A separate calculation
of the paired changes directly from the arrays verified both intervals.
The private jepa-calibration-width-2026-12-28 study retains the scores,
checker and viewer.

Use the environment in the [replication](../../examples/plume-jepa/REPLICATION.md)
and the verified original product directories. From the repository root run

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python examples/plume-jepa/calibration_width.py six "$six" six.npz > six.json
python examples/plume-jepa/calibration_width.py twelve "$twelve" twelve.npz > twelve.json
```

Keys in the archive are calibration width, test width, measure and
subject, separated by slashes. Each matrix contains 64 rows in the
order of `ids` and two columns, continue then turn.
