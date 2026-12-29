# Can a learned gradient readout recover the density advantage?

## W22 protocol

The plume readout replication found lower error for JEPA when predicting
front strength with a scalar linear probe. Direct training led when an
affine density prediction was followed by a fixed spatial derivative and
a magnitude calculation. Two possible explanations are the nonnegative
output constraint and the use of neighbouring pixels. Test the following
four readouts on a new evaluation panel. This study is conditional on
the same frozen training pairs. It adds no new training seeds.

1. Reuse the fitted scalar magnitude probe.
2. Clamp that output to zero from below, with no new parameters.
3. Learn separate affine probes for the two signed components of the
   density gradient. Calculate the Euclidean norm of their predictions.
4. Reuse the density probe and apply the fixed gradient and norm.

For the third readout use both futures of all 32 ordinary calibration
families from the original replication. Use the same ridge penalty
0.01, an unpenalized intercept and double precision. All four readouts
use the same frozen predicted features per fit. No tuning. Use central
differences one grid cell each way with periodic boundaries.

Keep all 12 paired seeds from the replication. Use 96 new test families
starting at ID 12,000,000 with both continuing and turning commands,
ordinary and half-width plumes, and a horizon of eight. Check distinct
initial field hashes and family IDs against the parent study. For the
quick wiring check use four families from 13,000,000 and the two quick
seed pairs. Exclude those results from the conclusions.

Measure relative L2 error on front magnitude. First pair readouts,
objectives and futures within a family. Average futures and then families
equally, then average seed pairs equally. The primary quantity is the
JEPA minus direct error gap with signed component probes on half-width
plumes. Declare a direct advantage only if the paired two-sided 95%
Student interval over all 12 seeds lies above zero. Below zero favors
JEPA. Otherwise keep the result open. This interval assumes independent
normally distributed seed differences on the fixed panel. Its target
excludes variation from drawing new training data or new test panels.
Report all four methods and both widths regardless of the result.
The other comparisons are exploratory. Two component probes have twice
the coefficients of one scalar probe. Their target and receptive field
also differ from the density method, limiting causal attribution.

Use CPU only. Reuse the stored fits and calibration data through
Tuldok adoption. Require zero backbone training, no new work on a
repeat plan, a replay from the separately rebuilt parent and a second
database, and equal forecasts on both full builds. Recompute readout
coefficients, fields, errors and interval independently within 1e-9
absolute and relative tolerance. Keep the projects and receipts.
Measure local effort and resource use. Do not infer researcher speed
or verified training lineage from adopted files.
