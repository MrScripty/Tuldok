# B104 · What takes time when reading two scores from nine?

## Profile and decision before implementation

In [B103](https://github.com/MrScripty/Tuldok/pull/767) direct Python
beat the matrix reader on all three B42 studies. A CPU profile of
6d17f359 located two different costs. On the decoder after warmup,
five Git calls took 7.9 ms of a 23.3 ms read. Checking the input
trees took another 10.7 ms. On plume and character flow, input trees
took 35.0 and 32.7 ms. Repeated inventory validation took less than
one millisecond per request on each example.

On the full Steering gate export of 1,016 runs the inventory took
19–26 ms. Reading 24 Steering cohort evaluations took 1.41–1.57 s
of 1.58–1.75 s elapsed. The request for two policies constructed
objects for all nine. Check whether retaining only requested rows
can shorten a complete verified comparison. Keep checking every
row including unused metrics, reasons, labels and duplicates.
Keep full ingestion unchanged. No new dependencies or client flags.

## Checks and decision criteria

Read two of nine scores for each of 2,048 starts on 24 controllers.
Compare group_blocks to group_deal, including five worst mean losses,
across the saved gate project's complete export. Use a pinned
inventory and verify the fit inputs. Compare all returned fields
against 6d17f359. Independently read all 24 raw result files for
the selected case scores and deltas. Recheck full ingestion,
multiple groups, omitted reasons, unavailable values, unknown
metrics, malformed rows and duplicates. All checks and every
reported error must agree. Include invalid rows outside selection.

Alternate versions after warmup for six pairs in each order. Clear
the process file index per request. Report wall and process CPU.
Target at least 10% less median CPU time on the complete steering
question in both orders. Measure peak Python allocation while
checking one retained file and reading all or two outcomes.
Compare full ingestion separately on 20,000 ungrouped and grouped
rows. Reject an increase above 10% in median CPU time there.
Repeat the [B95](b95-design-lookup.md) three validation questions
with the previous and current checkouts and both direct Python
controls. Keep all 24 method orders and the reverse pass. Require
exact answers. Report a competitive speed win only for median wall
time at least 10% below every alternative in both orders. Use the
same CPU environment and limits as B103. Preserve misses and shared
workstation effects. These are software tests on known studies.

## After the first selection test

The [first attempt](b104-initial.jsonl) constructed 4,096 row objects
in place of 18,432 per evaluation. Peak Python allocations fell from
10.11 to 8.16 MB. CPU time fell 7.15% and 19.23% in the two orders.
The first missed the target. The driver then failed while preparing
the grouped fixture because the real definition has no summary key.
Create that key only in the synthetic definition. Move normalization
of test results outside timing. Keep the initial measurements.

Each row still creates a new error handler and list, even when valid.
Try reusing the error handler for a file. Retain a single validation
path, compare malformed inputs against the original including repeated
invalid labels and errors on consecutive rows, then rerun the same
decision criteria. Keep shared-host variation visible.
