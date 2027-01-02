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
