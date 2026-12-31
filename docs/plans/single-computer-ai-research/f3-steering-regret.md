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
