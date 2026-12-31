# F7 · Does the training signal help without a clock at inference?

## Protocol before fitting

The previous frozen-clock intervention kept the clock policy's
third input at the mean late reading. The control received zero.
That comparison mixes training and evaluation effects. Here every
policy receives zero in the primary evaluation.

Start from the model-family project at `fcd35030`. Fit three
171-parameter policies for each fresh seed 201 through 232. Use
the same initial weights, training starts and action sampling RNG
positions within a seed. Keep the pilot simulator, 20 steps, signed
momentum, learning rate 0.008, entropy coefficient 0.001, 360 updates
and 64 episodes per update. All policies train from scratch.

* **constant** sees zero throughout training.
* **clock** sees the linear countdown from +1 to −1.
* **shuffle** sees the same 20 values in a fresh random permutation
  for each episode, using a separate NumPy stream. Check that the
  trainer restores that stream at the midpoint.

Use 512 fresh fixed starts from the pilot generator with seed 92651.
Hand over after ten actions from the same negative sign controller
on position plus three times velocity. Primary metric `zero` is mean
cost of the final ten greedy decisions with no clock for any policy.
Secondary metrics repeat the handover with the same fixed late mean
and the same correct clock for every policy. Also measure full cost
from the original starts with zero input.

Test two preordered claims using only the primary metric. First ask
if training with the clock improves over constant. Only if it passes
ask if it improves over shuffled values. For each require lower mean
cost, more wins than losses and a two-sided exact paired sign test
below 0.05. Exclude exact ties, and refuse a claim without non-ties.
The sign test concerns win probability conditional on non-ties, not
the mean. Treat the 32 independently seeded training sets as the
units conditional on this panel. Other comparisons are descriptive.
Shuffling preserves the readings but changes both order and noise.
This test cannot uniquely identify a gradient mechanism.

Use CPU PyTorch 2.14, one thread per worker and three jobs per phase
per copy. Bound each build to 4 GiB without swap and 300 seconds per
job. Rebuild from the Git bundle with independent PostgreSQL and
storage. Require matching original and replay tensors, traces,
actions and scores. Check paired calculations against Tuldok,
reconstruct decisions and costs independently to 1e-5 per case,
and preserve run identities in the research Map.
