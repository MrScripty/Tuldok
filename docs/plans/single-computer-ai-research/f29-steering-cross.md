# F29 · Why did eight controllers account for most of the priority gain?

## Retrospective protocol fixed before crossing the assignments

[Steering priority](https://github.com/MrScripty/Tuldok/pull/745)
reported that eight controllers assigned the reverse rule supplied
94% of the saving from ranking requests by closeness instead of
arrival order on faster trips. That comparison changed the group
and the rule together. Use the already recorded costs for both
rules on each controller. These are the same validation cases.
This can explain the observed difference within this simulator.
It cannot establish generalization or a cause of training differences.

Use equal weight per fit and equal weight per start. Define the gain
as order cost minus close cost. At each speed compare the average
gain per start in the group of eight under reverse (A) with that
in the other sixteen under near (D). Also recover the gain of the
eight under near (B) and of the sixteen under reverse (C).
Report the effect of switching rules in each group and the effect
of changing groups under each rule. Split A−D into

* the average within-group rule change ((A−B)+(C−D))/2,
* the average within-rule group difference ((A−C)+(B−D))/2.

Include their interaction (A−B)−(C−D) separately. Identify a larger
contribution only if it is positive and larger in absolute size
after omitting any one controller or any one of the four start
panels separately and with all data. Report both speeds separately.
At higher speed also contrast the original assignment with every
way to choose eight of these 24 for reverse. Compare **priority
gains**, not absolute policy performance. This is a finite reference
distribution, not a significance test or an independent evaluation.

For each cell count forecast replacements. Split the diagonal gap
into changes in replacement frequency and net saving per replacement
by averaging the two orders of substitution. Leave this split undefined
if either cell has no replacements. Verify the same batch sizes,
match the short/deep counterfactuals and require the contribution of
added minus displaced requests to equal the direct cost contrast.

Use CPU only under 4 GiB with one math thread. Check both independently
recovered exports against their own pinned inventories. Require
unchanged fit IDs and weights, distinct evaluation IDs, identical
numeric results and agreement with Tuldok's paired reader within
1e-12 cost units. Reuse all 24 fits. Commit an analysis child with
a note, preserve the parent links and check for zero rebuilds.

## Result on 1 January 2027

**The rule contributed more at both speeds.** See the
[study](../../../examples/model-families/cross/README.md) for the
four crossed costs and [numeric results](f29-results.json) for all
ranges. On fast trips the rule contribution ranged from 12.48 to
16.08 millionths of cost per start across all 29 checks. Group
contributions ranged from 8.07 to 11.88. The interaction ranged
from 13.30 to 21.57. It is a difference of effects, so adding it
to the two contributions would overstate the gap.

With reverse fixed, the eight replaced more forecasts and gained
more per replacement than the sixteen. With near fixed they replaced
fewer and still gained more per replacement. The cost data alone
cannot explain how training produced the underlying requests.
A future comparison can use competing request counts measured on
earlier trips to separate predictable opportunity from realized value.

## Replay and checks

Use the retained Steering cross directory. The inputs are trusted
local copies of the Steering priority exports, parent totals and the
original choices in the Git project. Restore into a new location.
Use the CPU environment with Tuldok importable and assertions enabled.

```sh
git clone project.bundle workspace
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python analysis/read_priority.py workspace/project study-scores 4e4be966d7040e200f1dfbf3d0c3f7f985b25a36b49cfa01e4a02f0ee97b9867 > checked-study.json
python analysis/read_priority.py workspace/project replay-scores 1fbb26c858e5d9acf76997e77bc86cad5b8ba4f3a56b1ee36f2d8a5bf9de4f5a > checked-replay.json
python analysis/check_priority.py checked-study.json checked-replay.json priority.json > checked-summary.json
cmp checked-summary.json results.json
```

Protocol 1996a7f1 preceded the analysis at ce081839 on Tuldok
56a88a66. Python 3.12 and NumPy ran on four logical CPUs under
a 4 GiB cap without swap. The saved-input checks used independent
inventory pins, 48 distinct evaluations and 24 shared fits. Each
copy matched 589,824 readings across six policies with their traces
and agreed on 96 within-fit contrasts with Tuldok. The remaining
two far-priority policies were outside this question. A separate
calculation from the parent totals matched all sensitivity bounds
and both exhaustive rankings. The 101 steering tests passed.

The analysis lives at 2ec8dd60 in the retained model-families
repository with parent ad7432bf. Both plans reused all 25 built
items with zero new jobs. The verified backup retained 1,088
products and 120 output checkpoints. Both desktop replays reproduced
the source reports byte for byte.

## Library

The Map now links **Why did eight controllers supply most steering
gains?** to Steering priority and keeps the evaluation links on the
parent. All 354 previous entries matched. The installed launcher
refreshed a private copy from 122 repositories and 187 project
snapshots without changing either Map file. An isolated Chromium
check on loopback with browser sandbox and GPU disabled followed
the family in both directions and all 24 evaluation-to-fit links
at 390 and 1440 pixels. This verifies navigation on the fixture.
It leaves human discovery time open.

The installed refresh took approximately 100 seconds in this session,
even though no entries changed. Measure directory traversal and Git
reads separately before choosing how to reduce that delay.
The private archive is steering-cross-2027-01-01.
