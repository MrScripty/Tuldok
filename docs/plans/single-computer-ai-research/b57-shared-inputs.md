# B57 · Verify and hand off several results with shared inputs

## Before implementation

At 0a3c9c48, repeating `--trace` can silently lose an earlier
selection. Check with the first result damaged. Verify one recorded
input graph for several selected evaluations, including exact model
and data IDs. Keep the single-result CLI and Python contracts. Require
all inputs to be present and committed, including those unique to the
last selection. Check each reachable tree once. Never read payloads
of unrelated runs. Withhold the report on any selected failure.
Test output links, missing and changed inputs, source edits to the
inventory, aliases and duplicate selections.

Let a researcher explicitly request the same full set when copying.
Keep default selection narrow. Preserve run metadata and links.
No partial inventory after failure. Verify CLI, Python, capability
discovery and offline operation without PostgreSQL or project code.

Use the [B42](b42-saved-inputs.md) exports and the full teacher-start
JEPA grid. Select all four benchmark runs per B42 study and all 72
test runs on the grid. Give all methods the selected run IDs. Compare
single Tuldok calls joined in Python, one batch and two direct Python
graph walks, one checking trees in sequence and one sharing read-ahead
across trees. Use the same tree digest, trusted inputs and final
metadata check. Include inventory reads, traversal, complete tree
verification and encoding the same sorted records. Require exact
answers. Clear the process digest cache before every timed method.
Keep OS caches warm. Take a warmup then all 24 method orders on
Linux CPUs 4, 6, 8 and 10, hidden CUDA, 5 GiB and no swap. Use
a persistent interpreter and exclude installation and preparation.
A performance win requires 10% less median time than the faster
direct control. Apply that threshold separately to the improvement
over single calls. Keep preparation and copying outside timing.

On disposable copies, verify selected failures and unrelated changes
separately. Require the copied directory to verify after moving and
the shared input to appear once. Record any extra files and disk
cost. These timings do not establish independent researcher outcomes.

## Results on 30 December 2026

Confirmed on 0a3c9c48. With two selections and a changed first result,
the command returned success and a report for the second alone. At
57f7858a, [repeat the selector](../../contracts/project-folder.md#trace-a-saved-result-offline)
to check both or use [Python](../../contracts/script-v1.md#trace-a-saved-result).
The failed check now names the damaged run and emits no JSON. A lone
selector keeps the original CLI schema. Input history is trusted,
and the checks cannot establish the truth of a scientific claim.

Median milliseconds on the CPU pilots and the teacher-start study.
A positive saving means the batch took less time. Each batch cleared
the target against single calls. None cleared the 10% target against
the faster direct Python control. All 400 encoded answers matched
including warmups. These are repeated reads of the same exports.

| Study | Single calls | Batch | Direct | Direct parallel | Saved vs single | Saved vs best direct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | 24.14 | 13.55 | 22.57 | 12.03 | 43.9% | −12.6% |
| Images | 39.00 | 23.30 | 37.38 | 24.35 | 40.2% | 4.3% |
| Plume | 57.75 | 37.03 | 55.17 | 35.91 | 35.9% | −3.1% |
| JEPA | 544.51 | 109.19 | 235.62 | 118.44 | 79.9% | 7.8% |

Batch checks the inventory structure and shares hashing across groups
of up to 16 selected trees. The direct readers trust the supplied
graph. They use the same digest and a separate traversal. The parallel
reader groups trees in depth-first order. The batch starts with all
requested results. The measurements include this order difference.
Other CPU tests ran concurrently on the workstation.

## Handoff checks

For each export, selected the first two evaluation IDs in inventory
order. Each moved copy contained two evaluations, two fits, one dataset
and products.json. No other top-level entries appeared. Regular file
counts and bytes include the inventory. On disposable sources, changed
one byte in a file per selected run in turn and restored the original
modification time. All 20 changes failed verification and identified
the run. Changing the third evaluation left the selected report intact
in all four studies. Restoring the bytes and moving each copy reproduced
the same report.

| Study | Files | Bytes |
| --- | ---: | ---: |
| Decoder | 24 | 30,209,534 |
| Images | 34 | 73,759,514 |
| Plume | 127 | 96,301,754 |
| JEPA | 17 | 84,210,577 |

[Copying the 72 recipes with their inputs](../../contracts/project-folder.md#take-selected-saved-runs-to-a-new-analysis)
needed 79,394,873 bytes including directories, down from 487,077,110
bytes with the 72 historical evaluations. Moved the copy and used it
as the source for [the command access study](https://github.com/MrScripty/Tuldok/pull/590)
at 2fae146fd. All frozen files matched except the deliberately shorter
inventory. One CPU build took 26 seconds. The errors, cell summaries
and effects matched the original files byte for byte. The repeat plan
had zero builds. The independent verifier used the **full** source
to check 147,456 errors, including 36,864 original forecasts. Keep
that full export for historical verification. The smaller handoff
supports a new analysis of the frozen models.

## Reproduction

Use Python 3.12 on Linux. Supply OLD as a trusted checkout at 0a3c9c48
and SOURCE as a private directory with the B42 lineage exports under
byte-decoder, character-flow and plume-world and the [teacher-start
export](https://github.com/MrScripty/Tuldok/pull/582) under jepa.
Use a new output path. The [script](b57_replay.py) imports just the
old saved_products module for single calls. The surrounding digest
code is unchanged. In the [nanosecond arrays](b57-times.json) the first
value is warmup and the remaining values follow permutations of the
four keys in insertion order.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 4,6,8,10 \
  python "$plan/b57_replay.py" "$OLD" "$SOURCE" "$OUT"
python -m tuldok_project select-products "$SOURCE/jepa" --recipes --with-inputs --save-to "$NEW"
```

The private saved-chains-2026-12-30 archive retains the timing file,
copy checks, replay logs and plan. The original projects remain in place.
