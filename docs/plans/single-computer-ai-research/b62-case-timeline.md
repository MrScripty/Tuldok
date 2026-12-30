# B62 · When did the largest final regressions appear?

## Protocol before implementation

The JEPA steering project records two futures at eight training
updates. At bf8f16d8 the saved case reader ranks 1,024 rows together
or 512 after averaging futures. Even its maximum 200 rows cannot
guarantee the history of the largest final declines. Check how many
of the five worst final cases are complete at that limit.

Allow the researcher to provide an ordered group field and all its
levels. Use the last requested level to rank before applying the
display limit. Return the paired scores and candidate minus baseline
changes at every level for those same cases. Show how many pairs
decline, improve or tie at each level and how many decline at the
end and at every observation from a given level onward. Preserve
every other group, or optionally average a second named axis before
ranking. Require numeric measurements, declared case counts, identical
case and group panels and full level coverage. Preserve the old reports
without this option. Verify both evaluation trees, historical definitions
and stable run IDs. Fail without partial output on damaged data.
Do not infer independence, causality or checkpoint continuation.

Use the pilot and the full steering timeline from local exports.
Choose jepa-s307-t311 versus jepa-s307-t307 for the pilot and
jepa-s97-t71 versus jepa-s97-t97 for the full study. Check field
and edge errors from forecast and pooled probes, both futures
separately and averaged. Require exact counts, identities, values
and ordering against direct Python. Use the original and replay
exports to check that results survive fresh storage. No training.

Time a single Python API request for all four outcomes versus four
separate requests and a direct Python reader. Give the direct control
the result path, declared levels and metric directions, and verify
both evaluation trees and inventory before and after selection. Use
the same digest function, without Git and schema checks for the direct
control. Compare identical extracted answers. Include locating,
checking, ranking and encoding. Use one warmup then all six orders
twice per panel. Clear the file digest cache before each call. Keep
OS caches warm. Linux, one CPU, one math thread, CUDA hidden, 5 GiB
RAM, no swap. Record medians and require a reduction of at least 10%
against separate calls and separately against direct Python. Report
misses. These repeated reads do not measure researcher time.

## Follow-up before optimization

At 9b196edf a batch of four full-study metrics took 52.7 ms with
separate futures and 80.4 ms with means. The direct reader took
16.5 and 16.3 ms. Profile before changing the average calculation.
If the general mean dominates the extra time, specialize two finite
binary64 observations. Preserve the existing exact mean for every
larger group and for sums outside the finite range. Test cancellation,
extreme magnitudes, subnormals and random pairs against statistics.mean.
Require identical answers including ties, and 10% lower median time for
the full mean query compared with the old reader interleaved on the
same CPU. Repeat all B62 comparisons on the final version. Keep both
sets of timings even if the follow-up misses.

## Exploratory check after observing student 97 and teacher 71

In that selected full-teacher fit, 125 density observations and
41 edge observations regressed from update 128 through the end.
Check how often this ordering holds on the entire existing grid.
Compare each of 30 mismatches with its matched teacher in each
view. Keep the future labels, count persistent regressions at 128
and report ties and reversals. Check both forecast metrics at every
level against direct comparisons of the stored NumPy arrays. Use
the original export only. The two outcomes have different scales.
A count compares signs, without measuring size or isolating the
steering component. The same six students, matched controls,
training windows and scenes recur. No additional fits or claim of
independent evidence.

## Results on 30 December 2026

The old reader at its 200-row limit returned three of eight updates
for each of the five largest final sharp density declines in the
selected full study comparison. After averaging futures, the five
histories included four, four, five, four and five updates. The
[new report](../../contracts/project-folder.md#trace-final-regressions-through-earlier-observations)
returned all eight for every case. The largest decline on the
turning future of scene 5000061 at update 687 was +0.343729 in
relative error. That same future had improved by 0.024619 at update 8.

### What changes across teacher initializations?

For each student compare a mismatched initial teacher to that
student's matched control. Count the scene and future combinations
with higher sharp forecast error at **all of 128, 256, 512 and 687**.
There are 64 scenes and two futures, giving 128 observations per fit.

| Teacher | Density count, median (range) | Edge count, median (range) | More density declines | Ties |
| --- | ---: | ---: | ---: | ---: |
| Full | 96 (49–128) | 51 (20–101) | 28 of 30 | 0 |
| Center only | 110 (13–126) | 50.5 (12–87) | 26 of 30 | 0 |

The [six exceptions](b62-persistence.csv) include students 83 and
127 with the full teacher. All four center exceptions involved
student 127. The 127 student with teacher 83 reversed the ordering
in both views. In a further sensitivity check, removing each seed
from both roles left 18–20 of 20 comparisons in the same direction
for the full view and 16–20 for center. Shared controls, scenes and
training inputs prevent interpreting these counts as independent
replicates. They describe the frequency of sustained declines in
raw forecast accuracy. The earlier steering analysis measured how
much separate forecasts helped relative to a pooled control.

[Array checks](b62_grid.py) agreed on all 60 comparisons. They
checked final order, candidate and baseline values, signed changes
and persistence counts on 122,880 paired observations. For the
selected student 97 and teacher 71 comparison, the independent JSON
reader and Tuldok agreed for four metrics and both averaging options,
including the pilot with its own seeds. Original and replay exports
matched on every full-study row for this selection.

### Diagnostic cost

Median milliseconds for four outcomes with limit five on CPU 4.
A batch improved on separate calls for every panel. Direct Python
won every median. The control knew the file layout and directions
in advance. It checked both trees and the inventory, skipping the
historical Git, schema and coverage checks made by Tuldok.

| Panel | Futures | Separate | Batch | Direct |
| --- | --- | ---: | ---: | ---: |
| Pilot | Separate | 46.74 | 13.54 | 1.33 |
| Pilot | Averaged | 48.43 | 12.75 | 1.24 |
| Full | Separate | 206.67 | 60.70 | 18.72 |
| Full | Averaged | 232.31 | 68.93 | 14.56 |

At 9b196edf the Python profiler attributed 0.548 of 0.722 seconds
in the averaging routine to statistics.mean across five requests.
At 67409e45 two finite floats with a finite sum use that sum divided
by two. The boundary tests compare hexadecimal representations with
statistics.mean. [Alternating the two versions](b62-means.json)
reduced median time from 81.60 to 60.30 ms, a 26% saving. Separate
timing series saw different loads on this shared machine. Use the
alternating comparison to judge the change.

### Reproduce

Use a trusted steering timeline archive containing quick/study,
six/study and six/replay, each with workspace/project and outputs.
Run on Linux with Python 3.12, Git and NumPy. No PostgreSQL connection
or model environment is required for reading the saved cases.

```bash
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=''
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 4 \
  python "$plan/b62_replay.py" "$archive" "$fresh/timing.json"
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 4 \
  python "$plan/b62_grid.py" "$archive/six/study" "$fresh/persistence.csv"
```

Use the [replay script](b62_replay.py) from this revision with each
reader. The [initial](b62-initial.json) and [final](b62-final.json)
series include one warmup then twelve measured requests per method
in nanoseconds. For the paired timing use the full averaged selection
in one process with the two versions of saved_cases.compare. Encode
the complete reports as sorted JSON. Clear the digest cache for each
call, discard one warmup pair, then alternate which version runs
first for 24 pairs starting with the old reader. Check identical
output after every call. Private profiles, logs and the paired
script are in timeline-diagnosis-2026-12-30.

All 94 saved-product tests passed on PostgreSQL 16. A disposable
checkout combining this code with 23f45fec, 75034456, 52b8a83c and
6101d921 passed 53 case, condition and switch tests and the
two-outcome CLI check on the full study.
