# A81 · How often did it improve, and by how much?

## Before changing the report

At 411b3ae5 the single-arm before/after report ranks cases by the
average over fits and counts fits by their average over cases. A
researcher cannot read how often each fit improved without going
back to the case data. Steering choice needed a separate script
to find the six controllers where frequency and cost favor
opposite rules.

Return strict improved, worsened and tied case counts per fitted
seed, with gain and loss sizes over the corresponding seed and
case pairs. Orient both metric directions consistently and give
each case one vote after averaging the paired groups. Keep ties
visible and exclude them from conditional means. Do not treat
case counts as independent measurements. Preserve existing
outputs and bounds. Require CLI and Python parity, no new flag,
file read or verification pass and bounded extra memory.

Check both copies each of Steering gate and Steering choice
against raw readings, including the old and fresh average win
and loss sizes, all per-fit counts and the six disagreements.
Check the candidate against a verified read plus independent
counting on ungrouped raw scores using the original revision.
Warm both paths then use six alternating pairs, reversing the
starting order on replay. Measure elapsed and process CPU
nanoseconds and encoded response sizes. Require at least 10%
lower median elapsed time on both copies for any speed claim
on a project. This compares local workflows on a shared CPU.

## Results

The [within-arm report](../../contracts/script-v1.md#compare-policies-within-the-same-fits)
at 3350d58b adds `case_counts` to each change. A later edit at
9b3d248a moved the display helper. For a checked copy try

```sh
tu compare-saved-seeds "$project" "$scores" choice --arms signal clock \
  --metrics near reverse --paired-change within-arm --expect-inventory "$pin"
```

The candidate improved more often on 14 of 24 controllers on both
[Steering gate](https://github.com/MrScripty/Tuldok/pull/734) and
[Steering choice](https://github.com/MrScripty/Tuldok/pull/739).
On the fresh starts it improved mean cost for eight. Seeds 304, 305,
309, 317, 321 and 323 improved more often and still had worse mean
costs. The report matched all 24 counts per export and both average
magnitudes from the separate raw-score calculation. Seven seeds had
opposite directions on the earlier starts. Both CLI formats agreed
with Python on all four exports.

### Time to the same answer

[Measurements](a81-times.jsonl) give elapsed and process CPU
nanoseconds with the warm-up first. These are median elapsed
milliseconds over six measured pairs per export.

| Export | Earlier read and script | Combined read | Reduction |
| --- | ---: | ---: | ---: |
| Gate | 2,291 | 1,944 | 15.2% |
| Gate replay | 2,097 | 1,784 | 14.9% |
| Choice | 1,488 | 1,245 | 16.3% |
| Choice replay | 1,510 | 1,244 | 17.6% |

Both cleared the target for this task. The earlier workflow performed
one pinned read then reopened 24 JSON files from stable archives.
The combined one captured each score tree once. Both encoded the
same answer byte for byte. Removing `case_counts` reproduced the
prior API response. The extra data cost 1,148 bytes on Gate and
1,146 on Choice. Counts require a few passes over the existing
case differences and one small record per seed. These timings
do not establish faster mean-only reads or a lead over a framework.

Run [the driver](a81_replay.py) with this checkout on PYTHONPATH
and arguments for a 411b3ae5 checkout, the gate archive and the
choice archive. Each archive has study and replay directories
containing workspace/project and scores. The driver embeds their
trusted inventory pins. Python 3.12 ran with CUDA hidden, four
logical CPUs, one math thread, a 4 GiB limit and no swap. Both
process file caches were cleared per read. The filesystem cache
was warm and other work shared the machine.

### Verification

The focused tests initially failed on the missing counts. The
comparison suite passed 136 tests on isolated PostgreSQL 16.
An isolated integration at 4a5f6606 combined this change with the
pending case, sensitivity, verification and panel readers. On both
Choice exports the seven contrasts retained all 168 per-seed
effects, followed the same two cases and returned omission bounds,
case counts and cross-seed disagreement. In the near to reverse
comparison, 154 starts had losses on some fits without an average
regression. This asks the complementary question of how one case
varies across fits. The private steering-choice-2027-01-01 archive
retains the integration bundle, reports and checks under counts.

The counting helper also matched direct sign counts and arithmetic
means on synthetic differences for 5 × 100,000, 64 × 7,812 and
64 × 1 seed and case combinations, in both metric directions.
Peak additional allocation traced by Python inside the helper
was 18,964 bytes across these checks. This excludes the existing
difference arrays, export reader and interpreter. The private
archive includes the deterministic probe in counts/scale.py.

The isolated integration suite passed 303 tests across 13 modules on
four disposable PostgreSQL databases. No training or GPU work ran.
