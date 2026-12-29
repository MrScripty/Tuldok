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
