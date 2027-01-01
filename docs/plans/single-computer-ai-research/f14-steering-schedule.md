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

## Results on 1 January 2027

Both countdown contrasts passed the predeclared criteria. The
[worked example](../../../examples/model-families/schedule/README.md)
includes absolute effects, uninformed controls and two starts with
identical commands. [Seed results](f14-results.json) use seeds 201
through 232 in order. Fixed target indices start at zero.

| Countdown learned timing minus control | Mean | Positive / negative / tied | Range dropping one seed |
| --- | ---: | ---: | ---: |
| Best fixed target | +0.001280479 | 17 / 3 / 12 | +0.001198229 to +0.001335209 |
| Redistributed times within thrust mask | +0.001171170 | 18 / 0 / 14 | +0.001035035 to +0.001208950 |

The supplementary signed-history check was added after inspection.
It found +0.000528172 with 18 positive and 14 tied seeds. This
stricter grouping allows fewer changes of time. It cannot estimate
a separate effect of thrust direction. The original report was
retained before running this check. All its fields remained identical.

## Reproduction and evidence

Protocol 48ba97da preceded evaluator 8f409df4. Tuldok f8df4f08
ran study revision a344a8ef in two private PostgreSQL 16 restores.
Each reused all 64 timing fits, executed 64 CPU evaluations and
finished with no pending builds. Each verified backup held 640
products. The two exports reproduced all named scores, trajectories,
weights and contrasts across 384 distinct fit, parent evaluation and
new evaluation IDs. Each copy checked 7,864,320 commands (64 fits,
12 paths, 1,024 starts and 10 actions) and 196,608 score rows.
The six metrics fit just below the 200,000-reading comparison limit.
The saved comparison supplied the levels and all five differences
between arms. The verifier computed the within-arm contrasts by seed.

Independent enumeration of pair swaps recovered the signed-history
expectation within 1e-12 for every countdown seed. The two copies
had identical counts. All 65 focused tests passed. The private
steering-schedule-2027-01-01 archive holds both studies, full
exports, logs, protocol, verified backups and browser checks.

The retained project is **Reinforcement learning / Steering schedule**
on branch study/steering-schedule with Steering lottery as its Git
parent. A clone of the retained bundle and its full export reproduced
the report byte for byte. In an isolated copy of the 338-study Map,
all 64 evaluations led to the correct fit, revision and recipe at
1440 and 390 pixels. Reload and sign-out passed. The test used the
installed reader and a disposable loopback workspace, headless Chromium
with GPU and browser sandbox disabled for this local fixture, a fresh
profile, no display session, 32 GiB shared memory available in total
and a 230 second timeout. This checks navigation in that environment.
Human interpretation and desktop graphics performance remain open.
