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

## Results on 1 January 2027

**Do not adopt the minimum-cost choice rule.** See the
[worked examples and five loss counts](../../../examples/model-families/tail/README.md)
and [numerical report](f19-results.json). Of the 618 selected losses,
452 remained losses with each ending independently optimized. The
other 166 changed sign. None fell inside the near-zero band. On 202
and 224 the average loss became a gain. On 228 most losses persisted
but most of the mean deficit disappeared.

The table uses millionths of ten-step cost per start. Positive means
the two-step rule saved more. Each column first averages the 2,048
starts within a fit, then weights all 32 fits in that arm equally.

| Training and comparator | First two | Best remaining | Excess cost difference | Actual gain |
| --- | ---: | ---: | ---: | ---: |
| Countdown vs one step | +118.5 | −29.2 | +11.5 | +100.7 |
| Countdown vs original | +1,033.4 | −191.1 | +150.2 | +992.5 |
| Constant vs one step | +122.5 | −17.7 | −14.8 | +89.9 |
| Constant vs original | +1,335.4 | −232.3 | +395.4 | +1,498.5 |

The decision using minimum remaining costs instead of two-step
predictions changed 6,315 countdown choices. It beat the two-step rule
on 16 fits, tied on three and lost on 13. The averages by panel were
−39.9, −22.2, −37.7 and −14.8. Dropping one fit at a time gave a
range of −43.4 to −11.7. Only fit 224 remained below the original
veto. The loss count passed, but the mean and omission tests failed.

For constant-clock training the corresponding panel changes were
−103.6, −81.0, −106.1 and −87.0. Across fits the counts were 17 wins,
two ties and 13 losses. Omitting one fit gave −112.8 to −79.5.
Fit 216 newly lost against the original veto.

After observing the lower averages we measured the apparent benefit
under perfect endings and the excess cost once learned control resumed.
For countdown the ideal saving of 118.2 was outweighed by 146.9 extra
cost above the minima. For constant training the corresponding values
were 178.2 and 272.6. This accounting uses the same simulated starts.
A useful follow-up would estimate how well a particular controller
can finish from the proposed state and test that estimate on fresh fits.

## Verification and retention

Protocol 27155d20 preceded scoring. At ff566f75 the solver separates
free drift from each legal sequence's response from rest and includes
their quadratic cross term. Independent enumeration on five states at
each length from zero through eight agreed within 1e-12. The observed
endings passed the lower-bound check, the original scores passed the
1e-5 check and the two reports matched across 256 distinct producer
IDs. All 49 steering tests passed. No new trainer or evaluator ran.

The two analysis replays used Python 3.12 and NumPy with the pinned
F18 products. Both desktop replays also matched byte for byte. The
separate model-families commit f5b50ce0 adds the analysis and a note
to db771a97. The lookahead plan kept 65 built items and zero requested
builds. A new verified backup retained all 896 products.

The local collection now links **Steering tail** to **Steering
lookahead**. It keeps score provenance on the actual evaluation.
All 342 existing entries were unchanged. The installed refresh on
a copy preserved both Map files. An isolated Chromium check on loopback
with GPU and browser sandbox disabled traversed both directions and
checked all 64 original evaluation-to-fit links at 390 and 1440 pixels,
then checked reload and logout. These checks do not measure human
usability. The private archive is steering-tail-2027-01-01.
