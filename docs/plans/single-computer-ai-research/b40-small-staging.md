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

## Results

The repeated test cleared the 5% limit on both affinities. On two CPUs
the middle block took about 70 microseconds less with the candidate.
Even identical code exceeded the limit in ten of thirty two-CPU blocks.
No block in any group reached the original 30.5% increase. The cause
of that earlier observation remains unknown.

| CPUs | Comparison | Median ratio | Central interval | Median change, µs | Above 1.05 |
| --- | --- | ---: | --- | ---: | ---: |
| 6, 8 | Same reader | 1.009 | 0.983–1.053 | +8.9 | 10/30 |
| 6, 8 | Candidate | 0.935 | 0.903–0.991 | −69.9 | 3/30 |
| 8 | Same reader | 0.997 | 0.972–1.035 | −4.2 | 4/30 |
| 8 | Candidate | 0.930 | 0.905–0.947 | −73.2 | 2/30 |

Ratios below one mean shorter staging times. Each entry in the next
table is a median of block ratios. The last two columns use only the
three pairs of the corresponding order in each block.

| CPUs | Comparison | Rounds 1–15 | Rounds 16–30 | Before first | After first |
| --- | --- | ---: | ---: | ---: | ---: |
| 6, 8 | Same reader | 0.984 | 1.024 | 1.040 | 0.999 |
| 6, 8 | Candidate | 0.929 | 0.940 | 0.948 | 0.921 |
| 8 | Same reader | 0.992 | 1.020 | 0.959 | 0.970 |
| 8 | Candidate | 0.932 | 0.911 | 0.926 | 0.947 |

The 1,440 timing observations cover one warm source file on one host.
Both control intervals include one. Uncertainty intervals describe
repeatability within this run under the assumptions above. They do
not bound results on other machines. In particular this cannot
demonstrate faster time to a new training update. The B39 miss still
belongs in the original record.

[All wall times and block summaries](b40-small-staging.json) are in
seconds in execution order AB, BA, AB, BA, AB, BA, with A the original
and B the candidate or identical control. An independent NumPy check
grouped the uncompressed worker log by engine and pair, matched every
reported number and confirmed 0.957226 central coverage from a binomial
sum. The private staging-variance-2026-12-29 archive retains that check,
all process readings including CPU and RSS, and test output.

## Reproduction

Use the trusted original and candidate source directories as BEFORE
and AFTER. Only tuldok_log/checkpoints.py changed in the logging
package. The JSON header records both exact module digests, affinity,
worker digest and payload step. The original reader is also in
2af91492. The candidate is the integration of the B39 changes with
that reader. PLUME points to the run output containing checkpoints-v1.
Choose an empty scratch directory and new output files outside Git.

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
  taskset -c 6,8 python -m scripts.benchmark_staging_variance \
    "$BEFORE" "$AFTER" "$PLUME" "$SCRATCH" "$OUT/blocks.jsonl" --step 600
python -m scripts.report_staging_variance "$OUT/blocks.jsonl" "$OUT/report.json"
PYTHONPATH=.:tests python -m unittest -v test_staging_variance \
  test_tuldok_checkpoints test_tuldok_decoder_benchmark
```

All 58 tests and Ruff passed. The reporting tests use a known change
in each execution order and reject incomplete or reordered records.
