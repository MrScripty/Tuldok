# How close is Tuldok to the single-computer research goal?

**29 December 2026 · Active, acceptance pending.** This assessment covers
work merged through `40c686bd`. The measurements below come from the
individual study revisions. They have not all been repeated together
on one release candidate.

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

## Evidence and remaining checks

1. **Protect runs.** The [issue register](issues.md) records regression
   checks for parallel edits, changed inputs and interrupted publication.
   [Checkpoint previews](r15-checkpoint-preview.md) expose logged work
   beyond the last save. One [real GPU cancellation](g27-cancel-exit.md)
   still lost 64 logged updates. Measure the cost of stopping and recovering
   each candidate trainer, including writes in progress.
2. **Plan one GPU.** The [forecast measurements](plan.md#g23-results)
   cover rotating checkpoints and growing logs. Test the remaining
   desktop contention and budget cases with bounded workloads. Keep
   simulated failures separate from observed device behavior.
3. **Diagnose models.** [Full BF16 scans](m5-scans.json) reached a
   billion parameters per model. [Decoder inspection](m4-reference.html)
   links checkpoints to case changes and attention. Measure the remaining
   GPU instrumentation overhead and time to diagnose a known failure.
4. **Defend comparisons.** Duplicate splits and repeated timings have
   regression coverage. [Validation overlap](d12-sensitivity.json) and
   [JEPA seed omissions](w56-fit-omissions.md) show how to check a
   conclusion. The JEPA ranking changed with the readout in both cohorts
   and survived every single fit-pair omission. That leaves the training
   mechanism open. Audit unknown source independence case by case.
5. **Unify the workflow.** The [native map](a49-native-library.md)
   can find JEPA from a different open project. [Design ancestry](a51-design-ancestry.md)
   distinguishes a variant from an inherited model. [Agent handoff tests](a33-handoff-regression.md)
   measure retrieval and request cost. Verify that a fresh installation
   can recover the entire project and follow its history without the
   original storage.
6. **Prove breadth.** Alongside the three GPU studies, the
   [smaller CPU experiments](../../../examples/model-families/) exercise
   audio, multimodal queries, adapters, four-bit weights and control.
   Repeat supported workflows together on a candidate and retain the
   exact revisions, failures and replay instructions.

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
