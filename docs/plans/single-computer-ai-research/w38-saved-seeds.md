# W38 · Which cases regressed across the same seeds?

A W37 export contains three arms, one observation per family and no
live run store. Saved case comparison works for one pair. Saved
condition analysis requires two arms and two crossed groups. A
researcher investigating the third arm should not have to reconstruct
the matching design or discard a control.

Add an offline CLI and v1 read for complete matched seed panels.
Resolve the requested arm order and seed from the committed recipes,
reuse historical metadata and content checks, and include the whole
benchmark roster. Support multiple readings per case. Require exact
case and group alignment. Give each case the same weight, average
within seed and show each candidate minus the chosen baseline. Keep
every run identity, seed change and omission range. Rank cases by
mean regression and count how often each lost across seeds.
Limit displayed losses without changing aggregate values.

Do not imply that saved recipe settings verify independent fit lineage.
Use descriptive results and preserve live inference checks. Reject
missing arms, repeated seeds in an arm, drift in settings, incompatible
panels, null readings, nonfinite arithmetic and damaged products. Keep
the existing two-factor interface working. Verify the CLI without a
database, check against raw W37 observations and live comparisons, and
repeat in an independent checkout. Keep workload and output bounded.
