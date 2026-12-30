# W57 · Is the readout reversal carried by the response to steering?

## Design before prediction

[W55](../../research/jepa-pattern.md) found that exchanging broad
patterns transferred much of the gap in opposite directions on two
routes to front strength. [W43](../../research/jepa-command-strength.md)
found a weaker steering response in JEPA density forecasts. Does
exchanging just the predicted response reproduce the change of winner?

Freeze all 36 W17 and W19 networks and their fitted affine readouts
from the W55 study and replay. At ef1c07a9 choose 64 new simulator
families starting at 93000000, original and half width, two opposing
steering commands and a third control. Match the initial state and
command history through step 8. To remove uniform steering after the
fork, use the average of the two velocity fields at each step. Keep
the background flow. Recompute the neutral true future using the same
finite volume updates, without averaging the two future densities.
Check starts against the W55 training and evaluation inventory.
Use the same new families for both cohorts.

At step 16 let B be a model's forecast under background flow and
R its forecast with steering minus B. Cross both sources of B and R
within each matched fit pair. Never substitute true values. Use the
scalar learned magnitude forecasts for the learned route. For the
calculated route exchange density components before taking centered
gradient magnitude. Also score density. Score the unchanged neutral
forecasts against the separately simulated neutral truth.

Use relative L2 per future and average futures within family, families
within fit, then fits within each cohort. On sharp plumes expect
JEPA to win learned magnitude and direct training to win calculated
magnitude and density. Orient the error gap as expected loser's error
minus expected winner's. Report the gain from replacing the loser's
response first and last (after replacing its background). Require
a positive original gap and **both** gains above half the gap on both
magnitude routes in both cohorts to call steering response sufficient
by this test. Apply the same rule to background. Report every route
and cohort, including negative results, ordinary fields, neutral gaps,
the interaction and sensitivity to omitting each fit pair. A multiplier
on a small gap can be unstable. Report absolute effects.

As a check without a neutral input, repeat the exchange using each
model's mean forecast over the two original futures as B. This keeps
any change common to both directions in the mean. Differences between
the tests can reflect nonlinear responses or the out-of-training
neutral input. Neither swap identifies how training caused a difference.

Use two new Git projects on CPU with hidden CUDA, a 4 GiB ceiling and
one math thread. Require identical numerical outputs and no pending
work on a repeat plan. Check each field and score with an independent
implementation to 1e-8 absolute and relative tolerance, including
physical neutral propagation and both exchange orders. Replays add no
independent fits. Retain the study, ancestry and reports in the local
research library.
