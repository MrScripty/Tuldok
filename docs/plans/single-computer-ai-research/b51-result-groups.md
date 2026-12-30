# B51 · How much does checking each measurement cost?

A profile of [paired switches](https://github.com/MrScripty/Tuldok/pull/573)
spent most of the instrumented time validating the results files.
One metric still requires checking every row, including duplicates
and other metrics. Many of those rows have the same group labels.

## Protocol before the change

Compare with 053665d2. From bytes validate all 72 test evaluations in
[W63](w63-seed-97.md) and 32 in [W64](https://github.com/MrScripty/Tuldok/pull/572).
Require identical returned fields, errors and order. Alternate the two
readers for 12 pairs after one discarded warmup per reader. Require at
least 10% lower median time for both panels. Reject slowdowns over 10%
on three synthetic 20,000-row files. One has no groups, one a different
label on each row and one combines a boolean with nine integer levels.
Use CPython 3.12.3 on one CPU, a 5 GiB limit and no swap or CUDA.

Time fresh CLI processes separately. Repeat [B45](b45-offline-startup.md)
including the direct control. Separately test 70d1f1b7 with and without
this reader on both JEPA archives. Require exact CLI agreement on four
metrics across study and replay, and identical answers to the saved
study reports. Time sharp_field in six alternating pairs after warmup.
Use the same 10% improvement threshold on each command.

## Results on 30 December 2026

The first implementation shared the formatted group text and pairs
only after validating each label again. Row validation took 23.7% and
24.0% less time. Complete switches took 9.1% and 11.5% less time.
The first command missed the threshold.

The revised [reader](../../../tuldok_project/result_rows.py) remembers
up to 128 valid groups in a single file. Each lookup uses sorted keys
and the exact normalized label text. The same number written as 1 and
1.0 keeps its two spellings. Every row still gets its own field,
case, score, reason, metric and duplicate checks. An absent group
needs no sorting. Nothing persists across checks.

| Input | Rows | Original median ms | Revised ms | Reduction |
| --- | ---: | ---: | ---: | ---: |
| Initialization and stream | 73,728 | 304.8 | 204.3 | 33.0% |
| Encoder and predictor | 32,768 | 122.7 | 83.2 | 32.2% |
| Ungrouped | 20,000 | 51.9 | 37.9 | 27.0% |
| Unique labels | 20,000 | 82.5 | 74.4 | 9.8% |
| Two fields | 20,000 | 93.5 | 59.8 | 36.0% |

A separate allocation check used Python tracemalloc around validation,
holding all parsed results after reading the source bytes. Peak traced
allocations fell from 35.2 to 20.2 MB and 15.8 to 9.1 MB respectively.
Unique labels increased peak allocations by 11,856 bytes. These single
observations exclude the input bytes and do not measure process RSS.

| CLI task | Original median ms | Revised ms | B45 direct Python ms |
| --- | ---: | ---: | ---: |
| W63 switches | 523.2 | 444.6 | — |
| W64 switches | 270.7 | 232.4 | — |
| Decoder case ranking | 74.1 | 72.9 | 20.8 |
| Image case ranking | 79.2 | 78.0 | 24.8 |
| Plume case ranking | 90.1 | 89.7 | 31.1 |
| JEPA case ranking | 88.5 | 85.1 | 29.3 |

Both switches passed, saving 15.0% and 14.1%. No B45 command passed.
Direct Python remained faster on every B45 task. Those controls assume
the export structure and do less checking. Neither these comparisons
nor the original W65 timings establish a competitive win.

## Reproduction

Set ORIGINAL to a clean export of 053665d2. Use the W63 and W64
trusted archives containing six/study/workspace/project and
six/study/outputs. Check their manifests before using them. One W63
auxiliary checkout had a different Git index checksum. Its tracked
files and staged tree matched HEAD and Git integrity checks passed.
Every file in the study and replay directories matched the manifests.
The original manifest remains unchanged.

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONHASHSEED=0 CUDA_VISIBLE_DEVICES=''
unset TULDOK_DATABASE_URL
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope --quiet -p MemoryMax=5G -p MemorySwapMax=0 \
  taskset -c 4 python "$plan/b51_validate.py" "$ORIGINAL" "$W63" "$W64"
```

The [driver](b51_validate.py) imports just the original result reader
alongside the new one. A preliminary comparison of the original
against itself differed by at most 2.5%. After adding row count
guards a second CPU core gave 33.2% and 32.8% reductions while
regression tests were running elsewhere. Keep those timings separate.

For the CLI comparisons follow the B45 reproduction steps. For
switches export 70d1f1b7 twice and copy the revised result_rows.py
into one copy. Use each tree as both the working directory and
PYTHONPATH. Run the following with ROOT pointing to six/study or
six/replay. For W64 substitute encoder_seed and predictor_seed for
seed and stream. Repeat for ordinary_field, sharp_raw and ordinary_raw.

```bash
python -m tuldok_project compare-saved-switches \
  "$ROOT/workspace/project" "$ROOT/outputs" test sharp_field \
  --arms objective center jepa --factors seed stream --anchor 97 \
  --average-over future continue turn --majority increase --json
```

All 16 switch reports matched the earlier reader byte for byte on
the same exports. Study reports also matched the eight archived
answers. Two deterministic checks of 10,000 inputs each matched all
results and diagnostics, including missing fields, mixed types and
malformed values. The private validation-cost-2026-12-30 folder holds
the raw timings, scripts, index audit and test logs.

On a private PostgreSQL 16 cluster 348 tests passed across result
import, assessment, case inspection, the CLI, offline evidence,
saved cases, products and comparisons, uncertainty, Python v1,
seed pairs, saved conditions and paired history. Ruff passed on
the three changed Python files.
