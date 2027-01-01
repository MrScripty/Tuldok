# M16 · Verify both runs in an offline weight comparison

## Decision before modifying the reader

At e8746edb each of the two calls to capture in compare_saved_weights
checks each run in turn. Individual trees can already hash multiple
files concurrently. Compare sharing the existing read-ahead across
the selected pair with the original implementation. Retain complete
product verification before and after the scan. Keep the selection,
response, supported engines and public interface unchanged. Never
deduplicate the same run ID across directories. Reject link roots
before speculative traversal, missing or changed outputs, and changed
metadata. Do not read unrelated payloads.

Start with a trusted stationary export, two recipe references and
the same SafeTensors filename. Resolve both runs, verify both complete
trees, compare every tensor by stored bits, recheck trees and report
the two origins, per-tensor element counts and exact equality. Use
the 50,563,072 parameter decoder from checkpoint-lineage (decoder
versus local) and decoder-restore-overlap (before versus after).
The latter has the same run ID in two different directories. Include
[B42](b42-saved-inputs.md) CPU pilots for attention span, character
flow EMA and plume transport, comparing the two arms at seed 17.

Against both versions run the M12 direct word and byte-chunk readers
with the same shared tree digest and both checks. Give direct readers
the trusted layout and unique references. Check every answer against
an independent SafeTensors PyTorch byte comparison. Compare complete
Tuldok reports as well. Time from selection through collecting answers.
Exclude imports, writing clients, oracle generation and serialization.

Use a warm Python 3.12 process and filesystem, reset process digest
caches before every call, CPUs 4,6,8,10, one math thread, 4 GiB, no
swap and hidden CUDA. Take a baseline before editing. Then warm up
once per method and run two cycles of ten balanced orders, reversing
project and method order for a second series. Keep all observations.
Require 20% lower median wall time for the identical decoder handoff
and at most 10% regression on other projects in both orders. Separately
require 10% lower median than the fastest direct control in both
series for a competitive win per task. These CPU tests cannot establish
human productivity, GPU performance or independent replication.

## Results on 1 January 2027

The identical decoder handoff cleared the 20% target in both orders.
The revised reader won 39 of 40 measured rounds against the previous
API. No other task regressed by over 10%. **No task met the competitive
target.** Given trusted layouts the fastest direct client still won
each comparison. Small plume files showed little change.

Each row gives median milliseconds over 20 rounds. Savings are
100 × (1 − revised / comparison) using the old API or fastest direct
median. Wins count paired reductions against the old API.
The local pair includes a 1.42 GB output tree with checkpoints and a
202 MB tree. The handoff checks two separate 202 MB outputs.

### Forward

| Task | Old | Revised | Torch | NumPy | Chunks | Saved vs old | Saved vs direct | Wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| handoff | 372.03 | 258.48 | 276.02 | 253.11 | 246.09 | +30.5% | -5.0% | 19 |
| local | 849.36 | 717.31 | 624.50 | 729.87 | 692.35 | +15.5% | -14.9% | 17 |
| byte-decoder | 7.81 | 6.13 | 5.67 | 6.00 | 5.22 | +21.6% | -17.4% | 20 |
| character-flow | 7.72 | 6.58 | 5.72 | 6.20 | 5.18 | +14.8% | -26.9% | 19 |
| plume-world | 1.83 | 1.85 | 1.58 | 1.61 | 1.37 | -1.4% | -34.9% | 9 |

### Reverse

| Task | Old | Revised | Torch | NumPy | Chunks | Saved vs old | Saved vs direct | Wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| plume-world | 3.16 | 3.14 | 2.70 | 2.80 | 2.21 | +0.7% | -42.2% | 11 |
| character-flow | 12.06 | 9.55 | 8.86 | 7.08 | 8.43 | +20.8% | -35.0% | 13 |
| byte-decoder | 13.84 | 8.98 | 8.56 | 10.04 | 7.80 | +35.1% | -15.1% | 18 |
| local | 642.15 | 521.11 | 446.17 | 510.59 | 525.76 | +18.8% | -16.8% | 17 |
| handoff | 319.65 | 205.48 | 228.03 | 206.83 | 184.45 | +35.7% | -11.4% | 20 |

Across all [1,100 observations](m16-times.json), every result matched
the independent byte check and both Tuldok readers returned identical
reports with matching origins. All 132 tensors differed between local
and full attention. All 132 matched on the handoff. No new fits ran.

Each task has the report digest, changed tensor count, parameter count
and ordered per-round nanoseconds keyed by method in execution order.
Index zero is warmup. The two before rounds at `81bcc385` compare
the original reader with the harness reconstruction. The forward and
reverse series at `5425f905` reuse that reconstruction as previous.
The machine was shared, including a separate small restore check
during the reverse series. Absolute timings varied widely.

### Repeat

Use the [driver](m16_replay.py) with the original trusted archive
parent as ARCHIVE, CPython 3.12.3 on a Core Ultra 9 275HX, CPU PyTorch
2.14.0, NumPy 2.3.5 and SafeTensors 0.8.0. Keep CUDA hidden. Run each
series in a separate interpreter on its stated revision.

```bash
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 nice -n 10 \
  taskset -c 4,6,8,10 python "$plan/m16_replay.py" "$ARCHIVE" "$SERIES"
```

All 145 tests passed with a disposable PostgreSQL 16 database. Two
new regressions reproduced serial work and a late refusal of a linked
run directory. The reader now checks both roots before sharing workers
and still checks the complete trees twice. The private archive
paired-verification-2027-01-01 retains the original logs and timings.

```bash
python -m unittest test_tuldok_project_weights test_tuldok_project_saved_products \
  test_tuldok_project_integrity test_tuldok_product_diff \
  test_tuldok_project_offline_evidence_v1 test_tuldok_select_products \
  test_tuldok_project_saved_cases test_tuldok_project_cli.EntryGuide
```
