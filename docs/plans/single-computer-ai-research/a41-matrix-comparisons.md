# A41 · Which control goes with this model?

## Checks before implementation

At d4c9ea10 a matrix creates variants and controls with the same design
parent. Check whether a researcher selecting one variant on Map can
reach its own control, and from the control every same-seed variant.
Keep comparison, design ancestry and training inputs distinct. Report
planned steps and specify which settings differ. Avoid exposing setting
values in the link. No new build dependency or implied weight transfer.

Exercise a nonalphabetic arm order, a control with its own edits, more
than one candidate, different per-step costs, repeated seeds across
arms, the draft and CLI paths and separate validation and final panels.
Cover old reports and selection from an old validation panel. Reject
tampering, including removing an expected link or switching a seed.
Require preview digests to cover the new definitions. Verify rollback,
plan reuse and unchanged independent-fit checks.

For a real check, clone the saved CPU character-flow project twice in
isolated PostgreSQL 16 databases with separate homes. Run the original
study at 54df891 and regenerate from a286747 with the new code. Keep
the original two seeds, two arms, 1,600 updates, one thread per fit and
the declared finalist. Require identical template, training commands,
settings, design identity, raw and EMA weight hashes, validation and
test measurements. Compare full historical reports using both readers
on the same records. Verify navigation in a read-only browser session
and check for unrequested builds. Use CPU-only PyTorch, no visible
GPU, 3 GiB per study and preserve both projects privately. These are
replays for testing provenance, not additional independent observations.
