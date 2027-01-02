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

## Results on 1 January 2027

**Close priority passed on the fresh panels.** See the
[study and cost decomposition](../../../examples/model-families/priority/README.md).
At higher speed the frozen allocation saved 9.03 millionths of trip
cost versus order. The smallest saving after omitting one controller
was 7.19 and after omitting one panel 7.22. The corresponding
advantages against far priority were 16.04, 13.63 and 14.18.
All six matched policies used 5,180 calls and 2,221,506 input rows
at higher speed, and 5,063 calls and 2,196,228 rows at original speed.

The exact expectation over uniformly selected exclusive slots
saved 123.35 per million against the two-command rule on faster
starts, compared with 132.99 for close. The hindsight calculation
keeps every shared forecast and selects exactly the prescribed
number of exclusive requests per gate and tick. It can include
harmful choices. This is a bound on that allocation alone.

In the [per-controller table](f28-outcomes.csv), a positive saving
means that the originally assigned gate had lower mean trip cost
than its alternative on 2,048 paired starts. Values are in ordinary
cost units. The four panels, two speeds and two cohorts reuse the
same controllers. Earlier rows are retrospective. On earlier fast
starts, close priority raised average savings despite reducing the
number of correct choices from 17 to 15. The direction of the
mean cost improvement repeated. The prediction criterion did not.

## Acceptance evidence

The original study commit is `ad7432bf368b7d86453c307672cb2b99ef7ad041`
with parent `be278ef522642f874d6f41c48b51d7af258aaf61`.
Tuldok at b4df54c9 scheduled exactly 24 new CPU evaluations and
reused 24 fits at 56af89e0 on each of two separate recoveries.
Both subsequent plans had zero work. Python 3.12, CPU PyTorch 2.14.0,
SafeTensors 0.8.0 and NumPy 2.3.5 ran under a four-CPU, 4 GiB cap
without swap. There were no model updates.

All 786,432 readings per export matched independent reconstruction
and each other. Per-fit differences agreed with all eight requested
comparisons per speed in the Tuldok reader within 1e-12. The replay
verified distinct evaluation IDs, identical fits, raw array hashes,
costs and batch sequences. Both copies of the earlier score set
reproduced the retrospective calculation. The fresh retrospective
method agreed with the executed decisions. All 98 steering tests
passed. The 1,088-product backup contained 120 output checkpoints
verified separately. Browser checks at widths 390 and 1440 visited
the parent and child and followed all 24 fits to each evaluation.
The local library then contained 352 studies and analyses.

The private steering-priority-2027-01-01 archive retains both
exports and their independent checks, reviews, protocol, receipts
and browser logs. Use the commands in the study to repeat.
The following SHA-256 values cover each products.json, in order.

```text
4e4be966d7040e200f1dfbf3d0c3f7f985b25a36b49cfa01e4a02f0ee97b9867  study-scores/products.json
1fbb26c858e5d9acf76997e77bc86cad5b8ba4f3a56b1ee36f2d8a5bf9de4f5a  replay-scores/products.json
```
