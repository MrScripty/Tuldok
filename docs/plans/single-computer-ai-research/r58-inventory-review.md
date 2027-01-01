# R58 · Does the newest checkpoint stay newest during review?

## Protocol before implementation

At ce53caa1 the recent, latest and discovery readers hold a shared
lock and check that the same checkpoint directory is still present.
A trainer publishing through Tuldok honors this lock. A separate
transfer or manual restore can add a published step inside the
existing directory while the reader hashes a large state.

Reproduce that interleaving on copies of the R43 decoder and plume
saves. Move step 26 or 739 out of the directory. Put it back during
the first payload read of step 25 or 600. Check both the latest
plan selection and the recent audit. A changed listing must stop the
review without returning a stale selection. On a new stable review
require both verified steps and the exact latest identity. Corrupt
the latest save, require refusal without fallback, then repair and
verify. Check changes to omitted slots, private writes, new roots,
discovery and limits. Verify source archive hashes before and after.

Keep the existing lock and bounds. Do not load trainers during review
or hash payloads again. Preserve identity rechecks after long reads.
Exercise real continuation, interrupted writes, CLI and checkpoint
tests in isolated storage with PostgreSQL 16. If the bundled reader
changes, repeat the R43 direct and managed decoder training checks on
CPU 8 with hidden CUDA, one math thread and a 4 GiB limit without swap.
Require matching scientific fingerprints in both activation modes.
This is a correctness test under concurrent file transfer. It cannot
establish an end-to-end recovery time advantage.
