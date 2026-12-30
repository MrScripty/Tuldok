# B40 · Does a small checkpoint really take longer to stage?

## Protocol before new observations

The B39 worker trial saw 1.139 ms versus 0.873 ms for a 54,037 byte
plume save on two CPUs. The one CPU and shared-process checks favored
the change. Test whether the slowdown persists across time blocks,
and how often the same threshold flags identical code. Keep the
original miss regardless of this result.

Use the unchanged B16 worker at 09bf16ae, the original plume output
at step 600, and the readers at 596b436f and b85a2263. They differ
only in staging within tuldok_log. The latter includes both the early
destination check and single manifest encoding. Use Python 3.12.3,
one math thread, CUDA hidden, fresh destinations on the same ext4
disk and a 4 GiB ceiling without swap. Use CPUs 6 and 8 as the primary
affinity and CPU 8 as a fallback check.

Run 30 rounds, each with all four combinations of affinity and
comparison. Use seeded shuffled orders with each combination first
equally often within each affinity. In the control compare the original
reader with itself. In each block run the same six alternating pairs
of fresh processes as B39. Verify equal input, distinct files, receipt
and full digests. Require identical code hashes within a condition.
Keep every observation. No timing-based exclusions or early stopping.

Use each block's ratio of median staging seconds, after over before.
Report the median ratio and its tenth and twenty-first order statistics
over 30 blocks. This central sign interval has 95.7% coverage for an
independent continuous sample with a common median. Consecutive blocks
on a shared machine can be correlated. Report first and last halves,
order-specific medians, absolute time differences and the number of
blocks above 1.05, including the identical-code control.

Call the original slowdown reproducible in this configuration only
if the lower bound exceeds 1.05. Require the upper bound at or below
1.05 for the follow-up to clear the limit. Otherwise leave it open.
If the control interval excludes 1, investigate measurement bias
before interpreting the change. A speed difference cannot identify
which of the two code changes caused it. No end-to-end claim.
