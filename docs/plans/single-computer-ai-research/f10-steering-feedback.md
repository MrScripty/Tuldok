# F10 · Why does skipping one thrust help late steering?

## Protocol before evaluation

[F9](f9-steering-coasting.md) suppressed the first thrust that a
late reading would replace with coasting, then returned control to
the network with a zero reading. The later commands could change
because the vehicle moved differently. Does the benefit survive if
we prevent those corrections? Does it just save the charge for thrust?

Recover both coasting backups at 80617f15, including the independently
trained replay. Reuse all 64 timing fits. Keep the simulator, reflection
rule and ten-step handover. Draw 512 fresh starts with seed 717195
and include their mirrors, averaging each pair. Use all starts even
if neither controller ever suppresses thrust. Evaluate ten steps.

First save each zero-reading command sequence. At the first step on
that path where zero applies thrust and the fixed late reading would
coast, replace that command with zero. Before this event the paths
are identical. Intervene only once per episode.

| Policy | Commands after the omitted thrust |
| --- | --- |
| zero | No omission, reference trajectory |
| once | Consult the zero controller on the new state immediately |
| delay1 | Replay one more original command, then use the new state |
| delay3 | Replay three original commands, then use the new state |
| frozen | Keep all remaining original commands |

A delay of one means the action immediately following the intervention
is fixed. Truncate delays at the horizon. For every policy separate
position squared, 0.4 times speed squared and 0.002 per thrust.
Remove the thrust penalty in a descriptive rescore of fixed paths.
This cannot estimate behavior after retraining with another reward.

Follow F9's signed contrast. For each training seed 201–232 compute
the cost reduction in clock minus that in constant. Use the 32 seed
pairs as units conditional on this panel. Require positive average,
more positive than negative changes and a two-sided exact sign test
below 0.05 excluding exact ties. Test in order, stop inference at
the first failure and report later comparisons descriptively. The
test concerns direction among non-ties. These are previously studied
fits, so limit claims to these interventions in this simulator.

1. Repeat the advantage of suppressing once (zero to once).
2. Test whether feedback adds value (frozen to once).
3. Test whether suppression without feedback hurts (frozen to zero).
4. Test whether the very next decision matters (delay1 to once).

Show arm means separately. A positive interaction alone need not
mean an absolute improvement. Describe delay3, the charge-free
rescore and how often the omission and later corrections occur.

Require only 64 new evaluations per restored project, verified
inputs tracing to the same fits as F9, no training or remaining
builds and complete backups. Reconstruct every command independently
from saved weights, check the frozen displacement against the linear
dynamics, require per-case costs within 1e-5, seed effects within
1e-12 and agreement with Tuldok's signed comparisons. Require exact
model, trajectory and score agreement between original and replay.
Retain the child revision and its links in the desktop Map. Run CPU
only, two evaluation jobs, one math thread each, 4 GiB and no swap.

## Results on 31 December 2026

We committed the protocol at `ac71f8f8` and the evaluator at `e315cb66`.
In the countdown group, skipping one thrust reduced mean cost by
5.44% when the controller could react on the very next step. Keeping
that next command fixed raised cost by 18.42% above the reference.
About two thirds of the saving came from using less thrust. Even
without the thrust penalty, motion cost fell 3.91% on those paths.

The constant group still had lower mean cost with immediate feedback
(0.021920 versus 0.022670). The groups skipped thrust on 13.4% and
48.5% of starts respectively. The contrast combines how often the
rule applied with what happened afterwards. It cannot isolate the
response to an identical perturbation across groups or explain how
the policies learned. See the [worked example and reproduction guide](../../../examples/model-families/feedback/README.md).

All four ordered tests passed. Each sign counts one seed pair's
difference in cost savings, countdown minus constant.

| Change | Mean difference | Positive | Negative | Tied | Two-sided p |
| --- | ---: | ---: | ---: | ---: | ---: |
| zero to once | 0.001328516 | 22 | 2 | 8 | 0.00003588 |
| frozen to once | 0.110112519 | 19 | 5 | 8 | 0.00661075 |
| frozen to zero | 0.108784003 | 19 | 5 | 8 | 0.00661075 |
| delay1 to once | 0.004262616 | 18 | 6 | 8 | 0.02265584 |

The [paired results](f10-results.json) include every seed difference
and both groups' costs. Inference assumes independent training seed
pairs conditional on the chosen starts. The four comparisons reuse
the same fits. Rebuilding them adds no independent observations.

## Verification and retention

Each CPU project ran 64 new evaluations, reused all 64 corresponding
F9 fits, finished with no pending builds and verified a backup of 384
products. The independent verifier checked 3,276,800 commands and
163,840 paired case scores per copy. The frozen displacement matched
within 1e-6 and case costs within 1e-5. Tuldok's [paired comparisons](b79-paired-change.md)
agreed within 1e-12 per seed and exactly on sign tests. The two copies
had 256 distinct fit and evaluation IDs and identical model, trajectory
and score digests. All 89 focused tests passed.

The research library retains `Reinforcement learning/Steering feedback`
and study branch `study/steering-feedback` at `b6bafba4`, a child of
`80617f15`. Search the Map for **Why does feedback matter after coasting?**
All 64 scores traced to their timing fits in the browser at 390 and
1,440 pixels. A full refresh found 334 studies and left the links
unchanged. The separate replay and logs are in the local evidence
folder `steering-feedback-2026-12-31`.
