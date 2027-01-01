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

## Results on 1 January 2027

**The close-gap rule missed the predeclared target.** It took 24.28%
of the additional forecast rows and recovered 49.29% of the full
mean benefit. It beat the expected random allocation on all 24 fits.
Keep the negative decision alongside that advantage.

All four panel gains were positive against two steps (106.74, 104.05,
105.08 and 81.30) and expected random allocation (62.68, 51.92, 49.28
and 39.89). Omitting one fit gave ranges of 95.6–103.6 and 48.2–53.2.
Units are millionths of ten-command cost per start. Full depth gained
201.43 over two steps. Close gained 99.29. See the [per-fit results](f22-results.json)
and [study guide](../../../examples/model-families/margin/).

The [exploratory analysis](f22-losses.json) followed d392485b.
It weights each changed decision under random selection by its
probability of inclusion within tick, panel and fit. Let C and U
denote the number of changed decisions under close and the expected
number under uniform allocation. Let c and u denote total net savings
divided by the corresponding counts. Then (C − U)u accounts for
82.58% of the observed advantage and C(c − u) for the remainder.
The conditional rates aggregate starts, while the primary comparisons
weight the fits equally. All fits have the same number of starts.

Across the 96 panels, ordinary decisions and two-step forecasts used
4,392 calls and 2,139,534 network input rows. The three restricted
policies each used 5,202 calls and 2,222,340 rows. Full depth used
5,416 calls and 2,480,574 rows. These counts exclude the separate
reflection checks and the two reference trajectories for verification.

### What ran

Protocol 09206613 preceded the evaluator at 9387aec8. Tuldok at
9b3439de restored two copies of the trusted project. Each plan for
a5594a87 reused all 24 saved fits, requested only 24 evaluations and
then showed 25 built items with zero requested. Each verified inventory
contained 24 score runs and their 24 input models. The two evaluations
per fit have distinct run IDs. Each fit retained its original ID and
four parameter hashes from Steering depth. Both exports reproduced
the same arrays, decisions, row counts and numerical results.

On main the seed comparison still required two training arms. In a
separate checkout of [the single-arm reader](https://github.com/MrScripty/Tuldok/pull/720)
at 78df87cc both exports matched the independent replay on all eight
contrasts, 192 fit changes, signs and omission bounds within 1e-12.
The explicit input checks succeeded. As [documented](../../contracts/project-folder.md),
`fit_lineage_verified` remained false. Matching saved inputs does
not prove independence. The study and tests run independently of
that reader.

All 73 steering tests passed on this branch. The retained backup
verified 968 products. The Map now has 346 entries. Steering margin
follows Steering packing. Its 24 score runs refer to Steering depth
models. The first check assumed every previous entry would be
identical and failed. The new export also indexes the 24 reused
recipes at their original revision. Removing just that extra
inventory and its run graph from a copy recovered all 345 previous
entries exactly. The installed refresh on a copy preserved both Map
files. Loopback Chromium with GPU and browser sandbox disabled
checked parent and child links, all score-to-fit paths, recipe links,
reload and logout at widths 390 and 1440. Human usability remains open.

The private archive steering-margin-2027-01-01 under Tuldok Research
retains the original and updated plans, logs and verifiers. The local
Steering margin folder includes both score exports, input pins,
paired reports, the project bundle and full backup. Running the
verification and loss analysis again from that folder reproduced
the recorded reports byte for byte.
