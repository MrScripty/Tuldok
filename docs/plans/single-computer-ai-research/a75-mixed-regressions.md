# A75 · Find losses hidden by the average across seeds

On the retained Steering cohort validation runs, the mean ranking
identified 86 starts that cost more when interleaved. Direct reading
of the 24 matched evaluations showed 90 that cost more at least once.
Four improved on average despite a loss on an individual controller.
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
