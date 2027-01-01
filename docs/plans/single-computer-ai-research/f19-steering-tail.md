# F19 · Was the steering loss already unavoidable after two commands?

## Protocol before calculating any best endings

Use the two verified [F18 exports](https://github.com/MrScripty/Tuldok/pull/707)
of steering-lookahead at db771a97. Keep both arms and all 32 fits per
arm. Use all four panels of 512 original starts. Reflections are checks.
These are the same fits and starts used to diagnose the failures.
This analysis cannot establish generalization to new starts or fits.

At each first extra offer compare the intact and cheap trajectories
through the offered command and its successor, if any. The two-step
rule follows one of those paths for the whole trip. After the two
commands, give each state its own best ending. Enumerate all legal
sequences of negative thrust, coast and positive thrust, up to eight
commands. Include the effort cost. This intervention replaces all
further policy decisions, including any unused veto.

For each contrast subtract costs of the two-step rule from those of
the comparator. Separate actual savings into

1. immediate savings over the two commands,
2. the difference in the lowest achievable remaining costs,
3. the difference in excess cost of each recorded ending over its minimum.

Each of the first two terms can have either sign. Their sum measures
the advantage if both endings are optimal. The last term depends on
how the controllers respond to their respective states. A sign change
after replacing both endings shows that the early difference alone
does not explain which policy won. This does not assign blame to a
particular neuron or imply that a learned policy can reach the optimum.

For the selected countdown losses against cheap on fits 202 and 228,
and against intact on 208, 214 and 224, report how many lost starts
remain losses and whether each fit still loses on average. Reconcile
the 618 losses identified by [A73](https://github.com/MrScripty/Tuldok/pull/710).
Across both arms give all fit means, counts of signs and ranges after
omitting each fit once. Treat absolute margins up to 1e-8 as unresolved
in the simulation. Keep original win counts from stored scores.

Also test a decision rule. Use the cheaper of the two prefixes plus
their respective minimum remaining costs, retain intact on ties, then
let the actual controller finish. Prefer this rule for follow-up only
if it beats two-step on average across countdown fits, the advantage
survives every single fit omission, fewer than three fits lose against
intact and no new fit loses. Give both arms and all four panel effects.
Never choose a prefix using the observed later commands or final scores.

Use float64 for the simulator. Require original savings within 1e-5 of
the float32-derived scores. Check minimum costs against direct simulation
of all endings on a sample at each length within 1e-12. Require no
recorded ending cheaper by more than 1e-12. Require exact rank and count
agreement across exports, separate producer IDs and matching numerical
results. Verify the pinned inputs before and after. Run on CPU with CUDA
hidden, a single numerical thread, at most four cores and 4 GiB without
swap. Retain the analysis on a child of the original project and link
to the existing evaluation in the Map. No new model or run is required.
