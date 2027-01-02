# B103 · Which scores explain the loss hidden by the mean?

## Before implementation

At 6d17f359 the decoder in [B96](b96-matrix-case-trace.md) has
12 cases where at least one fit lost despite a tie or improvement
on average. The other two studies have zero. [A77](a77-mixed-regressions.md)
identifies the strongest such loss and gives its deltas. Even with
`--follow`, obtaining the actual scores behind it takes another
verified selection. The within-arm text view omits the example.

When following regressions, include the two levels for that primary
example on every requested outcome. Select separately per candidate,
and independently for paired subsets. Keep the example outside the
limited mean ranking even if it ranks on a secondary metric. Keep
explicit selections and summary JSON unchanged. Test a tie, an empty
ranking, multiple outcomes, sign conventions, run identities and a
panel with no hidden losses. Require no added file reads. Check
the two independent Steering cohort exports against direct scores.

On each B42 validation panel return the worst five mean losses and
this extra case when available, with unrounded observations, ranks,
signed changes, direction, overall change and fit and evaluation IDs.
Compare the matrix reader to the prior matrix plus a named read only
if needed, and single-pass direct Python with discovered and prepared
settings. Pin the inventory and verify all result and input trees.
Check byte equality with the direct calculation on every call. As in
B96, clear Tuldok's file cache, warm each route and reverse all 24
orders for a second pass. Include encoding and exclude process launch,
writing analysis code and human decisions. Use four logical CPUs,
one math thread, 4 GiB memory, no swap, CUDA or database. Report a
time advantage only for a median at least 10% below every alternative
on both passes per project. Keep negative results. A reduction in
verified requests alone is useful when it preserves all evidence.

## Steering check before intervening

On the two retained Steering cohort exports, the extra case for
contiguous versus interleaved processing was p720304-482. All 24
pairs of values matched the raw readings for three contrasts. The
stored actions diverge at tick six on controllers 303 and 311.
Only the controller getting a longer forecast coasted there. Check
whether toggling that vehicle's forecast alone exchanges the two
trajectories, including all ten commands and the exact cost. Keep
the model, state, other 127 vehicles, their allocations and batch
order unchanged. Replay both assignments on both copies. Reject the
explanation if the ordinary replay differs, any other vehicle changes
commands, or the forced action sequence or cost differs from the other
layout. This is an explanation for one selected case.
