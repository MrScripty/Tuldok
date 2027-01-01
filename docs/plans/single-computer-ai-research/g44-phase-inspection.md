# G44 · Count live tensors behind short-lived mapping entries

## Reproduction and gates before implementation

[Continuous sampling](g40-qualified-meter.md) missed the paired
2 ms target on CUDA. Recheck the CPU decoder first. At 9b3439de
the fixed four-snapshot reader took 6.04 ms by median under load.
Profiling 50 reports found 132,000 tensor visits and 52,800 mapping
instance checks for 26,400 nested optimizer dictionaries. Profiles
include instrumentation overhead.

The traversal retains integer container IDs to avoid cycles. A mapping
can return a fresh dictionary each time it exposes an existing tensor.
Python may recycle an ID before the end of the walk. A CPU mapping
over 6, 64 and 256 disjoint live uint8 tensors of lengths 1 through N
reported seven bytes each time, with no skipped tensors. The independent
totals are 21, 2,080 and 32,896 bytes. Fix this silent undercount before
pursuing faster sampling.

Use the existing meter API and preserve attribution, traversal bounds,
cycle handling, optional categories and report format. Check inputs,
optimizer state, aliases, repeated samples and reference lifetime.
Exercise the case on CPU without relying on a specific reused ID.
Require exact counts and no retained containers between samples. Measure
the memory tradeoff for many distinct containers. Verify the full memory
suite including real managed trials in isolated CPU storage.

Use the [G40](g40-qualified-meter.md) reduced CPU settings and packed
input after checking the archive. Run current main's decoder code,
Python 3.12 and CPU PyTorch, CPU 6, one numerical thread, 5 GiB host
memory, no swap and CUDA hidden. Compare with the reader at 9b3439de
using [G31](g31_reader.py), three fresh processes, ten warmups and 100
alternating pairs each. Require identical ordinary reports. Investigate
a median slowdown above 5% in any process. Also run the four-phase
training probe with continuous logging in old, new, new, old order,
then both implementations at every fifth step. Use the original checks
for state and timing and retain all results. These are CPU checks.
The CUDA target requires separate candidate measurements.

## Follow-up after the first reader comparison

The first two ratios of medians were 0.9434 and 0.9432, and the
third was 1.0554. In that third process the new reader was quicker
in 83 of 100 matched pairs. Median paired ratios were 0.944 in
both orders. Preserve the original flag. To check the discrepancy,
record both elapsed and calling-thread CPU time over another three
fresh processes. Compare two separately loaded original readers as
a timing control alongside the proposed reader. Rotate all six
orders 20 times after two warmup rotations. Report both the ratio
of medians and the median paired ratio for each clock against both
originals. Verify all reports. Investigate further if the candidate
is over 5% slower on median paired CPU time in any process.
