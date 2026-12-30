# W68 · Which features carry the cost of a mismatched teacher?

## Decision before analysis

The teacher-start grid at 593e6c6 found larger penalties for sharp
density than for learned edge magnitude. The initial loss was large
even on identical frames. Where does the final penalty appear?
Use all 72 frozen fits, one training stream, the same 32 ordinary
calibration families and both futures of the same 64 test families.
No new training or selection on held-out results. Use the original
linear ridge probe and intercept, fitted separately on each feature
source. Keep the forecast target fixed.

1. **Context** uses normalized student features of the starting frame.
2. **Zero** adds the predictor with commands set to zero.
3. **Forecast** uses the actual commands.
4. **Pooled** averages the two forecast feature grids of a family
   before fitting and scoring. Both futures get the same features.
   This diagnostic preserves shared information in the commands
   while removing the distinction between futures. It requires both
   commands and cannot serve as a single-command deployment baseline.

For each fit, width, target and feature source, average relative L2
error over futures then families. Within each teacher view and
student, subtract the matched start from the average of its five
mismatches. Average these six differences and express in percentage
points. Use sharp density as primary. Repeat on ordinary density and
learned edge magnitude for both widths.

Split the forecast mismatch penalty into the context penalty, the
change from context to zero and the change from zero to forecast.
Credit one of these with a majority only if the total is positive
and its contribution exceeds half the total in both teacher views,
also after dropping each seed from both grid axes. Repeat with
pooled features replacing zero. Report disagreement between controls.
Apply the same calculation to the excess penalty on sharp density
over sharp magnitude. Negative contributions may offset positive
ones. These are differences between frozen probe tasks. They cannot
isolate the effect of one training update, assign causality to a
single module or establish a general JEPA result.

Require replay from the separate teacher-start export. Verify
disjoint family IDs and paired input frames. Check original forecast
errors and an independent numerical calculation within 1e-8.
Retain all cells, leave-one-seed results and the exact branch from
the original study. Require a verified backup, no launches on a
repeat plan and a link to the parent in the desktop Map.
