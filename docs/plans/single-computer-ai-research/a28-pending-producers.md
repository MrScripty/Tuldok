# A28 · Which validation outputs already have a producer?

## Reproduction at 3e70d454

On a fresh W41 motion clone with motion built and transfer missing,
saved_case correctly withholds all comparisons. In the A27 preflight
the current producer was only identifiable through a separate history
query. The two reads can observe different local runs. Use the same
locked inspection to show available producer identities alongside
pending work. Do not claim a file comparison until the entire panel
is ready.

Require a separate field in the full study and counts in its receipt.
Restrict identities to built, committed, current validation products.
Exclude stale, missing, scratch and adopted products, upstream inputs
and omitted final runs. Handle individual benchmark subjects. Keep
the receipt bound to the full report, including changed producers.
Leave complete reports, approved build plans, verification, coverage
and check semantics alone. Exercise partial steps and benchmarks,
changed bytes, a replacement run with identical bytes and an untouched
complete check. Use CPU and disposable PostgreSQL. Verify the live
W41 result against the exported inventory and note with no history
lookup, no execution and one fewer API call in the partial state.
