# A85 · Can the exact study bundle be recovered?

## Decision before editing the reader

At db77199b the retained Map has 364 studies. The source guide covers
283 of 325 entries with Git revisions. The 42 missing commands include
Steering fork and earlier steering, plume and decoder experiments.
[A84](https://github.com/MrScripty/Tuldok/pull/771) found only 175
entries on a new scan of local tips. Preserve the accumulated Map.

Reproduce a second gap with two trusted bundles. Both contain the
requested historical commit. Only one contains a second experiment.
Restoring with --keep-branches should allow an owner who recorded the
full archive SHA-256 to detect substitution of the smaller file before
Git reads it. Keep today's behavior when the caller omits the digest.
Accept an optional --expect on restore-study and the equivalent Python
keyword. Reject malformed and mismatched digests. Verify a private copy
so later edits to the supplied file cannot change the selected branches.
Preserve checked revision, recipe and settings identities, local-only
operation, remote exclusion and no-clobber publication. Never run
project code. The digest identifies bytes, not their authorship.

Rehearse every recorded revision from trusted local sources on CPU.
Use the original independently recorded bundle digests where available.
Capture current branches for the steering project and identify other
archives by revision. For each recovered checkout compare manifest ID,
Git HEAD, clean status, branch and tag targets, and recipe and settings
digests. Require no remote. Keep every failure and verify no partial
checkout. Prepare private commands only for successful cases. Separate
unversioned entries and source recovery from training and data recovery.
Use Python 3.12, CUDA hidden, four logical CPUs, up to two concurrent
restores, 4 GiB without swap and no database. Never change the live Map,
the source repositories or any measured checkout.
