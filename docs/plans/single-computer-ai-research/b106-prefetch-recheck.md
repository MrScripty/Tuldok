# B106 · Can a transfer change while the reader waits for other files?

## Protocol before changes

On 60efb15c the first cache miss can start parallel hashing. The
caller looks up the digest under the identity it observed *before*
waiting for all the workers. Test whether an edit in that interval
can leave the answer marked complete. Also check whether ordinary
hashing or capture of a selected output reads beyond the original
size if another writer appends.

Use disposable copies of the three [B42](b42-saved-inputs.md)
validation exports. At the end of the first real read-ahead change
one byte in the first file of the first benchmark, then separately
in the first file of the shared dataset. Warm preceding trees to
start read-ahead on the chosen run. Require that the target digest
is already cached when the file changes. Preserve length and reset
the modification time. Keep the inventory pin and names unchanged.

Require the new reader to withhold verification of the changed run
in the same call. A fresh diagnosis must show the damage, block all
eight dependents for a changed dataset and match the clean answer
after repair. Verify regular and overflow cache behavior, worker
failure, no extra reads of unchanged files, truncation, growth and
capture limits. The contract still requires stable private storage.
This test cannot establish an atomic snapshot against arbitrary writes.

## Cost check

Repeat the [B71](b71-diagnose-exports.md) damaged-fit comparison on
the same archives. Time the old and new public readers and both direct
Python controls including the sorted JSON answer. Share the revised
hashing code with the controls. Clear process digest caches between
calls and use warm files. Require identical answers across all 24
orders after one warmup, then repeat in reverse project and method
order. Report median elapsed milliseconds and flag regressions over
10% against main. Require at least 10% lower median than both direct
controls on both passes for a competitive win. Keep correctness
separate from speed. Use Python 3.12.3, CPUs 2, 4, 6 and 10, one
math thread, a 4 GiB scope without swap, hidden CUDA and no database.
Check the original checksum lists before and after.

## Findings on 1 January 2027

All six edits fooled 60efb15c. It reported a complete study and
a verified tree in the affected call. Only the next call found the
changed file. For each dataset that left eight dependent runs
appearing usable during the first call.

At 63b4a855 the affected tree was immediately `unreadable` and
the report incomplete. Each dataset edit blocked all eight consumers.
A repeat on stable storage marked the affected tree `changed`.
Repair restored the exact clean report. The two orders agreed for
every file. [Raw observations](b106-times.jsonl) include the file
names, statuses, counts, answer digests and times in nanoseconds.

The reader now checks the identity of the file that initiated
read-ahead again before accepting the prefetched digest. It keeps
the existing checks of device, inode, length, modification and
change times. This closes a wait between observations. An edit
after a file's last check can still escape detection in that pass.
Only work with stable copies on filesystems with reliable change
times.

Hashing and capturing ordinary products now read at most the length
observed on opening and refuse premature EOF. Appending seven bytes
to a three-byte file during verification previously resulted in ten
bytes read. Both paths now stop at three and refuse the change. An
explicit local file pin retains its one-byte over-limit probe. No
format change or extra digest is required.

## Diagnosis time

Median milliseconds on warm storage follow. All 576 timed answers
and 24 warmups matched the B71 answer and inventory digests. The
largest slowdown relative to the original reader was 2.54% on the
decoder. The largest improvement against the faster direct control
was 3.50% on the reverse plume pass. No study cleared the competitive
target. Both direct readers know the export layout, assume acyclic
history and share the revised file hashing implementation.

| Study | Order | Original | Revised | Python serial by tree | Python parallel |
| --- | --- | ---: | ---: | ---: | ---: |
| Decoder | Forward | 9.361 | 9.599 | 15.914 | 9.598 |
| Image | Forward | 20.186 | 20.110 | 29.821 | 19.876 |
| Plume | Forward | 31.494 | 30.606 | 39.797 | 31.138 |
| Plume | Reverse | 33.008 | 31.467 | 41.369 | 32.608 |
| Image | Reverse | 25.267 | 23.926 | 32.649 | 24.784 |
| Decoder | Reverse | 9.086 | 9.068 | 15.059 | 8.762 |

## Repeat

Use an isolated checkout of 60efb15c for BEFORE. Point B42 at the
trusted parent of the three lineage exports and use a fresh scratch
directory outside the archives. Run [the driver](b106_replay.py)
from the revised checkout.

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 PYTHONPATH="$PWD:$PWD/tests"
export CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 2,4,6,10 python "$plan/b106_replay.py" "$BEFORE" "$B42" > times.jsonl
```

The private archive `verification-race-2027-01-01` contains the
baseline reproductions, study replays and test logs. All three source
exports passed checksum verification before and after. The edit test
passed 120 consecutive times with both the in-memory and SQLite
indexes. The public diagnosis regression returned a false complete
report at 60efb15c and passed on the revised reader.

## Regression coverage

The branch passed 429 tests covering diagnosis, saved comparisons,
evidence, replay and the CLI. The second group passed 132 for
snapshots, backups, relocation, adoption and offline use. A separate
local merge with 39eb5750 passed 196 overlapping tests, including
the new public regression and selected score reads. Ruff passed.
Use a private PostgreSQL 16 database and local project home for
the following commands.

```sh
python -m unittest \
  test_tuldok_diagnose_products \
  test_tuldok_link_saved_runs \
  test_tuldok_product_diff \
  test_tuldok_product_index \
  test_tuldok_product_layout \
  test_tuldok_project_integrity \
  test_tuldok_project_offline_local_input_pin \
  test_tuldok_project_replay \
  test_tuldok_project_saved_cases \
  test_tuldok_project_saved_comparison \
  test_tuldok_project_saved_comparison_export \
  test_tuldok_project_saved_evidence_cli \
  test_tuldok_project_saved_products \
  test_tuldok_saved_conditions \
  test_tuldok_saved_switches \
  test_tuldok_select_products \
  test_tuldok_project_result_rows \
  test_tuldok_project_offline_evidence_v1 \
  test_tuldok_project_v1 \
  test_tuldok_project_cli \
  test_tuldok_project_output_tables
python -m unittest \
  test_tuldok_project_snapshot \
  test_tuldok_project_adoption \
  test_tuldok_project_backup \
  test_tuldok_backup_source \
  test_tuldok_relocate_runs \
  test_tuldok_project_offline_export \
  test_tuldok_project_offline_check
```
