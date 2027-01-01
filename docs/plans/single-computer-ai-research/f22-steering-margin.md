# F22 · Which steering decisions deserve extra predictions?

## Before building the validation study

[Packed steering](https://github.com/MrScripty/Tuldok/pull/724)
kept the four-step rule's gains but took 41–42% longer than packed
two-step predictions. Test whether the absolute gap between two-step
costs is useful for directing a limited number of extra predictions.
Small gaps might mark decisions easily reversed by later feedback.
They could also indicate that neither path matters much.

Recover Steering packing at 9e5aa888 twice. Keep the same 24 countdown
fits, seeds 301 through 324. Use four new validation panels 719301
through 719304, 512 starts each. Check reflections separately. Keep
test scores out of this comparison. Retain every fit, start and tie.
The inference target is these controllers on this new set of panels.
Neither repeated exports nor cases add independent fits.

Use the previous ten-command policy. On each first extra coast offer
compare retaining and spending the veto through two steps or the end.
Where three or more commands remain including the current one, consider
the offers at that tick within each panel and fit. Allocate floor(N/4)
extended forecasts. Rank absolute two-step gaps ascending for close
and descending for far. Resolve ties by original start index. The random
control samples that many indices uniformly without replacement using
Python Random seeded by 10 times the panel number plus the zero-based
tick. Use the same draw convention on reflected starts. Continue each
selected pair through four commands or the end without recomputing
its second step. Require strict predicted savings to coast.

Run short, deep, close, far and random online. Verify matched network
calls and input rows on the three restricted policies. Whole-panel
scheduling is part of the rule. This is a budget for additional
network inputs, with no latency or single-vehicle claim. Calculate
the exact expected score under the random allocation separately by
weighting the short and deep outcomes at each tick by the realized
quota fraction. Report this expectation as uniform, never as a sixth
executed policy. Check paths independently against full trajectories.

Use improvement in ten-command cost, positive for lower cost.
Average starts then panels then fits with equal weights. Prefer close
for follow-up only if its mean gain over short and uniform is positive
on all four panels and after omitting any one fit, it beats uniform on
at least 18 fits, full depth beats short overall, and close captures at
least half the full mean benefit using at most a quarter of the extra
network rows. Report far and realized random as controls. Separate
helpful from harmful changes for each allocation.

Before launching require exactly 24 evaluation jobs per copy and
zero training. Use private PostgreSQL 16, hidden CUDA, one thread per
worker, at most two concurrent jobs, four logical CPUs, 4 GiB RAM
without swap per build and 10 GiB free to start. Compare both exports
with independent score replay and verify parent training identities.
Keep the child branch, backup and Map links to every original fit.

## Exploratory question after primary scoring

Close captured 49.29% of the benefit. Keep the original 50% threshold.
Check whether the gain over uniform came from changing more decisions
or from a larger net benefit per changed decision. Weight each eligible
offer by its probability of selection for the uniform control. Compare
the savings through the four-command horizon with the final result on
every start where close lost to short. Retain per-fit totals and
identify the worst fit. This is accounting on observed paths. It does
not identify a general property of all controllers or suggest that a
different threshold would pass on held-out panels.
