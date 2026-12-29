# W41 · Can commanded motion predict the position error?

In W40, knowledge of the true future helped align individual fields.
A constant displacement learned on other scenes did little. Check
whether a scalar correction along commanded motion transfers to
unseen scenes and selectively helps JEPA. Use 24 frozen W33 weights
from the original and independently replayed projects. No training.

## Design before reading results

Use simulator step 8 to forecast step 16. For each future, average
the two velocity components over space at each step and sum them
over the eight steps. The periodic background averages to zero.
This leaves the uniform steering command, with opposite signs on the
two branches. Preserve the true commands as inputs to both models.

Within each fitted seed, model and width use 64 calibration families
starting at 76000000. Choose the scalar that minimizes mean squared
relative density error after shifting the raw forecast by that
multiple of the command. Search from −1 to +1 in steps of 1/16 with
ties going to the smallest absolute value, then positive. Positive
means moving further in the commanded direction. Fit the same grid
on a perpendicular vector rotated by 90 degrees. In both directions
freeze the selected coefficient before evaluating the 128 new
families beginning at 77000000. Keep both commands and both widths.
Check distinct initial fields across the new panels and W33 and W40.

Use Fourier translation with the Nyquist frequency set to zero in
the phase ramp on each axis. This holds that axis's ambiguous
component fixed while preserving real fields and all spectral
magnitudes. Score all pixels, including the mean. Normalize squared
error by summed squared truth in each field. Give commands equal
weight within family, families equal weight within a fitted model
and fitted seeds equal weight across the twelve pairs. Also measure
front strength derived from the corrected density and the directly
learned magnitude shifted by the same displacement. These secondary
comparisons use their own target energy and no further tuning.

## Decision

For sharp plumes let G be the uncorrected JEPA minus direct gap,
J and D the separate improvements from parallel correction (before
minus after), and R the JEPA improvement minus direct improvement
for perpendicular correction. Require positive lower endpoints for
G, J, J−D and J−D−R to support a preferential, direction-specific
benefit. Only if those pass, use 2(J−D)−G to check whether a majority
of the observed gap was recovered. A wholly positive interval supports
more than half, a wholly negative interval less. Report all contrasts,
both arm means, coefficient choices and reversals regardless of outcome.

Use two-sided 95% paired t intervals across fitted seeds, conditional
on fixed calibration and test families. Assume independent approximately
normal seed differences. These seeds have been studied before.
Width controls and both front measures are descriptive. Successful
correction would identify a predictable output error. It cannot
attribute the original error to a particular layer or learning rule.

Reconstruct forecasts independently from W33 states and readout
calibration. Verify all test rows and calibration choices with a
separate translation implementation to 1e-9 absolute and relative
tolerance. Include a known displacement and reversed steering control.
Use CPU only with one math thread, a maximum of 0.1 run hours and
0.1 GB of output per project. Retain each project and its evidence.
