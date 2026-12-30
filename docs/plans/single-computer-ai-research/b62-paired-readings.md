# B62 · Which condition changes the winner on one case?

## Decision before implementation

At 08999d2b the offline two-by-two report compares the arms across
seeds and counts cases with a reversal. It does not identify the
two exceptional ordinary families observed in [W70](https://github.com/MrScripty/Tuldok/pull/615)
or show which arm, method and command produced a particular difference.

Support a list of case IDs or the complete case table in the CLI and
Python. Retain paired seed order, individual arm scores, pooled and
split differences, run IDs, metric direction and all verification
limits. Never restrict validation or recalculate the full report on
just the requested cases. Keep old reports identical by default.
Check missing and repeated IDs, reversed labels, shuffled rows,
within-pair cancellation and an invalid unselected case. Make the
operation discoverable from the offline evidence capabilities.

Use trusted copies of W19 and its replay. Check both test widths,
all 64 families and all 12 paired seeds against an independent reader.
Retain strict ties. For the two families with zero ordinary reversals
in W70, distinguish a failure to win learned magnitude from a failure
to lose the derived comparison. Count all 924 subsets by command and
after pooling, keeping a pair together. Compare with the 39 always
reversing families. These are exploratory cases selected on the same
panel. A command contrast can localize a discrepancy. It cannot show
why a particular training run learned it. No training or network access.
Use isolated CPU clients with two threads and a 4 GiB memory limit.
