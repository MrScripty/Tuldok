# G13 · Did the early cutoff reject a top completed result?

In [W49](https://github.com/MrScripty/Tuldok/pull/467) all four
head comparisons ranked the eventual winner behind at step 8 and
ahead at step 64. Those were descriptive test observations. They
must not become inputs to a search. Use new validation scenes here.

## Before implementation

Surface recorded rejections of best completed primary scores in the
existing sweep detail. Keep the original objective direction, selection
rule, ties, run and decision identity. Distinguish missing evidence,
unknown outcomes of actually stopped trials and recorded rejections of
completed fits. Count all tied best trials and cite an affected trial.
Never simulate the continuation of a stopped trial. Never change trial
order, rankings, eligibility, cancellation or the approved search.

Test reused, failed, pruned, missing, tied and running cases, historical
selection after edits and both objective directions. Cover CLI, JSON,
Python and the workspace. Avoid new commands or extra requests.

## Intervention and validation

On CPU recheck the eight W49 direct snapshots. Use the same ordinary
calibration set. Simulate 64 new half-width validation families starting
at 93000000. Check distinct starts and disjoint IDs. Never load W49 test
scores into the trial. Refit the density probe at updates 1, 8, 64, 256
and 698, logging mean family relative error in derived front magnitude.
Do not select new model settings. Use the same recorded trajectories
for every sweep policy and keep the analysis descriptive.

For each of four fixed backbone and stream combinations, run both heads
to completion without pruning. Replay in Tuldok with exact step-based
halving at factor two, first rung 8 then 64. Use seed 1 and values
[227, 233] so that head 227 is the first trial. Also check reversed
order (seed 0) at rung 8. Record the best completed last validation
score and whether it crossed outside a cutoff at any observed rung.
Missing exact rungs stay skipped. Check every result independently from
the raw logged values. Require zero new trial launches on policy changes
and unchanged run IDs, no claim about unobserved outcomes. Budget
one hour, two GB disk and 3 GiB RAM per process group. Retain the
reproducible project, all reports and the outcome on any miss.

The implementation assigns trial names by position and settings.
Reversing order changes that identity. Before reading new scores,
give each order its own completed two-trial baseline. Require reuse
for every policy change within an order. The trial scripts replay
the five validation scores from each trajectory. They never train
or access the test split. The recorded steps denote training updates
in the original model. Replay timing cannot measure saved compute.
