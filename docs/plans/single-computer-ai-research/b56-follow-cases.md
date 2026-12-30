# B56 · Follow the hardest cases across outcomes

## Protocol before implementation

At 22c49ed6, showing columns on one ranking supplies only the
first case's trace and no other positions. To find the five worst
cases and trace them across outcomes, researchers need to locate
each separately. Each read verifies its own checkout and products.
A changing study could yield results from different producers.

Add an explicit option for the Python and CLI readers. Bound it to
ten rows and eight metrics. Preserve ordinary answers, full group
identities, ties, offsets, unavailable values, absent measurements
and traces, and stale input refusals. Require a single checkout
inspection, a single prediction decode and one producer across the
whole panel. Compare all positions, totals, values and prediction
series with single-case lookups. Never carry results between calls.

Repeat B52 on the three B38 projects and S3. Take the first five
cases of the first declared validation metric. Find each position
and total on every metric, every score, all available traces and
the three producing runs. Compare the old Python API using as few
lookups as possible, the new API, and direct Python reading prepared
and refreshed indexes. Each direct method verifies all three product
trees once, orders each metric once and reads predictions once.
Keep checkout edits and product corruption tests separate from timing.

Use CPython 3.12 and PostgreSQL 16 on the same Linux host with hidden
CUDA, one CPU and 5 GiB without swap for clients. Use warm persistent
interpreters. Include connection, verification and answer extraction
where required. Exclude interpreter launch, transport, setup and
first call. Take one warmup and 24 measured rounds in all method
orders. Require exact agreement, at least 10% lower median time
than separate calls for an internal gain, and separately 10% less
than the faster direct control for a competitive win. Report misses.
Repeated queries do not measure independent fits or researcher time.

## Results on 30 December 2026

[Follow a page](../../contracts/script-v1.md#follow-a-page-of-cases-across-metrics)
at cd940ec9 returns positions and traces on the primary metric and
each extra column. One inspection supplies the verified prediction
bytes. The additional rankings use a single query. For example, the
third worst endpoint forecast in S3, validation scene 54, had the
largest mass drift. Scene 49 was fifth on endpoint and eleventh on
average error. These are different ways to select examples for review.

Median milliseconds across 24 measured rounds. After the first
series, the original plume improvement was just above 10% before
rounding. We repeated in reverse project order. CPU tests shared the
host on other cores. Direct readers were faster in every comparison.

| Study | Order | Old API | Follow | Python prepared | Python refreshed | Change |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Decoder | Forward | 18.038 | 17.882 | 0.377 | 4.652 | −0.9% |
| Images | Forward | 22.779 | 17.800 | 0.446 | 4.674 | −21.9% |
| Plume | Forward | 19.687 | 17.716 | 0.631 | 4.862 | −10.0% |
| Plume with traces | Forward | 130.825 | 21.688 | 2.111 | 6.098 | −83.4% |
| Decoder | Reverse | 15.217 | 14.781 | 0.328 | 4.196 | −2.9% |
| Images | Reverse | 19.689 | 16.669 | 0.402 | 4.079 | −15.3% |
| Plume | Reverse | 18.580 | 16.348 | 0.524 | 4.293 | −12.0% |
| Plume with traces | Reverse | 122.330 | 19.355 | 1.878 | 6.152 | −84.2% |

On the three studies without traces, one older call could already
return the complete rankings. The decoder has one metric and missed
the internal target both times. S3 needed six calls with the older
API, one for all rankings and five for traces. Follow won all 48
timed rounds on S3. This is a gain over the previous Tuldok workflow.
The competitive target remains open even with the refreshed index.

All 800 answers including warmups matched. The CLI, Python and
individual case lookups agreed on 100 readings across four projects,
including 1,440 S3 trace points. Separate edits to the evaluator,
trainer and data source made the API withhold the page in all twelve
tests. Both direct readers returned old results after those edits.
A same-size change to the result file or S3 predictions with the
original modification time restored stopped all three readers.
All repairs restored the original answers.

## Grouped check on JEPA

Recovered the 72-fit teacher initialization study (593e6c6) into
fresh storage with zero builds planned. Compared all eight metrics
over 64 scenes and two futures with the original exported readings.
All 73,728 positions and values agreed, including the final partial
page in every fit.

In an exploratory check, the five worst sharp density field readings
and the five worst sharp learned magnitude readings shared zero
scene and future pairs in 29 fits, one in 26, two in 14 and three in
three. This describes overlap within each model. It does not explain
the difference between objectives or count independent replications.

## Reproduce

Use the [B51 restores](b51-find-case.md#reproduction) and B52 CPU
environment. Use 22c49ed6 for OLD. Give each project its own output
directory and the corresponding private database and home. Run the
[comparison](b56_replay.py) from this checkout. In the [timing file](b56-times.json)
the first entry of each array is warmup. The next 24 entries follow
the permutations of the listed methods in order.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 4 \
  python "$plan/b56_replay.py" "$OLD" "$PWD" "$PROJECT" "$OUT" > "$OUT.csv"
```

For the [grouped check](b56_check.py), use the recovered teacher-start
project with connected Python environment, its own database and home
and the separate original product export. Run
`python "$plan/b56_check.py" "$PROJECT" "$EXPORT"`.
The case-panel-2026-12-30 local archive retains raw answers, checks,
indices, timings and logs. The original study and backup stay in
jepa-teacher-start-2026-12-30.
