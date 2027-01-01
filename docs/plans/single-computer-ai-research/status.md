# How close is Tuldok to the single-computer research goal?

**1 January 2027 · Active, acceptance pending.** This update covers
[merged work through d7ec7b7c](https://github.com/MrScripty/Tuldok/tree/d7ec7b7c17e3b4d7278c128271bcb52f82061615).
Results below retain their original revisions, hardware and endpoints.
Library counts describe specific local snapshots.

The three studies cleared the training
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

## Which comparisons still need a win?

The table above uses one common restart experiment. Later CPU studies
changed the endpoint or the starting evidence. Keep those results
separate when choosing what to work on next.

* **Decoder.** Including private staging and measuring through step
  27, [empty allocation](b64-staged-resume.md) took 6.383 seconds
  against 5.938 for Accelerate with empty allocation. All 42 launches
  agreed on the updates and final state fingerprints. The 7.49%
  slowdown leaves staging and recovery together as the relevant cost.
* **Plume.** A [fresh restart comparison](b67-plume-restart.md)
  found a 1.8% slowdown against PyTorch. The median restore itself
  took only 3.98 ms. With [a damaged newest save](b68-damaged-recovery.md),
  Tuldok took 1.960 seconds through update 603 against 1.956 for
  Accelerate. Neither reached the 10% advantage.
* **All three.** [Diagnosing a damaged transfer](b71-diagnose-exports.md)
  matched all 225 answers. [Overlapping verification and reading](b82-input-prefetch.md)
  matched all 3,600 answers across three prototypes and refused all
  432 damaged inputs. Neither experiment cleared the competitive
  target on any of the three pilots. The prototypes are research
  evidence and remain separate from the released reader.

For the next comparison, start from a research question and an
unfamiliar project. Include locating the right run, confirming the
inputs and reaching a correct decision. Give competing tools the same
starting information. Keep the existing measurements with paths
supplied as controls for the cost of reading alone.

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

[Following one case across metrics](b51-find-case.md) now takes one
call even when its rank changes. On a plume study with forecast traces,
median time fell from 833 to 293 ms. Python with a fresh index took
215 ms and a prepared index took 103 ms. All 144 answers agreed across
the four studies and four methods. The comparison supplied the case ID
and excluded the time to write the Python reader.

[Overlapping decoder verification with trainer setup](b48-restore-overlap.md)
saved 416.5 ms through restore. Through update 27 Tuldok took 0.53%
longer than direct PyTorch. All 21 launches matched the next three
updates. The timing excludes staging and uses a different endpoint
from the first-update comparison above.

[Following five difficult cases](b56-follow-cases.md) cut plume
trace retrieval time by 83–84% in two trials compared with the
previous Tuldok API. [Verifying several saved results](b57-shared-inputs.md)
together saved 36–80% over separate calls and matched all 400
answers. Neither task reached the target of a 10% reduction against
the faster direct Python control. Both supplied the starting inputs
and excluded the time to prepare the direct readers.

[Reviewing two decoder checkpoints](r43-multiple-saves.md) took
403 ms by median on two logical CPUs, down from 772 ms. Direct Python
with both paths supplied took 389 ms. The review now detects a state
or receipt changed during another hash and a replaced inventory
directory. These timings cover verification alone. The recovery
comparison still needs to include selecting a safe parent and
resuming through the first new update.

## What has changed since the December 30 assessment?

* **Continuation.** The [score reader](r52-confirmations.md)
  previously reported an exact match even when a restoration record
  disappeared mid-read. It now refuses all 16 controlled replacements
  across four histories. The original reader accepted all 16.
* **GPU scheduling.** [Admission after waiting for a project](g42-admission.md)
  now checks capacity again. The delayed CPU fixtures caught a conflict
  before launch. Actual desktop GPU behavior still needs a candidate run.
* **Model inspection.** [Large NumPy scans](m15-changed-tensors.md)
  cut changed-decoder comparison time by 14.3% and 21.9% across two
  orders. The complete saved comparison improved 7.4% in one order and
  slowed 1.5% in the other. Faster mapped controls assumed stable,
  finite FP32 files and omitted export checks.
* **Data and replay.** [Decoder verification](d15-decoder-inputs.md)
  now checks the sampled sequence and its input links. The CPU
  iterator reproduced the hashes for both small studies. Recheck
  older retained products before claiming equivalent input evidence.
* **Agent workflow.** The [interface review](../../research/agent-interface-review.md)
  supports continuing research. Both handoff routes reported the two
  missed objectives despite the author's positive claim. How reliably
  an unfamiliar agent interprets this evidence remains open.
* **Reinforcement learning.** The [steering Map check](a69-episode-links.md)
  followed 128 source links for 64 evaluations back to earlier
  results, including on a narrow screen. In a [matched random control](f13-steering-lottery.md),
  20 of 32 countdown seeds favored the learned rule, one favored
  random and 11 tied. Timing accounted for 0.001792 of the 0.002020
  mean cost advantage on the fresh panel. This describes those
  trained controllers.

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
   preserved the previous verified checkpoint. Repeat these checks on the
   candidate GPU trainers and measure lost work and recovery time.
2. **Plan one GPU.** The [forecast measurements](plan.md#g23-results)
   cover rotating checkpoints and growing logs. The [decoder sampling
   rehearsal](g34-decoder-sampling.md) reproduced the CPU memory report.
   In the [CUDA follow-up](g35-decoder-meter.md), sampling memory
   every fifth update added 1.30% to total time in one session.
   Sampling every update added 15.92% in another. Both preserved
   training state. The monitor stopped the third session on
   unattributed GPU use. The fourth never ran. Repeat the measurements
   and verify the remaining exit handling on the candidate.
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
   stream recovered 0.402 points. This selected pair leaves the broader
   cohort difference unexplained. In a separate
   [72-network experiment](../../research/jepa-command-access.md),
   a teacher starting from different weights reduced the gain from
   distinguishing two commanded futures. This accounted for 10.49
   of 17.53 points of extra sharp-density error with the full teacher.
   The original six versus twelve comparison remains open.
   Audit unknown source independence case by case.
5. **Unify the workflow.** The [native map](a49-native-library.md)
   can find JEPA from a different open project and
   [reopen the library](a55-library-session.md) after sign-in or reload.
   [Design ancestry](a51-design-ancestry.md)
   distinguishes a variant from an inherited model. The
   [study family](a53-study-family.md) also shows analyses without
   models. [Private backups](r25-library-backup.md) can preserve
   curated titles and links. [Agent handoff tests](a33-handoff-regression.md)
   measure retrieval and request cost. A [fresh offline installation](a56-library-picker.md)
   recovered one project and its 137-entry index. In a separate
   [144-entry desktop copy](a57-saved-studies.md), automated checks
   followed Small research experiments to its Git parent and found the
   JEPA action study through library search. The index records links.
   The [172-entry library audit](r31-library-recovery.md) restored
   58 private backups. They match 31 entries by project and revision,
   seven with checkpoints. The remaining entries need separate
   evidence of run history wherever they represent trained models.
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

## What changed in the latest studies?

By [2a10bdf3](https://github.com/MrScripty/Tuldok/commit/2a10bdf334e62c0050622881e24a7943cd7d98de),
[the seed comparison](https://github.com/MrScripty/Tuldok/blob/2a10bdf334e62c0050622881e24a7943cd7d98de/docs/plans/single-computer-ai-research/b58-seed-metrics.md) could distinguish average
regressions from ones that recur for every seed. On sharp plumes,
JEPA had higher mean error than direct training on 40 of 64 cases.
Zero cases had higher error at all twelve seeds. This leaves the
cause of the six versus twelve difference open.

[The branch audit](a59-retained-branches.md) located 19 missing
recipe sets. After repair the Map covered all 90 eligible sets in
that audit. An entry can record the ancestry of a design even when
the training history is unavailable.

### What can we trace in the desktop Map?

From **Small research experiments**, open **Map → Research library**
and search for **JEPA · forecast with or without actions**. JEPA
studies occupy separate projects in this collection. Selecting a study
opens its own family tree. A [Git branch](a63-git-forks.md) can explain
where a design came from. A [study comparison](a64-study-comparisons.md)
does not establish that one model inherited weights from the other.

The 30 December evening snapshot had 326 entries, 139 with JEPA in
the title. Of the 326, 287 named a revision, 206 linked saved results
and 67 linked a project backup. These counts overlap. They count
nonempty fields in the private desktop index, including work awaiting
review. They cannot tell us how many fits we could resume. The earlier
[recovery audit](r31-library-recovery.md) tested restoration on a
smaller snapshot.

[Checking analysis inputs](r41-match-inputs.md) found 1,224 exact
matches among 1,366 files across 31 revisions. Twelve files had more
than one possible producing run. Four revisions had no matching files.
Packing predictions into one array can remove all direct matches.
Reproducing that preparation is a separate check.

### What did the latest comparisons establish?

- [Empty plume forecasts](../../research/jepa-empty-response.md)
  explained 18.17 of the 18.35 additional percentage points in JEPA’s
  lead on learned gradient magnitude at lower mass. Direct training
  still won on density. This isolates a response to signal strength
  on twelve frozen pairs. It leaves the original cohort difference open.
- [Diagnosing two damaged fits per export](b71-diagnose-exports.md) matched
  all 225 answers. Relative to the faster Python control, Tuldok saved
  1.6% on the decoder and 1.0% on plume and took 1.5% longer on images.
  None reached the 10% target.
- [Comparing decoder weights byte for byte](m12-exact-weights.md)
  took 36.73 ms in Tuldok and 27.84 ms with the fastest direct reader
  given the files. The first comparison had favored Tuldok until the
  control switched to comparing full words. Include the cost of
  locating and verifying the source runs in a separate experiment.

### Earlier measurements on individual revisions

- [Including the private copy](b64-staged-resume.md)
  changed the decoder comparison. Skipping random initialization
  saved 1.84% over ordinary Tuldok. It took 7.49% longer than
  Accelerate with the same optimization. All 42 CPU launches agreed
  on the next three updates and final state. The example still
  initializes normally.
- [Recovery history](https://github.com/MrScripty/Tuldok/pull/607)
  returned the decoder's checkpoint, parent and timings starting
  from its validation score. One CLI command took 462 ms by median.
  The earlier two took 917 ms. This comparison measures the cost
  of reading recorded evidence within Tuldok.

- [The JEPA timeline](https://github.com/MrScripty/Tuldok/pull/604)
  follows 72 networks at eight training states. The advantage of
  matching student and teacher starting weights for distinguishing
  commanded futures reached half its final value and stayed above
  it from update 128 on ordinary density and 256 on sharp density.
  This compares initializations within JEPA.
- In Small research experiments, search the Map for **When does
  steering diverge?** The desktop library after this study contained
  176 entries. Of 137 with recorded revisions, 34 had a matching
  project backup and seven had a checkpoint in one. This counts
  recorded links. The earlier [full recovery audit](https://github.com/MrScripty/Tuldok/pull/598)
  tested a different snapshot of 172 entries.
- [Decoder memory trial](g40-qualified-meter.md)
  measured 1.07% extra total GPU time with sampling every fifth update
  and 6.96% with continuous sampling. Continuous measurement still
  missed the paired time limit. Separate sessions cannot isolate
  the effect of a software change.

[The integration check](integration-dec30.md) combined 14 branches. All
285 tests in the changed Python modules passed, including the two
private disk tests, as did the workspace and browser checks.

A [second integration check](integration-recovery-dec30.md) restored
all three historical CPU studies into fresh storage. Each validation
score led to the expected checkpoint. The recent audit found every
damaged state in five separate trials. Verification of a score failed
only for damage to its selected checkpoint. This check covered a
combination of pending revisions.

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
