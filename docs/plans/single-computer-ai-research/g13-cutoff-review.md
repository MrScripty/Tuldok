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

## Result on December 29, 2026

At 1ff3f412 the existing [sweep detail](../../contracts/project-folder.md#sweep)
reported all twelve rule checks. Its warning and coverage appeared
in CLI and workspace. Updated wording at 611c66b0 distinguishes a
single affected winner from a tie. No new command or log read.

| First exact rung | Trial order by head | Top trials facing a cutoff | Top trials outside | All trials outside |
| ---: | --- | ---: | ---: | ---: |
| 8 | 227 then 233 | 4/4 | 3 | 3 |
| 64 | 227 then 233 | 4/4 | 0 | 0 |
| 8 | 233 then 227 | 0/4 | 0 | 4 |

Every sweep completed both trials before the new policy was applied.
Head 233 had the lower last error on these four fixed trajectories
and the fresh panel. With 233 first, the rule had too few competitors
at that trial's observations. Calling that order safe would be
misleading. Rejections in that order were of head 227 at step 8 or
later. No fit was actually cancelled.

The following values are head 233 minus head 227 in percentage
points of mean relative gradient magnitude error via density.
Positive favors head 227. Values average the two futures within
each of 64 validation families with equal weight per family.

| Backbone | Stream | Step 8 | Step 64 | Step 698 |
| ---: | ---: | ---: | ---: | ---: |
| 227 | 227 | +2.20 | -2.06 | -5.00 |
| 227 | 233 | +3.38 | -2.74 | -4.00 |
| 233 | 227 | +1.85 | -5.02 | -1.56 |
| 233 | 233 | -0.20 | -5.98 | -1.55 |

The last pair is the exception at step 8. The original four test
reversals became three on fresh validation data. The change in
ranking by step 64 is a reason to check proposed cutoffs on completed
histories. It does not make step 64 generally safe. These fits were
selected for diagnosis, the cohorts share data, and policies replay
the same fits. The twelve sweeps are not twelve independent studies.

## Verification and reproduction

Eight two-trial baseline runs logged each of the eight fixed curves
in both orders. Each later rule reused both original run IDs and
launched zero new recipes. An independent check rebuilt each rung,
skipped point, winner, coverage count and warning from the exported
training logs. All 12 selected CLI JSON reads matched the Python
run and trial details, including historical runs after edits. All
12 CLI text reports agreed on warnings and untested winners. This
does not measure saved training time or live cancellation latency.

The private sweep-ranking-2026-12-29 collection retains the Git
bundle, raw validation traces, archived log products, all reports,
scripts, environment instructions and browser checks. Use check.py
with the collection directory and --offline to audit the reports.
Use panel.py with the W49 archive and a new destination to recover
the validation curves, then replay.py in a fresh PostgreSQL store
to repeat the experiment. The project and its inputs stay local.

At 611c66b0 all 54 sweep tests passed against disposable PostgreSQL
16. An earlier summary fixture was missing its run list. The first
browser launch also needed an absolute interpreter path. After using
the local virtual environment the headless six-trial check passed,
including in-place live updates, the cutoff counts, two actual
cancellations, historical edits and layout at widths 390 and 1440
in both themes. The browser exercised unobserved outcomes. The CLI
and Python checks exercised the rejected-winner warning.
