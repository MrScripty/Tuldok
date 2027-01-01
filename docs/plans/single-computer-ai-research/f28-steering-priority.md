# F28 · Can priority rescue steering under a fixed planning budget?

## Before new evaluations

[Steering shift](https://github.com/MrScripty/Tuldok/pull/741)
found that restricting network work reversed a small average
advantage on faster starts. The restriction removed useful forecasts
unevenly. Could a different allocation recover the gain at the
same budget? Use the original 24 countdown controllers and the
eight reverse and sixteen near choices frozen on 720401–4.
Keep the cost, networks and ten-command simulator unchanged.

Use four new validation panels 720701–4 of 512 starts and pair
ordinary speed with 1.5 times the starting velocity. Check for
duplicates and overlap with 720401–4, 720501–4 and 720601–4.
No reserved cases. At each eligible opportunity the near rule
requests a longer forecast when the two-command saving has
magnitude at most 0.00075. Reverse requests it for a nonpositive
saving. Give each rule every common request plus the smaller
of the two exclusive request counts. Fix this budget separately
for each controller, panel, speed and decision tick.

Compare three priorities for the exclusive requests.

* **Order** retains the first requests as in Steering shift.
* **Close** retains the smallest absolute two-command gaps first.
  Earlier work on [unrestricted requests](../../../examples/model-families/margin/README.md)
  suggested that a close decision is more worth revisiting.
* **Far** retains the largest absolute gaps first as a directional
  control. Break ties by original position for both rankings.

Require identical network batch sizes in order for all six policies.
Verify the mirror commands and count each start once. These are
batch policies. Matching model work leaves ranking costs unmeasured.

## Decision

At higher speed, require the frozen choices with close priority
to beat both order and far for mean cost. Require positive savings
after omitting any controller or whole panel separately. To say that
priority rescues personalization, additionally require at least 18
strictly correct choices and lower mean cost than both fixed rules
with close priority under the same omissions. Report the ordinary
speed check separately. Count ties as inconclusive. Recheck whether
the original order still fails before attributing a reversal to the
priority change. Weight all fits equally. No population inference.

Explain changes using requests retained only by one priority.
Use the short and deep trajectories to count beneficial and harmful
swaps and recover their net trip cost exactly. Each vehicle has
only one opportunity to extend. Include the exact expectation under
uniform selection and the best achievable saving per rule under
the same quotas if the scheduler knew realized trip costs. Keep
shared requests compulsory. This bound is specific to the two rules.
It does not describe a deployable policy or the best possible controller.

## Verification

Use CPU only, one math thread per job and two concurrent evaluations
at most. Recover the same trusted parent independently twice with
private PostgreSQL 16 databases. Require 24 new evaluations per copy,
no other builds and a subsequent empty plan. Match fit IDs, weights
and choices. Reconstruct each trajectory, allocation, score and
network work from the saved states, weights and actions. Compare
every result with a fresh replay and check the effects with the
pinned Tuldok reader. Retain both copies of scores, a project backup
and Git history. Verify parent and model links in the desktop Map.
