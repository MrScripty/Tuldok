# F3 · Where do the learned steering policies lose control?

## Protocol before inspecting new outcomes

Continue the [model-family pilot](../../../examples/model-families/)
from retained Git revision 3ac9d286. The two independent control fits
used seeds 17 and 29, 360 policy-gradient updates, signed momentum
and 20 decisions per episode. Lower cost is better. Coasting and
an untrained network were weak controls. The original 128 test starts
are already known. Use them for retrospective diagnosis and a fresh
panel of 256 starts from generator seed 51607 for a fixed repeat.
Use neither panel to choose a policy or tune a threshold.

Keep the same training code and settings. Rebuild the two fits under
Tuldok in isolated local storage. Match the retained weights by tensor
fingerprint and all original greedy actions. Add an evaluator only.
Require zero new fits when revisiting either evaluator. Retain both
source histories, scores, episodes, lineage and a recoverable backup.

Compare the original greedy actions against two full-information
controls with the same observation, action set, horizon and costs.

* Choose the cheapest first action assuming later actions can take
  any real value. Repeat from the next state with the remaining
  horizon. This is a rounded finite-horizon linear quadratic regulator.
* Minimize over all discrete action sequences with a branch and bound
  search. A feasible sequence sets an upper bound. Continuous control
  of the remaining steps gives a lower bound. Refuse unresolved
  searches. Check against exhaustive enumeration at short horizons
  and independently replay every reported sequence.

Replay all actions in float64 from the exact float32 starting states.
Use the original policy's float32 decisions. At step 10 solve again
from the state actually reached. The excess through step 10 equals
the incurred cost plus the best remaining cost minus the optimal cost
from the start. The excess in the final ten steps is the remaining
incurred cost minus that same optimal remaining cost. Require both
nonnegative within 1e-9 and their sum to recover the full excess.
Report both halves, mean costs, the fraction of starts beating the
rounded controller and the worst case per policy. Call one half
dominant only if it accounts for at least two thirds of summed excess
for both policies on both panels. Treat a cost difference within 1e-9
as a tie. This attributes cost to choices with optimal subsequent
actions. It cannot identify a training cause.

Use CPython 3.12 with CPU PyTorch and one math thread, CUDA hidden,
private PostgreSQL 16 and 4 GiB per client with no swap. Keep these
two training seeds separate. More episodes do not add training seeds.

## Results on December 30

We recorded the protocol in `d36db033`. The [study](../../../examples/model-families/steering/)
gives the commands and mean costs. The [results](f3-results.json)
include both sets of run IDs, weight fingerprints and verified
backup digests. The study revision was `487aeef5` in the retained
model-family repository. The learned policies saw position and velocity.
Both controls also knew the dynamics, costs and time remaining.

| Starts | Seed | Wins / ties against rounded | Early share of excess | Largest excess | Case index from zero |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original 128 | 17 | 1 / 0 | 53.33% | 0.13159 | 5 |
| Original 128 | 29 | 10 / 11 | 76.48% | 0.10279 | 67 |
| Fresh 256 | 17 | 3 / 0 | 57.10% | 0.15453 | 64 |
| Fresh 256 | 29 | 38 / 24 | 72.42% | 0.11430 | 166 |

Neither half met the dominance rule across policies. On fresh starts,
optimal takeover at step ten could save 0.02417 per episode at seed 17
and 0.00587 at seed 29. This locates avoidable cost in these policies.
The estimates cannot distinguish missing time information from
optimization or sampling effects. Test a clock input against a matched
constant input on new training seeds and unseen starts before drawing
a causal conclusion.

### Checks

* The two pilot fits reproduced the archived weights and greedy
  actions. Adding both benchmarks built four evaluations and reused
  those fits. A subsequent plan requested zero builds.
* The verifier replayed 768 policy episodes. It checked all 59,049
  possible ten-action tails at each reached midpoint. The full
  20-step result uses branch and bound. Independent exhaustive tests
  of the full solver went through horizon eight. The test suite also
  checked reflection and failure on an insufficient search budget.
  All 11 steering and model-family tests passed.
* A fresh clone from the project bundle with separate storage rebuilt
  eight runs. Both weight fingerprints, all six evaluations' episode
  arrays and all 6,144 values matched exactly, including 768 pilot
  values and 5,376 new ones. This repeats the same two training seeds.
  Both backups verified with eight products and zero standalone
  checkpoints. This study did not exercise checkpoint resume.
* An isolated copy of the installed Research library opened the study
  from Map at 390 and 1440 pixels. All four evaluations linked to
  their fits and the earlier recipes. Reload and sign-out passed.
