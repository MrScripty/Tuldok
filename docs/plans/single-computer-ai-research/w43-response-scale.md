# W43 follow-up · Is the whole-field response too small or misdirected?

The direct minus JEPA excess center movement was 0.235 cells in
six pairs and 0.048 cells in twelve pairs at full steering on the
114 selected families. The second interval crossed zero. In contrast
the all-family mean gains along the true pixel response were 0.865
versus 0.624 and 0.809 versus 0.636 respectively. Follow up on the
same panel. This is exploratory and uses the answers.

Use half the true difference of the branches as the target vector
and half the predicted difference as the estimated vector. Decompose
the recorded gain into the predicted to true length ratio r times
the cosine c between the two vectors. The existing step already
captures gain and normalized response error. Reconstruct r and c
using those records and the true response energy without executing
another network. Never divide by a vanishing response at zero
steering. At any nonzero strength refuse missing or undefined values.

Ask how the errors would change if an oracle forced the length
of each predicted response to the actual length, retaining its
pattern and both forecasts' midpoint. Its new gain is c. Its response
error is twice one minus c times the normalized true response energy.
Check whether a length adjustment reduces the JEPA excess error over
direct and whether a residual excess persists. Require positive
paired lower endpoints for each claim in both cohorts, including
positive initial excess. Test whether the direct length ratio and
cosine exceed JEPA's separately. Report arm improvements because
matching length can increase errors when patterns differ.

Use full steering and all 128 families as the primary diagnostic,
the three weaker nonzero strengths as descriptive checks. Follow the
W43 conventions for seeds and intervals. Check against direct vector
arithmetic from each reconstructed network to 1e-8. Require both
retained steps to keep their original IDs, independently replay the
diagnostic and retain all results. Limit each CPU analysis to one
thread, 0.1 wall hours and 0.1 GB of output. This distinguishes two
properties of response vectors. It cannot identify why training
produced them or establish a deployable correction.

## Additional analysis after matching true length increased error

In both cohorts the mean response error increased in both models.
For each observation ask what the best nonnegative scalar on the
predicted difference can recover with knowledge of the truth. This
is a per-case upper bound on gains from rescaling, separate from the
planned intervention. Use the exact least-squares solution on each
predicted direction, holding the midpoint fixed. Check the remaining
error against the angular residual formula. Report the irreducible
gap under this restriction and the part removed, in both cohorts.
A larger residual alone does not locate a cause during training.
