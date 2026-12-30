# How close is Tuldok to the single-computer research goal?

**30 December 2026 · Active, acceptance pending.** This assessment covers
work merged through `2de61efd`. The three studies cleared the training
speed floor on individual revisions. Only the image project cleared
the CPU restart target. The decoder and plume projects still need a
competitive advantage in recovery, iteration or diagnosis. All three
need verification on the same release candidate.

All three reference projects completed training, interruption, checkpoint
continuation, held-out evaluation and replay in fresh storage on the same
24 GiB workstation. Each compared two alternatives at four paired seeds.
The [study guide](../../research/studies.md) explains why only the plume
result clearly favored one architecture. An inconclusive scientific result
can still pass a reproducibility check.

| Reference project | Full study and replay | Median sustained GPU training rate as a share of direct PyTorch | CPU time to first new update after restart vs faster control |
| --- | --- | ---: | ---: |
| Byte decoder, 50.76M parameters | [8 fits](l3-results.json) | [99.6%](b9-decoder.json) | 1.1% longer |
| Character flow, 24.86M | [8 fits](i4-results.json) | [100.6%](b8-images.json) | 14.2% shorter |
| Plume transport, 18,181 | [8 fits](s2-results.json) | [97.2%](b7-transport.json) | 10.7% longer |

The 90% floor applies to the training rate. It says nothing about setup
time, usability or the percentage of the goal complete. The separate
[restart comparison](b33-restart-progress.md) used CPU workloads, three
rounds per project, direct PyTorch and Accelerate. Only images cleared
the target of 10% less time to make new progress. The
[iteration comparisons](../../research/studies.md) also found that Tuldok
could restore saved evaluations faster than DVC while Python with the
right folder supplied was faster still.

[Retrieving multiple measurements](b38-evaluator-cost.md) in one
command cut the median time for the image and plume case lists by
42% compared with the previous Tuldok commands. Direct Python took
26–30 ms given the correct file, digest and producer IDs.

## Where is the researcher advantage?

The [live diagnosis comparison](b43-shared-cases.md) now includes
finding current producers and checking three result trees. All 84
answers agreed. The combined CLI was 6.70 times as fast as separate
calls for images and 5.77 times as fast for plumes. A direct Python
index still won all three projects. [Offline diagnosis](b45-offline-startup.md)
also works without a database driver. Median time fell 42–47% across
four studies, with direct Python still faster on every one.

[Building the index on every request](b49-new-study.md) still left
the CLI 13.1% slower on the decoder, 59.0% slower on images and 30.4%
slower on plumes. All 63 answers agreed. The Python reader trusted
database flags and omitted checkout checks and prediction traces.

[Following five cases across metrics](b56-follow-cases.md) reduced
median time on plumes with traces from 131 to 22 ms. The repeat went
from 122 to 19 ms. Direct Python took about 2 ms with a prepared index
and 6 ms with a fresh one. The decoder gained less than 3% in either
run because one call already returned its single ranking.

[Verifying shared inputs](b57-shared-inputs.md) in a batch cut median
time by 36–80% across four studies compared with single Tuldok calls.
All 400 answers agreed. None of the batches reached the target of
10% less time than the faster direct reader. These comparisons supply
the run IDs and exclude the time to write the readers.

[Overlapping decoder verification with trainer setup](b48-restore-overlap.md)
saved 416.5 ms through restore. By the third new update Tuldok took 0.53%
longer than direct PyTorch. All 21 launches matched the next three
updates. The timing excludes staging and uses a different endpoint
from the first-update comparison above.

## Evidence and remaining checks

1. **Protect runs.** The [issue register](issues.md) records regression
   checks for parallel edits, changed inputs and interrupted publication.
   [Checkpoint review](r24-recovery-interval.md) shows elapsed trainer
   time between the saved step and the last recorded step. Two decoder
   steps spanned 5.44 seconds and 170 plume steps spanned 2.77 seconds.
   One [real GPU cancellation](g27-cancel-exit.md)
   lost 64 logged updates. On CPU, [two plume deadline stops](r28-deadline-stop.md)
   preserved 73 and 11 more updates than the periodic saves. Both resumed
   at the next step. [Interrupting a decoder write](b48-restore-overlap.md#integration-with-interrupted-writes)
   preserved the previous verified checkpoint. [Command deadlines](r31-command-deadline.md)
   now limit waits between checks even without an early save request.
   Repeat the cancellation and recovery checks on the candidate GPU
   trainers and measure lost work and recovery time.
2. **Plan one GPU.** The [forecast measurements](plan.md#g23-results)
   cover rotating checkpoints and growing logs. In the first
   [decoder GPU trial](g35-decoder-meter.md), recording memory every
   fifth update added 1.30% to total time. Recording every update
   added 15.92%. The guard stopped the third session on unattributed
   GPU use. Only one session per schedule completed. The GPU exit
   handoff still needs verification.
3. **Diagnose models.** [Full BF16 scans](m5-scans.json) reached a
   billion parameters per model. [Decoder inspection](m4-reference.html)
   links checkpoints to case changes and attention. Measure the remaining
   GPU instrumentation overhead and time to diagnose a known failure.
4. **Defend comparisons.** Duplicate splits and repeated timings have
   regression coverage. [Validation overlap](d12-sensitivity.json) and
   [JEPA seed omissions](w56-fit-omissions.md) show how to check a
   conclusion. The JEPA ranking changed with the readout in both cohorts
   and survived every single fit-pair omission. Changing the
   [calibration data](../../research/jepa-signals.md) also reversed a
   local comparison with the networks frozen.
   A [crossed panel](w61-panel-exchange.md)
   attributed 1.19 points of a 2.53-point difference in the effect
   of changing the teacher to the fits, 1.06 to calibration and 0.28
   to test cases. No single factor met the dominance rule.
   For [seed 97](w63-seed-97.md), switching initial weights recovered
   4.833 of a 5.591-point sharp-density advantage. Switching the training
   stream recovered 0.402 points.
   [Comparing 72 frozen networks](../../research/jepa-command-access.md)
   located a difference in how much steering information helped a
   linear readout. With the full teacher, mismatching initial weights
   reduced that benefit by 10.49 percentage points on sharp density
   and 0.65 on edge strength. This compares starts within JEPA.
   The original six versus twelve comparison with direct training
   remains open. Audit unknown source independence case by case.
5. **Unify the workflow.** The [native map](a49-native-library.md)
   can find JEPA from a different open project and
   [reopen the library](a55-library-session.md) after sign-in or reload.
   [Design ancestry](a51-design-ancestry.md)
   distinguishes a variant from an inherited model. The
   [study family](a53-study-family.md) also shows analyses without
   models. [Private backups](r25-library-backup.md) can preserve
   curated titles and links. [Agent handoff tests](a33-handoff-regression.md)
   measure retrieval and request cost. A [fresh offline installation](a56-library-picker.md)
   recovered one project and its 137-entry index. A later
   [branch audit](a59-retained-branches.md) found 19 missing recipe
   sets. After repair the Map covered all 90 eligible sets from that
   audit. An entry can preserve a design without its training history.
   Check backup coverage separately.
6. **Prove breadth.** Alongside the three GPU studies, the
   [smaller CPU experiments](../../../examples/model-families/) exercise
   audio, multimodal queries, adapters, four-bit weights and control.
   Repeat supported workflows together on a candidate and retain the
   exact revisions, failures and replay instructions.

## What have the integration trials established?

- [JEPA handoff](r27-curves-handoff.md) recovered the curves analysis
  with its active branch, all 137 Map entries and zero builds. Offline
  verification identified a changed upstream prediction. This covers
  one project and its library index on the same computer.
- [Staging experiment](b39-staging.md)
  reduced median decoder staging time by 16.8% on two CPUs. The small
  plume control missed its slowdown limit. A [repeat](b40-small-staging.md)
  passed on both CPU configurations. The original slowdown remains
  unexplained. Staging falls outside the
  restart clock in the table above.
- [Combined forecast](g29-storage-capacity.md)
  matched 12 independent calculations under time and disk limits.
  An actual launch still requires headroom for forecast error,
  temporary files and other work.

## What is still under review?

These measurements come from separate branches after the revision above.

- [Recovery audit](https://github.com/MrScripty/Tuldok/pull/598) restored
  58 private archives. Of 172 Map entries, 133 had a recorded revision.
  Only 31 had a backup matching both project and revision. Seven of
  those had a checkpoint. Other entries can include reports or editable
  sources. An archive restore alone cannot establish scientific replay.
- [Decoder memory trial](https://github.com/MrScripty/Tuldok/pull/600)
  measured 1.07% extra total GPU time with sampling every fifth update
  and 6.96% with continuous sampling. Continuous measurement still
  missed the paired time limit. Separate sessions cannot isolate
  the effect of a software change.

## What would justify completion?

For each reference project demonstrate an advantage over the strongest
applicable control in iteration, recovery or diagnosis. Include the time
to locate and check the right evidence. Repeat efficiency, correctness
and compatibility checks on the candidate. Once it is complete, run the
[independent walkthrough](walkthrough.md). Automated sessions cannot
establish how a researcher performs these tasks.

See the [full objective](../../goals/single-computer-ai-research.md),
[plan](plan.md) and [issue register](issues.md) for acceptance criteria,
commands and limits.
