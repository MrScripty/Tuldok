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
