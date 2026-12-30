# B42 · Which model and data should I check for one bad score?

## Before implementing the query

At c6e3df8b the offline guide follows saved links after verifying
every product. File selection requires the caller to name the runs
and paths. Use the three private [B36](b36-repeated-losses.md)
lineage copies. Start from one evaluation run ID and a trusted v2
inventory. Find the evaluation and every reachable recorded product
with exact run, revision, reference, input name, output and digest.
Check their complete trees once each. Never substitute a newer fit
of the same recipe. Refuse missing history or a changed inventory.
Avoid reading other payloads. Expose the result through the CLI,
Python and capability discovery. Protect the inventory separately.

Use all 12 evaluations. Check CLI and Python against an independent
graph walk. For each evaluation, on disposable copies, change one
byte in its own tree, its fit, the dataset and a peer fit in turn.
Require the offending run ID on each selected failure, no partial
success and no refusal for unrelated payloads. Also check incomplete
exports and scratch, adopted, malformed and cyclic inputs. Keep
all originals and reports private.

For timing, use the first listed evaluation per project, unchanged.
Give all routes the same ID. Compare the existing whole-copy check
plus a Python graph walk against a direct Python walk with the same
tree digest implementation, then interleave both with the new query.
Include inventory reads, checking the outputs and encoding the
same selected metadata. Give direct Python a trusted inventory and
no schema checks. Check exact output agreement. Collect one warmup
and nine measured rounds per method and project in rotating order.
Clear the process digest cache before each measurement. Keep the OS
file cache warm. Exclude imports, installation and training. Run
on CPU 4 with CUDA hidden, one math thread, 4 GiB and no swap.
Seek 10% less median time than the whole-copy route. Report any
lead over the direct control only at 10% or better. These automated
checks measure a specific diagnostic operation on the CPU pilots.
They cannot establish human performance or independent fits.

## Results on 30 December 2026

At 92bcd0fe the [trace command](../../contracts/project-folder.md#trace-a-saved-result-offline)
agreed with an independent walk on all twelve evaluations. The CLI
and Python reports identified the same three products per request,
including the shared dataset and all recorded output roles. A shared
data run was checked once. Each copy had nine products in total.

On disposable copies we flipped one bit in the middle of each
selected results.json, model weights and largest dataset file in
turn. We restored and compared the file against the private original
after each trial. In all 36 selected failures both interfaces named
the changed run. The CLI exited 1 with empty stdout. All 12 peer
weight changes left the selected answers unchanged. Full verification
of both sets of copies agreed after restoration. This tests changed
payloads against a stable trusted inventory. It cannot detect invented
or omitted metadata in an otherwise consistent inventory.

### Median elapsed milliseconds

| Study | Whole copy | Direct Python | Trace | Less time vs whole | Less time vs direct |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decoder | 22.30 | 12.51 | 12.36 | 44.6% | 1.2% |
| Character flow | 44.88 | 32.54 | 30.22 | 32.7% | 7.1% |
| Plume | 68.66 | 45.60 | 48.94 | 28.7% | −7.3% |

The trace beat whole-copy verification in all 27 rounds. No project
cleared the 10% threshold against direct Python. Direct Python walks
the graph with the same Tuldok file hashing code, checks the supplied
digests and rereads the inventory. It skips schema and membership
checks. The whole-copy control uses verify followed by the independent
walk. The [two batches](b42-trace.csv) differ in absolute timings.
The table compares only the interleaved methods in the second batch.
The first used 0091cf25, before the new reader. Only the process digest
cache was cleared. Linux could retain the bytes.

### Reproduction

Use CPython 3.12.3 on Linux with a copy of each B36 lineage directory
named byte-decoder, character-flow and plume-world under COPIES. From
an empty directory run the [timing driver](b42_replay.py) with the
application checkout on PYTHONPATH. Use before for the earlier batch.
Keep the original study archives unchanged. The private
trace-inputs-2026-12-30 archive has both batches, the fault injection
driver and its log, twelve CLI answers and the test logs.

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$REPO:$REPO/tests"
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4 \
  "$CPU" "$REPO/docs/plans/single-computer-ai-research/b42_replay.py" "$COPIES" after
```

The following suites passed 104 tests at 92bcd0fe with private
PostgreSQL 16 and fresh local settings. Both trace tests passed
after splitting the fixture and adding a CLI same-size corruption
check and a missing fit with an available namesake. Ruff passed.

```sh
python -m unittest -v test_tuldok_project_saved_products test_tuldok_project_offline_evidence_v1 \
  test_tuldok_project_saved_cases test_tuldok_saved_conditions test_tuldok_project_v1 test_tuldok_project_cli
```
