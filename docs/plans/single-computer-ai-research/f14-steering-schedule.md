# F14 · Can a schedule explain the advantage of learned steering times?

## Protocol before scoring

[The lottery experiment](https://github.com/MrScripty/Tuldok/pull/687)
at study revision 003ccdf9 found an advantage over uniform timing.
Test a new panel of 512 mirrored starts (717197) on those same
32 seed pairs. Hold the selected starts fixed within each fit.
Only the omission time varies. Use the original ten zero-clock
commands, simulated savings for every single omission and immediate
feedback from the next step. A reflection counts with its original.
Unused starts contribute zero. Divide by all 512 starts.

* Compare learned timing with uniform, first and last nonzero thrust.
* Give a fixed schedule hindsight. Try each target step 0 to 9, skip
  the closest nonzero thrust, break equal distances toward the earlier
  step. Choose the highest mean saving separately per fit using this
  very panel, breaking ties toward the earliest target. First and
  last are included. This is an optimistic bound for these ten rules.
* Within each fit group the selected starts by their exact ten-bit
  thrust availability. Permute the learned skip times inside each
  group. Calculate the exact expected saving including fixed points.
  This preserves skip-time frequencies and every eligible step.
  Report how many starts have any possible change of time. Singleton
  groups cannot distinguish the policies.

The primary contrast is learned minus the best fixed target for
countdown training. The second is learned minus permutation in that
arm. For each require positive mean, more positive than negative
seeds and positive mean after dropping any one seed. Show all paired
differences and ties. Describe constant training separately. No test
of population significance. The timing contrast conditions on
learned selection. A residual would show that assigning the time to
a specific start matters within these controls. It cannot identify
which state feature matters. A tie with little overlap is inconclusive.

## Verification

Use two CPU restores of F13 and a new evaluation only. Require 64
reused fits per copy, one math thread per worker, two evaluation
workers, 4 GiB and no swap. Recompute all commands from the weights,
cost gains within 1e-5 and the six metrics within 1e-12. Verify the
permutation formula by enumeration on small examples. Compare paired
summaries with Tuldok at 1e-12. Require distinct producers and matching
numerical results, complete backups, Git ancestry and all 64 fit
links on the research Map.
