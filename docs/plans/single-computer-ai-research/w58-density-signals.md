# W58 · Does a local density estimate contain the useful front signal?

## Protocol before scoring

At ed12f945, [W55](../../research/jepa-pattern.md) gave JEPA the
lower learned front error but direct training the better density
forecast. Computing a gradient reads nearby cells. To separate that
access from the information at one cell, give a new decoder **only**
the density forecast at that cell. How much does the learned magnitude
forecast add once we have this estimate? Does that explain why the
ranking changes?

Reuse both W55 cohorts, both widths and the same families. This is
an exploratory analysis of an existing test panel. Recompute the
forecasts from both frozen checkouts. Require identical arrays to the
respective W55 exports. Do not refit any network. Within each model,
fit ordinary least squares with an intercept to true centered gradient
magnitude at step 16. Use only the 32 calibration families starting
at 91000000, with both commands. Pool cells and commands for fitting.

Compare five predictions on the 64 families starting at 92000000.

1. The original learned magnitude M.
2. An affine recalibration of M.
3. A cubic in the local predicted density D.
4. The same cubic plus a linear term in M.
5. The centered gradient magnitude calculated from neighboring D.

Use no clipping. The cubic allows a curved relationship between local
density and front strength. Repeat with just a linear term in D. Fit
on ordinary fields first, evaluating both widths. Repeat on sharp
fields with sharp calibration to test sensitivity to the width shift.
Keep ordinary calibration on sharp test fields primary.

Use relative L2 per future, averaging commands within family, then
families within fit and fit pairs within cohort. Express all gaps as
direct error minus JEPA error. Define added value as density-only
error minus joint error for each model. JEPA's excess added value
equals the joint gap minus the density-only gap.

Call the extra local signal a substantial explanation here only if,
in each cohort, the original and joint gaps favor JEPA, the density-only
gap does not, JEPA gains from adding M and its excess gain exceeds
half the original gap. Report all single-pair omissions and whether
the rule holds throughout. Compare the joint gap to the recalibrated
M gap. Even a positive result would only establish predictive value
beyond this family of local functions. It cannot isolate a training
cause or rule out richer functions of density.

Run twice in separate Tuldok projects branched from the corresponding
W55 commits, with CUDA hidden, a 4 GiB limit and one math thread.
Require byte-identical numerical products and zero builds on repeat.
Check all scores, fit rows and summaries against a second implementation
from the W55 exports to 1e-8 absolute and relative tolerance. Keep both
projects and backups. Add the study and its sources to the native Map.
