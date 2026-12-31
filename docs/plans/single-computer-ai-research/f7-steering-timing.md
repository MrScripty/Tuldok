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

## Results on December 30

Protocol `f02d2b34` preceded the runs. Tuldok `4a31febe` built
model-families revision `4d3e3671` on branch `study/steering-timing`.
The independent rebuild started from that revision's Git bundle.
See [the study and commands](../../../examples/model-families/timing/)
and [primary seed differences and means](f7-results.json). The
`by_seed` arrays are clock minus the named arm in seed order 201–232.

The primary improvement criterion failed. Clock minus constant was
+0.002431 with 16 wins and 16 losses. The second test was not run.
The panel swap, early reading and removal of the time input by
absorbing its fixed contribution into the hidden biases are
exploratory. They reused both training cohorts. Do not pool the
64 shared cells and 32 fresh seed sets as 96 independent trials.

### Checks

* Each copy completed 96 fits and 96 evaluations with no GPU steps.
  The next plan requested zero builds. Both backups verified with
  96 published midpoint checkpoints apiece.
* All 32 distinct initial tensor fingerprints matched within each
  triple. Verified every first update and sampling generator digest.
  Restoring shuffled seed 201 at step 180 reproduced the remaining
  180 updates and final tensors exactly. Changing its training signal
  refused continuation.
* Compared the two copies' tensors, traces, episode arrays and all
  196,608 values exactly. Reconstructed each greedy decision from the
  weights. Independent cost replay agreed within 1e-5 and all paired
  contrasts with Tuldok within 1e-12. Both exploratory panel reports
  matched byte for byte. Rebuilding adds no independent seeds.
* The terminal update at `a93804f0` showed all eight sets of seed
  counts and extrema correctly on both copies. Text grew from 3,338
  to 4,398 bytes. The 46,515-byte JSON report remained unchanged.
  The output reports descriptive evidence. The study applies its
  own predeclared inferential rule.
* Retained both original and rebuilt evidence locally. Registered
  the original Git child, its backup and its 192 runs in the Map
  using `536a4477`. On an isolated copy of the installed desktop
  library, verified all 96 links from scores to fits, commits and
  recipes at widths 1440 and 390, plus reload and sign-out. Human
  usability remains unmeasured.
