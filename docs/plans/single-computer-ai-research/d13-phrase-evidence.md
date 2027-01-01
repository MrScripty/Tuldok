# D13 · How much of a flagged validation case appeared in training?

## Protocol before implementation

[D11](plan.md#d11-verification) found two validation cases with shared
five-word phrases and sixteen with three-word phrases. At 071d3992
the audit identifies a training record for each example. Locating
the match or distinguishing a short phrase from a near copy requires
another search. [D12](plan.md#d12-verification) treated flags as
binary. Keep both studies and the original validation panel fixed.

Reconstruct the D11 manifest from R14's packed train and validation
artifacts. Require the recorded input and product digests. Do not
open test cases for scoring. Count each normalized benchmark word
covered by any matching window once, even for overlaps, repeated
training occurrences and matches to multiple records. Keep passages
separate. Report the denominator including short passages. Locate
one matching window per displayed phrase hit in both passages without
emitting text. Keep the existing first lexical training ID. Break
ties by earliest benchmark window then earliest training occurrence,
inline before file. Use zero-based normalized word indices.

On one CPU with CUDA hidden and 4 GiB without swap, check both D11
widths against an independent literal tuple search and sets of word
positions. Require exact agreement for every case and total, unchanged
default reports and the same totals with one displayed example.
Exercise held-out filters, multiple passages, Unicode normalization,
chunk boundaries, repeated occurrences, empty matches, CLI and API
parity and damaged inputs. Compare median elapsed time with the
previous reader using a warmup and all six orders of previous,
current default and detailed reads. Flag a default regression over
10% or a detailed overhead over 25% relative to the original. Retain
all timings. Repeated warm reads do not establish a researcher speed
advantage. No change to the meaning of a match or independence.
