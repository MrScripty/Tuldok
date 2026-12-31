# F6 · Does a steering policy use time to choose a better action?

## Protocol before evaluation

Recover both F5 backups at model-families revision `afb5edc3` in
separate storage and PostgreSQL databases. Keep all 128 fits and
their run IDs within each copy. Only the evaluation should build.
Use CPU PyTorch 2.14, one thread per worker, three workers per copy,
4 GiB per build, no swap and 300 seconds per evaluation. Reproduce
the handovers after ten fixed decisions from F5's 512 starts (81629).
This diagnostic reuses observed cases and crossed training settings.
It has no independent new training replicates or population test.

At the same handover state, vary the remaining horizon over 1, 4,
7 and 10. For each first action compute the immediate cost plus
minimum possible discrete tail cost with the pilot planner in
float64. Subtract the best of the three values. Call this the
first action regret. Compare the policy's greedy choice with the
correct time against its choice with the time for 11 minus the
true horizon. This reversal preserves the set of displayed times.
Keep the physical dynamics and scoring horizon fixed.

Primary contrast is mean reversed minus correct first action regret
on the clock policies, equally weighting horizons, states and fits.
Report the fraction of changed actions and both regret directions.
Break out states where the best action sets at paired horizons are
disjoint (ties within 1e-10). The constant-input policies must be
invariant. Compare against exhaustive enumeration on all handovers.

Also replay all ten decisions with correct, reversed and fixed
(mean of the last ten) time. Decompose clock minus constant late
cost into clock minus fixed and fixed minus constant. Count changes
of the winner and compare the correct and reversed trajectories.
Require lower mean regret and lower mean rollout cost with correct
time versus reversal before claiming a benefit of correct order on
this grid. A frozen input can be off distribution. These interventions
cannot isolate the effect of a particular training update.

Require exact F5 late actions and scores, complete fit reuse and
exact reproduction of arrays and scores across the two copies.
Check costs independently to 1e-5 and regret to 1e-10. Link the
retained child study and its actual inputs on the research Map.
