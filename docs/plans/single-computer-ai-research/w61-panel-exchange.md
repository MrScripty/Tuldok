# W61 · Does the density difference follow the fits or the plumes?

## Before running the exchanges

W60 found that restricting the teacher to the center improved the
mean sharp density error by about 0.07 percentage points in six
pairs and 2.60 in twelve. Averaging each family over paired seeds
also showed an improvement on every twelve-pair test family.
Those studies differed in training, calibration and test families.

Separate these sources by crossing the two sets of frozen fits with
both ordinary calibration panels and both held evaluation panels.
Use all 72 trained models, their original test fields and 32-family
calibration panels. Require disjoint family IDs across train,
calibration and evaluation, within and across cohorts. Preserve
the two futures under one family. Refit only the linear density
and edge probes with the original ridge and unpenalized intercept.
Never fit on test data. Repeat on ordinary fields as a control.
No training, new independent evidence or model selection.

For each combination let the response be mean JEPA error minus
center-only JEPA error in **sharp density**, in percentage points.
Average relative L2 errors over futures, families and paired seeds
in that order. The contrast to explain is the twelve-pair response
minus the six-pair response with their original panels. For each
of the six orders of switching the three factors from six to twelve,
record the change at each switch. Average these marginal changes
over the orders, assigning interactions symmetrically. They must sum
to the original contrast. Report all eight cells so this convention
cannot hide a sign change.

Call a factor dominant only if the full contrast is positive, its
average contribution exceeds half the contrast, and all four
conditional switches for that factor are positive. Require this
also after dropping any one paired seed in either cohort. Keep
training seeds and training families together as one factor. A
fit effect cannot identify which of those mattered. Report the
radial intervention, signed slopes, learned magnitude and magnitude
from density as descriptive checks. Keep direct training as a
reference. Distinguish a change in the gap from its absolute size.

Run on CPU with a 4 GiB ceiling and one math thread. Require agreement
on every original per-future score within 1e-8. Recompute every
exchanged score using an independent fit and periodic stencil within
1e-8. Require identical numerical exports in a fresh project replay,
verified product inventories and backups, zero work on a repeat plan
and both source projects visible in the research Map.
