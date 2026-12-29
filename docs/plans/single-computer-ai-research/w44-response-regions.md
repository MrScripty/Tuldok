# W44 · Where does the density response go wrong?

[W43](https://github.com/MrScripty/Tuldok/pull/451) found that JEPA
predicted smaller changes and that even the best single nonnegative
multiplier on each half difference left a gap in both cohorts. Does
that residual gap concentrate at moving fronts even after accounting
for the amount of true change there?

## Freeze before looking at regional results

Reuse all 36 W17 and W19 frozen models and calibration readouts. Use
the two opposite full steering commands between steps 8 and 16. Check
the same 128 sharp scenes beginning at 80000000 against W43. Decide
on 128 fresh sharp scenes starting at 81000000. Report the same new
families at ordinary width as a sensitivity check. Check distinct
starting fields against training and calibration. Each pair of commands
stays together. Do not treat different widths or replays as new fits.

Use a single region assignment for both branches and both models.
A front cell has gradient magnitude at least half the peak in either
true future, using centered periodic differences and each future's
own peak. Of the remaining cells a core cell reaches a quarter of the
peak density in either future. Everything else is background. Repeat
with 40% and 60% gradient cuts. These descriptions are operational.
Masks require the answer and can differ in size and signal strength.

For each case form half the branch difference for prediction and truth.
Divide all regional sums of squares by the same mean squared norm of
the two true fields. Measure the raw error, true change energy and error
after scaling the predicted difference by the best nonnegative scalar
for that case across the entire grid. No regional fitting. Preserve
the midpoint. Require all regional contributions to sum to their
corresponding full field values. Report area and energy shares.

Let D be JEPA minus direct error after scaling and F its contribution
in front cells. Let S be the fraction of true change energy in front
cells. Decide whether the front contribution is a majority and whether
it is unusually large relative to the signal. For the main cut on
fresh sharp scenes require positive lower endpoints for D, F − D/2
and F − S D in both the six and twelve pairs. Compute contrasts within
family before averaging equally over families per seed. Report each
component even on failure, with two-sided 95% paired t intervals over
seeds assuming independent approximately normal contrasts for this
fixed panel. Show the count of positive seed means. Other cuts and
panels are descriptive. The conjunction needs all six bounds. This
does not identify the cause during training.

Use CPU with one math thread, no GPU, 0.2 wall hours and 0.15 GB
outputs per diagnostic. Retain the complete study, protocol and
receipts. Check raw full-strength scores and prior seed means against
W43. Independently recompute all regions, per-case scores and paired
decisions within 1e-8. Require byte-identical second build from the
independent retained exports. Adding the diagnostic must preserve
the earlier run IDs and editing the study note must schedule no work.

## Follow-up after the spatial test missed

Front cells accounted for most of the remaining difference on fresh
sharp scenes. The interval for the excess relative to signal included
zero in both cohorts. The original regional means suggested a positive
gap at the front and a smaller negative gap in the background before
rescaling. Check whether the apparent shift in error location with
rescaling repeats across seeds. This analysis uses the same data
post hoc. Report paired differences for the raw front enrichment,
and raw minus adjusted gaps by region, on the main cut. Compare these
to the whole gap removed. No model or region changes. Preserve the
original decision and do not treat this as independent confirmation.
