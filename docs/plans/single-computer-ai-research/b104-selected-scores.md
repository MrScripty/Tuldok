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

## Result on the complete steering export

**Keep the change.** At 620d6fee the reader checks every metric for
valid values, groups and duplicate identities before returning an
answer. It builds score objects only for metrics used in the saved
comparison. Error details share a list within one check and are
formatted with their original row numbers. No data survive between
requests. Full import and summary paths still retain every score.

The [complete comparison](b104-scores.jsonl) validated 442,368
measurements and retained 98,304. It checked the historical project
and model inputs. All 28 calls agreed in full with the earlier
report, including warm-ups. We reconstructed all five leading losses
and the total count independently from the raw files. For one
18,432-row evaluation, traced Python allocations peaked at 10,112,277
bytes with all rows retained and 8,156,565 with two of nine outcomes.
This excludes source bytes, process overhead and other evaluations.

Median milliseconds for six pairs per order after warm-up follow.
Wall time includes child processes. Process CPU excludes their CPU.
The grouped and plain fixtures use the full reader and one metric.
The grouped case used a single repeated level.

| Question | First warm-up | Earlier CPU | New CPU | Earlier wall | New wall |
| --- | --- | ---: | ---: | ---: | ---: |
| Steering | Earlier | 2366.76 | 1776.71 | 2401.94 | 1827.90 |
| Steering | New | 2014.15 | 1486.79 | 2030.24 | 1499.61 |
| Plain | Earlier | 68.19 | 63.00 | 68.29 | 63.05 |
| Plain | New | 69.89 | 66.95 | 70.17 | 67.02 |
| Grouped | Earlier | 93.71 | 98.32 | 93.77 | 98.38 |
| Grouped | New | 112.81 | 99.06 | 112.94 | 99.13 |

Steering saved 24.9% and 26.2% process CPU time. Full grouped
ingestion cost 4.9% more CPU time in the first order and 12.2%
less in the second. We have no consistent speed result for that
path. These are measurements on a shared workstation. The separate
contributions of row selection, fewer allocations during validation
and changing system load remain unresolved.

## Comparison on smaller studies

**No competitive speed win.** All [600 pilot answers](b104-pilots.jsonl)
including warm-ups matched the direct B93 calculation. Earlier and
new full reports matched on every project. The direct controls share
Tuldok file verification and assume the B42 layout. Prepared Python
knows the assignments. Neither replicates all the historical checks.
Median elapsed milliseconds follow.

| Project | Order | Earlier | New | Python with lookup | Prepared Python |
| --- | --- | ---: | ---: | ---: | ---: |
| Byte decoder | Forward | 38.24 | 37.12 | 22.02 | 19.74 |
| Byte decoder | Reverse | 34.64 | 36.15 | 23.71 | 20.64 |
| Character flow | Forward | 59.84 | 59.38 | 44.88 | 40.98 |
| Character flow | Reverse | 81.52 | 73.81 | 58.36 | 51.31 |
| Plume world | Forward | 99.82 | 95.50 | 82.02 | 78.31 |
| Plume world | Reverse | 102.37 | 98.36 | 82.51 | 79.77 |

The next question on the small studies is how to reduce the cost
of reconstructing the historical experiment. Reading fewer scores
does little for the decoder. The steering result measures improvement
over the earlier verified reader. It says nothing about human time,
training throughput or a speed advantage over other research tools.

## Repeat

Use a fresh WORK folder, the full retained Steering gate study
as GATE (with workspace and outputs), and the B42 archive and clones
as in [B93](b93-comparison-guide.md#recheck). Run in the Python 3.12
CPU environment. The [steering driver](b104_replay.py) includes the
warm-up at pair zero. The pilot driver uses five Git calls on both
revisions after B95. Change only its historical call-count assertion.

```bash
set -eo pipefail
unset TULDOK_DATABASE_URL
p=docs/plans/single-computer-ai-research
export PYTHONPATH="$PWD:$PWD/$p" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir "$WORK/prior"
git archive 6d17f359 | tar -x -C "$WORK/prior"
run_comparison() {
  systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 2,4,6,10 python "$@"
}
run_comparison "$p/b104_replay.py" "$WORK/prior" "$GATE" >"$WORK/scores.jsonl"
sed 's/len(before) == 7/len(before) == 5/' "$p/b95_replay.py" >"$WORK/pilots.py"
run_comparison "$WORK/pilots.py" "$WORK/prior" "$B42" "$CLONES" >"$WORK/pilots.jsonl"
```

## Independent checks

All 455 tests across 16 modules passed in four isolated PostgreSQL
databases. A separate seeded check compared 4,000 inputs with the
original validator. There were 1,133 valid inputs and 2,867 invalid
ones. Retaining all metrics, only seconds and only RMSE yielded
12,000 matches including field order, normalized group text and
error locations. Keep the failing and corrected checks in the
local comparison-inventory-2027-01-01 archive.

A local integration with [the hidden loss change](https://github.com/MrScripty/Tuldok/pull/767)
at a389d216 passed 26 checks and reproduced all eight steering
interventions byte for byte. The [grouped JEPA check](a79_jepa.py)
at 5d24de06 covered both archived copies, 12 paired seeds and
64 scenes. The earlier reader, this change and their integration
with the hidden loss study printed identical results for pooled
error, density, magnitude and their interaction.
