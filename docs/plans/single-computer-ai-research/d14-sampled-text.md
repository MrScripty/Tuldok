# D14 · Did the decoder actually receive the shared validation phrases?

## Before inspecting the scheduled contexts

The [D11 audit](plan.md#d11-verification) compares the entire corpus
to 32 short validation passages. A fit can stop before reaching a
match. A matching phrase can also straddle two unrelated training
samples. Compare three- and five-word matches at distinct stages
of the short and long studies below. Keep validation scores fixed.
This checks exposure only and cannot establish memorization.

* Reconstruct the [R14](r14-checkpoint-lineage.md) CPU full and local
  attention fits from the retained traces, including training before
  both interruptions. Count steps once after checking the repeated
  rows. Require identical offsets and learning rates and agreement
  with the trainer's schedule over all 48 steps. Check both scores
  against the D12 seed 17 summaries before relating those results.
* Reconstruct [L3](l3-results.json) schedules for all four pairs of
  4,096-step fits with longer contexts. Require exact saved schedule
  hashes including learning rates. Regenerate the 512-context
  validation panel from the same pinned training sources. Check
  all published L3 validation regression IDs. Mark the panel as
  reconstructed unless all validation bytes can be verified.
  Also report the short D11 panel on these schedules for comparison.
  Do not score or select against any reserved test cases.

Count benchmark windows and the union of their word positions.
Separate corpus availability from containment within a single
scheduled input block, then include the last supervised target
byte. Require the complete training-side source words in order.
Respect UTF-8, document boundaries and BOS/EOS. Use D11 normalization.
Report counts after 48 and 4,096 long updates, paired by seed.
Check against a second calculation using complete words in each
individual context, with exact agreement on every matching window.
Verify unchanged D11 counts with the Tuldok reader. Reject a modified
trace or schedule. No GPU work or new fits. Use the private CPU
environment with 4 GiB, one math thread and no swap.
