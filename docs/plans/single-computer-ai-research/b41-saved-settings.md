# B41 · Diagnose regressions from the original recipe settings

## Before changing the reader

At c48fbd81 all three B36 exports fail on the first subject with
“Expected an integer and a named arm.” The decoder uses window 0
or 32, the image generator uses gated false or true and the plume
model uses scatter false or true. The string-arm W19 JEPA test works.

Keep text as the default. Offer an explicit type on both saved seed
and condition comparisons. Never equate booleans with integers,
floats or strings. Keep labels as strings in reports and record any
non-default type. Preserve every check on roster completeness,
historical settings, repeated observations and changed products.

Use private clones of the three B36 bundles, existing outputs and
no database, builds or GPU. Check all directed validation metrics
and both seeds against an independent reading of the raw results
with arms assigned by the original study designs. Compare producer
IDs, weighted means, signs, counts, ordering and omission ranges.
Require exact keys and agreement to 1e-10 on scores. Verify CLI and
Python agreement and unchanged output on the W19 sharp comparison.
These are automated correctness checks on CPU pilots. No inference
about human effort, GPU training or speed follows.
