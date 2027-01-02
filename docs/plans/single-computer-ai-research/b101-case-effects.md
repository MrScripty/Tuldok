# B101 · Which matched cases lost the benefit of a policy?

## Protocol

[Steering shift](f27-steering-shift.md) compared ordinary trips with
faster versions of the same starts. At 595e15ae the paired prefix
reader returns the change in improvement by fit and the original
condition's worst cases. It cannot tell whether those starts also
lost the most benefit under the intervention. Reproduce that gap
before changing the reader.

For each group on a matched case, sum the four signed readings before
averaging. Positive always means more improvement on the second
condition. Keep both policy benefits for inspection. Rank cases by
mean decline over fits, with lexicographic ties. Keep cases equally
weighted regardless of group size. Follow the first pair's largest
declines across all pairs separately from its original losses. Preserve
ordinary results, the existing paired summaries and all budgets.
One pass over results. No new commands, flags or significance tests.

Check the CLI and Python on both saved copies of Steering shift
(near to reverse, unrestricted and matched) and
[Steering priority](https://github.com/MrScripty/Tuldok/pull/745)
(order to close, near and reverse). Compare the top five, all
mean-loss counts, signs and followed vectors to independent raw
episode arrays, then compare both copies. Reuse all 24 fits. Require
exact IDs and counts and agreement to 1e-12 cost units. Check the
original summaries against the previous implementation. Report
overlap of original and new top fives without assuming either ranking
predicts the other. These are retrospective validation diagnostics.

Use the retained CPU Python, four logical CPUs and 4 GiB without swap,
with CUDA hidden. Record elapsed time and peak process memory for
context. No performance claim.

## Results on 1 January 2027

The gap reproduced on all four exports at 595e15ae. The
`paired_subset.difference` field had only `by_seed`, `mean` and `seed`.
At 1f503af0 each difference also has a [case ranking](../../contracts/script-v1.md#compare-policies-within-the-same-fits).
All previous fields compared equal. For each comparison the five
largest **declines** in benefit had zero overlap with the five
largest ordinary-speed losses. Inspecting only the original losses
would have missed every one of these starts.

Each row compares the benefit of the second policy over the first.
The last two columns give the change in that benefit at higher speed,
in millionths of cost per trip. Negative means the policy gained less
or lost more. The omission removes the single largest mean decline
from both conditions on all fits, selected after seeing the results.

| Policy change | Starts with a mean decline out of 2,048 | Starts with both signs over fits | Mean change | After omission |
| --- | ---: | ---: | ---: | ---: |
| Near to reverse | 667 | 503 | −4.44 | −0.30 |
| Near to reverse, matched inputs | 501 | 257 | −8.98 | −5.80 |
| Order to close, near | 186 | 40 | +1.34 | +2.26 |
| Order to close, reverse | 162 | 40 | +4.43 | +6.00 |

The [case IDs and means](b101-effects.json) also show why a decline
need not make a policy worse than its alternative. On start
720701-478, close priority under near saved 1,944 millionths at
ordinary speed and still saved 58 at higher speed.

### What happened on trip 720601-100?

This start had the largest mean decline in both near-to-reverse
comparisons. The following diagnosis is exploratory. We took the
saved actions for keeping the first command or replacing it with
coasting, replayed the dynamics and summed the costs by horizon.
The faster start differed only in initial velocity, scaled by 1.5.

* All 24 controllers had a decision at the first tick. Over two
  commands, coasting looked cheaper by 0.000283789. The near rule
  requests another two commands when the absolute gap is at most
  0.00075. Reverse extends only for a nonpositive gap.
* Over four commands, **keeping the original command** was cheaper
  by 0.003046 to 0.009657. It was cheaper over the full trip for
  all 24 controllers. Every unrestricted near rollout kept that
  command and every reverse rollout coasted instead.
* With matched work, near received the extension on 20 controllers.
  The remaining four took the same short decision as reverse.

Without the budget cap, changing from near to reverse saved 0.000169
on average on this ordinary start and cost 0.008305 extra on its
faster version. Its difference divided by 2,048 accounts for about
93% of the **net** mean decline. Other gains and losses cancel.
With matched work the same trip accounted for 35% of the net
decline. The matched comparison still lost 5.80 millionths after
omission. This mechanism explains this start. It does not explain the entire
matched result or test a new rule on independent data. A follow-up
could freeze a rule for small positive gaps and test how often the
longer horizon changes the decision on fresh starts at equal work.

## Verification

On each copy the [independent check](b101_replay.py) used the
per-trip arrays from all 24 fits to compute the two improvements
and their difference. Each report covered 393,216 readings. Every
CLI result matched Python, the two independent sets of evaluation
IDs were disjoint for each study, and each study reused the same
24 fit IDs on replay. The rankings and followed vectors passed the
declared checks. The extra dynamics reconstruction used a tolerance
of 1e-7 for the saved float32 trip sum. Neither training nor reserved
evaluation data were required.

The four new CLI launches took 3.07–7.72 seconds each and peaked
at 75,576–76,904 KiB RSS with other work on the machine. The
[documented command](../../contracts/project-folder.md#did-the-same-trained-models-do-better-under-a-different-policy)
also printed the two IDs and the seed-level effects on the shift
study. The private archive `case-effects-2027-01-01` retains the
before and after reports, timings and test logs.

The 34-module suite passed all 283 tests with private PostgreSQL 16.
A second replay from fresh clones of be278ef5 and ad7432bf matched
the summary and all eight CLI JSON reports byte for byte. An isolated
merge with [the case counts change](https://github.com/MrScripty/Tuldok/pull/740)
at 6560e646 passed 12 focused tests. The four new reports gained
counts for every fit in both pairs and otherwise compared equal.

Use Bash, the CPU environment with NumPy 2.3.5 and Python 3.12,
a fresh working directory, and the trusted retained Reinforcement
learning folder with both studies, score exports and pins. From
the feature checkout run the [driver](b101_replay.sh) as follows.

```sh
mkdir "$WORK/prior" "$WORK/replay"
git archive 595e15ae | tar -x -C "$WORK/prior"
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 2,4,6,10 bash docs/plans/single-computer-ai-research/b101_replay.sh \
  "$WORK/replay" "$LIBRARY/Reinforcement learning" "$WORK/prior" > "$WORK/checked.json"
cmp "$WORK/checked.json" docs/plans/single-computer-ai-research/b101-effects.json
```
