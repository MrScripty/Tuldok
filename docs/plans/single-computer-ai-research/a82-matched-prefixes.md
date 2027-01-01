# A82 · Did the same policy improve more on matched starts?

## Before implementation

At f1763479 answering this question for [Steering shift](https://github.com/MrScripty/Tuldok/pull/741)
requires two pinned within-arm reads, a manual match of case suffixes
and group labels and arithmetic outside the reader. The two filters
alone do not prove one-to-one correspondence. Add a paired prefix
to the same within-arm comparison. Preserve other requests.

Pair literal disjoint prefixes with the same expected case count,
nonempty identical suffixes and exact group labels. Charge the full
declared panel before selection. Compute differences in improvement
at matched reading level before averaging groups within a case,
cases within a fit and fits equally. Report both effects, their
difference and which seeds changed winner. Keep primary ranking
and case selection scoped to the original prefix. No independence
or statistical test follows from this matching.

Check lower and higher metrics, ties, unequal group sizes, large
offsets, multiple contrasts, malformed selection, unmatched keys,
changed history, full reading limits and CLI and Python discovery.
Require one capture per evaluation. Check both shift exports and
each controller against the original raw paired trajectories. Run
the original two verified filtered reads plus a numerical join
on stable copies as a timing control. Exclude interpreter startup
and imports, include encoding common results and clear process
file caches. Warm both paths then alternate their order for six
pairs per export and reverse the starting method on replay.
Record elapsed and process CPU time. Require a 10% reduction in
median elapsed time on each export for a speed claim. Use CPU only.
