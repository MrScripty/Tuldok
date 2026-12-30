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

## Results and verification on 30 December 2026

The [eight combinations](../../research/jepa-panel-exchange.md)
gave a 2.53267-point increase in the center-only density benefit.
The three contributions were 1.19260, 1.06421 and 0.27586 points.
None met the dominance criterion. The protocol was committed at
8995b77d. The analysis at 605b48b4 prepared projects 7a02b05 and
9a885ec from the W60 study and its separate replay respectively.
Each had a new project ID. The checkout used the six-pair project
d61d794 as the Git parent and included both original inventories.
Tuldok linked both teacher studies on Map refresh.

In each project the independent NumPy solve and periodic stencil
checked all 294,912 per-future errors. The 73,728 original errors
also matched the teacher exports within 1e-8. The weighted four
conditional differences matched the six-order attribution. The
errors, 64 summary cells, 48 factor rows and 864 seed omission rows
were byte-identical across projects. Both product exports and
backup receipts verified and both repeat plans scheduled zero
launches. The exchange step took 35.1 and 38.6 seconds on CPU.
These are observations on a shared desktop.

## Reproduction

Use trusted W60 full product exports for SIX and TWELVE, including
the original manifests. Use CPython 3.12, CPU PyTorch, NumPy and
SafeTensors with a local Tuldok profile. Start at the repository root.
The preparation step copies verified probes and panels into the new
Git project. Keep these files private.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
example=examples/plume-jepa
dest=$(mktemp -d)
root="$dest/workspace"
python "$example/prepare_panels.py" "$root" "$SIX" "$TWELVE"
git -C "$root" init -b exchange
git -C "$root" add code project
git -C "$root" commit -m 'Exchange calibration and test families'
tu() { python -m tuldok_project "$@"; }
tu connect "$root/project" cpu "$(command -v python)"
tu plan "$root/project" steps/effects --impact
tu build "$root/project" steps/effects --yes
tu products "$root/project" --save-to "$dest/outputs" --with-lineage
python "$example/verify_panels.py" "$dest/outputs" "$SIX" "$TWELVE"
tu plan "$root/project" steps/effects --impact
```

This creates a new source history. The two inventory links work
independently of Git parentage. The local jepa-exchange-2026-12-30
archive retains the exact preparation and branch commands, both
bundles, numerical products, omission tables and browser evidence.
