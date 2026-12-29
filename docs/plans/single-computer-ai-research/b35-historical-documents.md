# B35 · Reopen the committed documents behind a saved comparison

## Protocol before changing the reader

At 02ce19a5, opening W19's 12 paired sharp results together runs 26
Git content commands, including one per recipe. Can we reduce this
without trusting another request's bytes? Require at most two content
commands for that selection and one per B31 case comparison. Check all
paths and individual limits first, read regular files only, bound
prefetch by count and bytes, preserve order and presence-only requests,
and reject inconsistent Git responses. No new cache or user operation.

Reuse [B31](b31-saved-case-set.md)'s four verified archives and
their frozen answers, including all 74 rankings and provenance.
Also freeze the complete W19 sharp saved-seed answer from 02ce19a5.
Require exact answers every time. No new training or test selection.
Compare both revisions in six paired CPU rounds, alternating which
runs first. Pin one thread, one core and a 3 GiB scope. In a fresh
interpreter per revision and round, instrument one warmup per panel
to count Git calls. Then time three full reads without instrumentation
and take their median. Exclude startup, assertions and JSON encoding.
Report median paired time reductions for all five panels. Aim for at
least 10% on the 24-fit read with no panel more than 10% slower.
Report B31's trusted Python control with auxiliary digest reuse on
the four ranking panels for context. It skips historical Git checks
and has no equivalent seed analysis. These warm reads on a shared
machine do not measure time to a correct research decision.
