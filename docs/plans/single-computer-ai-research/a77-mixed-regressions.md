# A77 · Find losses hidden by the average across seeds

On the retained Steering cohort validation runs, the mean ranking
identified 86 starts that cost more when interleaved. Direct reading
of the 24 matched evaluations showed 90 that cost more at least once.
Four tied or improved on average despite a loss on one controller.
A case limit of 200 still cannot show those losses in the mean ranking.

## Before implementation

Keep the ranking, ordering and limit intact. Count cases with any
strict loss, with both a win and a loss, and with a loss despite a
tied or improved mean. Return the strongest individual loss in this
last set with the case ID, mean and signed deltas in run order. Break
equal losses by case ID. Keep exact ties distinct from improvements.
Show the relevant seed in text output. These counts are descriptive.
Keep the current data, authorization and work limits and avoid a new
tool or an additional request.

Test both directions, ties, one seed, grouped repeats, limits, case
selection, matrix and multi-metric reports. On both retained exports,
check the counts and example against direct reading with the proposed
single-arm reader applied separately. Check the ordinary multi-arm
reader against existing reference studies. Excluding the additional
fields, require identical reports. Compare the cost of calculating
the summary on fixed 24 by 2,048 inputs and larger panels. Keep the
additional evidence bounded to one case per comparison.

## Observations

The initial steering check counted four starts outside the mean loss
ranking. A direct inspection corrected the initial description.
Two improved on average and two tied. For start p720304-482 the
interleaved layout cost 0.001985625 more for controller 303 and
exactly that much less for controller 311. The other 22 tied.
This was the largest loss hidden by the mean in that contrast.

The two regression tests failed on missing evidence before the
change. All 273 saved comparison, matrix and snapshot tests passed
afterward. A separate enumeration checked 3,120 panels with one
through four seeds, both directions and two display limits.

At 4a06abce the three validation matrices agreed with direct B42
reading. Removing just the added field restored the exact reports
from 5dbe8a2f. Counts below are cases, never independent fits.

| Validation panel | Cases | Worse on any seed | Both gains and losses | Worse but absent from mean losses |
| --- | ---: | ---: | ---: | ---: |
| Byte decoder | 32 | 26 | 24 | 12 |
| Character flow | 10 | 10 | 4 | 0 |
| Plume world | 12 | 0 | 0 | 0 |
| Steering, contiguous to interleaved | 2,048 | 90 | 4 | 4 |

The steering row uses a separate local merge at 2d7e96de with the
single-arm reader from 0bf00e1b. It requires both changes. Both
[Steering cohort](https://github.com/MrScripty/Tuldok/pull/730)
exports matched direct reading for all nine contrasts, including
each example, direction, mean and per-seed delta. Removing the new
field from each ranking reproduced all four original JSON reports.
The single-arm check covers JSON. That branch has its own text
renderer. The ordinary matrix and arm comparisons print the example
directly when there is a hidden loss.

## Cost of the extra evidence

[The driver](a77_rank.py) alternates order over 20 pairs after
checking each prior ranking. It measures only the ranking function,
using calling-thread CPU time on logical CPU 6, Python 3.12.3 and the
Core Ultra 9 275HX. Inputs are synthetic. The sparse input draws from
22 ties, one win and one loss. Balanced draws wins and losses equally.
The final input has only wins and ties on the lower-is-better metric.
All three inputs keep the old mean rankings.

| Seeds × cases | Sparse ms | Balanced ms | Wins and ties ms |
| --- | ---: | ---: | ---: |
| 24 × 2,048 | 3.78 → 3.90 | 4.72 → 5.50 | 1.70 → 2.84 |
| 24 × 8,192 | 14.47 → 15.08 | 17.90 → 20.31 | 6.34 → 10.49 |
| 2 × 100,000 | 33.12 → 40.88 | 65.66 → 80.50 | 25.48 → 38.00 |

The old reader could skip counting signs on every case with no mean
loss. The new reader checks those cases too. Median ranking time rose
by up to 14.85 ms on these panels. Keep the extra check for the
otherwise invisible losses. These timings exclude reading, provenance
and rendering. The largest shapes exercise the function separately
from limits on reading both arms in one request.

With a trusted checkout of 5dbe8a2f in prior, repeat from this checkout.

```sh
p=docs/plans/single-computer-ai-research
PYTHONPATH=. CUDA_VISIBLE_DEVICES='' taskset -c 6 python "$p/a77_rank.py" "$prior"
```

The [observations](a77-times.jsonl) retain each ordered pair of
durations as prior and current nanoseconds. The private archive
mixed-regressions-2027-01-01 retains the original protocol, independent
checks, integration history and test logs.
