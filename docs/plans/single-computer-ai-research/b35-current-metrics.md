# B35 · Compare several outcomes on the same live fits

## Protocol before changing the reader

At 82164ba4 the offline reader can rank multiple metrics together.
The live case reader repeats checkout, evaluation and input checks
for each outcome. Use the three B20 validation projects at seeds 17
and 29. Clone their archived Git bundles into private storage. Rebuild
all nine producers per project on CPU. Keep the same products during
timing. Rank the candidate against the baseline on all directed metrics
in definition order. Preserve every row, group, count, trace, direction,
selection and lineage record of the individual calls. Recheck each
request after changes. Preserve both existing wire contracts.

Time a complete panel of two pairs with one Python client. Include
JSON encoding and exclude client opening, setup and verification. Run
one warmup and six measured rounds per project before implementation.
Afterward alternate the order of separate and combined calls across
six rounds after warmup. Use CPU 8, CUDA hidden, one math thread and
an isolated PostgreSQL 16 cluster. Require a 2× median improvement on
both six-outcome studies and report decoder timing as a single-metric
control. Separately count product checks. Require identical results
against the original responses, CLI agreement, the same producer IDs
and an independent ranking from raw files. Compare with direct Python
on indexed local outputs with digest checks. Only claim a lead over
that control for at least 10% lower median. Its inputs are preselected
and do not include verification of upstream data and fit products.
Report all misses. These are local machine timings, not researcher
outcomes or a model quality comparison.
