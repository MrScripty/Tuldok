# B50 · Can a researcher inspect cases with a SQL notebook open?

## Protocol before changing the store

Use dbedb7ed on PostgreSQL 16. Hold an ordinary SELECT on the
runs table in another transaction. Require the first fresh CLI
diagnosis to return its usual JSON while the reader remains open,
with no changes to lock timeouts, durability, project admission or
integrity checks. Use copies of the three [B43](b43-shared-cases.md)
projects. Check the unchanged file trees, rankings, lineage and
available prediction traces against the original CLI. Check that
a missing column still migrates. Keep the exclusive project lock.

For the uncontended task give direct Python a prepared B43 index.
Use the first five cases for every validation metric as in B43.
Time direct Python, the original CLI and the updated CLI in all
six orders after a discarded warmup on each project. Use fresh
processes with warm caches, one CPU, 5 GiB for clients, no swap,
one math thread and no CUDA. Verify each answer. Include process
startup and extraction. Require at least 10% less median time than
the fastest control for a competitive win. Report slowdowns above
10% against the original CLI. Keep lock contention separate from
the speed comparison. Do not count a timeout as a measured speedup.

## Results on 30 December 2026

On PostgreSQL 16.15, opening a current project in a fresh process
still requested eight exclusive table locks. PostgreSQL took those
locks for simple column additions even with every column present.
The original code hit the configured 15-second lock timeout in a
regression test with an open reader. The first attempted fix missed
four columns with digits in their names and also timed out.

The [store](../../../tuldok_project/store.py) now looks up live
columns under the project lock before applying the schema. It skips
only recognized single-column additions already present on ordinary
tables. Missing columns, other migrations and index creation still
run. The tests check an open reader, restoration of a dropped column
and absence of exclusive table locks on an up-to-date schema.
This does not permit two Tuldok owners or concurrent schema edits.

| Study | CLI with SQL reader, before | After, ms | Direct Python, ms | CLI before, ms | CLI after, ms |
| --- | --- | ---: | ---: | ---: | ---: |
| Byte decoder | Timeout | 453.52 | 327.01 | 463.76 | 454.03 |
| Character flow | Timeout | 287.55 | 77.57 | 284.42 | 272.36 |
| Plume world | Timeout | 255.28 | 93.06 | 267.98 | 257.83 |

The first two columns of results describe one request per version
during the same open SELECT transaction. The remaining columns are
medians without that reader. In the [raw data](b50-timing.csv) the
rows marked timeout or ok record the contention check. Exclude those
and round zero from speed comparisons.

All three updated reads under contention matched the original
uncontended CLI response in full. Across 63 additional calls including
warmups, the three producer IDs, top-five rows and shared ranks
matched B43 for each project. The complete CLI reports agreed and
all 13 producer records per project were unchanged. Median CLI time
fell 2.1%, 4.2% and 3.8% respectively. Direct Python still won every
study with its prepared index. Six rounds cannot establish small
speed differences reliably. The practical gain is that researchers
can leave a read transaction open while inspecting current results.

## Reproduction

Use [B43 relocation](b43-shared-cases.md#reproduction) with fresh
private copies. Use dbedb7ed for OLD and the updated tree for NEW.
Run the [comparison](b50_replay.py) from NEW on Linux with a local
socket, the matching product home, a CPU interpreter with psycopg
and an unused OUT path. The indexes, answers and original errors
contain private local information. Keep them outside version control.

```bash
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD" PYTHONHASHSEED=0
unset PYTHONDONTWRITEBYTECODE
systemd-run --user --scope --quiet -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 4 \
  python docs/plans/single-computer-ai-research/b50_replay.py "$OLD" "$NEW" "$PROJECTS" "$OUT" > timings.csv
```

Compare each answer byte for byte with the corresponding B43 answer.
The local diagnosis-live-2026-12-30 folder contains the checks,
profiles and timing records.

The store, reuse, case inspection, result row and project service
suites passed all 204 tests against a separate disposable database.
In a rollback test on the character study, removing runs.gpu_report
and the runs_reference index triggered repair of both. The other
checked run fields stayed intact. Recreating a column does not
recover lost values. Rollback restored the original rows.

```bash
PYTHONPATH=.:tests python -m unittest -v test_tuldok_project_store test_tuldok_project_reuse \
  test_tuldok_project_case_inspection test_tuldok_project_result_rows test_tuldok_project_service
```
