# F8 · Do steering policies pay for a directional bias?

## Protocol before comparing policies

At [F7](f7-steering-timing.md), the countdown won 16 seeds and lost
16 when both policies received zero at evaluation. A fixed late
reading improved mean clock cost. The simulator is reflection symmetric.
Negating position, velocity and thrust negates the next state and
preserves cost. A learned controller can violate that symmetry.

Reuse the 32 clock and 32 constant fits from study/steering-timing
at 4d3e3671. Do not retrain. Hold the ten-step handover rule and
simulator fixed. Generate 512 new starts with CPU generator seed
717193. Evaluate each handover and its reflection. Average the two
costs before comparing policies. Each policy gets six interventions
crossing two readings (zero and −10/19) and three decision rules.

1. Use the original greedy controller.
2. At the origin with that reading, compute half the positive minus
   negative thrust logit. Subtract it from the positive logit and add
   it to the negative logit at every decision. Leave coast unchanged.
3. Average the logits at each state with the direction-reversed logits
   of its reflected state. Resolve symmetric ties symmetrically.

The primary difference per seed is the saving from rule 3 over rule 1
under zero input for clock training, minus the corresponding saving
for constant training. A positive value means more recoverable cost in
the clock arm. Require positive mean, more positive than negative seeds
and two-sided exact paired sign p < 0.05 excluding ties. The sign test
concerns the direction conditional on non-ties. The independent units
are 32 training seeds conditional on this panel. This is a mechanistic
follow-up using known weights. It cannot establish a training mechanism
or population effects on new training seeds.

All other analyses are exploratory. Compare centering against full
symmetrization, measure how much the late reading helps under each
rule and check reflection of commanded actions. Repeat rules 1 and 3
at zero on the original 512 unmirrored F7 handovers. Require rule 1
to reproduce each original score. Describe changes separately for the
original 16 winners and 16 losers. This grouping selects on the outcome.

Restore both original and independent replay projects under separate
PostgreSQL databases. Require 64 evaluations and no fit launches apiece.
Limit each active build to 4 GiB without swap, two CPU workers and one
math thread per worker. Hide CUDA. Verify model lineage, all commands,
independently reconstructed costs within 1e-5 per case, Tuldok seed
means within 1e-12 and repeat scores and actions exactly. Retain the
project, outputs, evidence, recovery backup and native Map ancestry.

## Results and verification

The primary rule failed. Differential savings averaged +0.000319,
with 15 positive, 17 negative and zero tied seeds (p = 0.86005).
[Seed results](f8-results.json) follow training seed order 201–232.
[Study details and reproduction](../../../examples/model-families/reflection/)
include the six conditions and exploratory results.

Protocol dcf473a7 preceded evaluation. Using Tuldok at 50f79054
with the protocol added, we restored the original timing project and
its independent rebuild separately. Each applied study revision
23b26488, a direct Git child of 4d3e3671. Each built exactly 64
evaluations, no fits, and planned zero further builds. Both backups
verified with 256 products each, including the 192 inherited products.

* Traced every score to the fit used by the earlier timing benchmark.
  Its original actions and zero scores matched exactly. Reconstructed
  4,587,520 decisions per copy from the weights. Cost replay passed
  within 1e-5 per case. All six sets of seed means and paired
  differences agreed with Tuldok within 1e-12.
* Both copies agreed on 64 model files, the episode arrays and all
  196,608 new scores. Repeating the study adds no independent seeds.
* The local Map links the original to its parent and preserves the
  older run evidence. On an isolated copy of the installed desktop
  library, all 64 new scores led to the correct fit, revision and
  recipe at 1440 and 390 pixels. Refreshing the staged library found
  no further updates. The published library contains 332 studies.
  This checks navigation, leaving human usability open.
