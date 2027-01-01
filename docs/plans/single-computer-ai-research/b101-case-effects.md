# B101 · Which matched cases lost the benefit of a policy?

## Protocol

[Steering shift](f27-steering-shift.md) compared ordinary trips with
faster versions of the same starts. At 595e15ae the paired prefix
reader returns the change in improvement by fit and the original
condition's worst cases. It cannot tell whether those starts also
lost the most benefit under the intervention. Reproduce that gap
before changing the reader.

For each group on a matched case, sum the four signed readings before
averaging. Positive always means more improvement on the second
condition. Keep both policy benefits for inspection. Rank cases by
mean decline over fits, with lexicographic ties. Keep cases equally
weighted regardless of group size. Follow the first pair's largest
declines across all pairs separately from its original losses. Preserve
ordinary results, the existing paired summaries and all budgets.
One pass over results. No new commands, flags or significance tests.

Check the CLI and Python on both saved copies of Steering shift
(near to reverse, unrestricted and matched) and
[Steering priority](https://github.com/MrScripty/Tuldok/pull/745)
(order to close, near and reverse). Compare the top five, all
mean-loss counts, signs and followed vectors to independent raw
episode arrays, then compare both copies. Reuse all 24 fits. Require
exact IDs and counts and agreement to 1e-12 cost units. Check the
original summaries against the previous implementation. Report
overlap of original and new top fives without assuming either ranking
predicts the other. These are retrospective validation diagnostics.

Use the retained CPU Python, four logical CPUs and 4 GiB without swap,
with CUDA hidden. Record elapsed time and peak process memory for
context. No performance claim.
