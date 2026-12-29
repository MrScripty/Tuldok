# A28 · Which validation outputs already have a producer?

## Reproduction at 3e70d454

On a fresh W41 motion clone with motion built and transfer missing,
saved_case correctly withholds all comparisons. In the A27 preflight
the current producer was only identifiable through a separate history
query. The two reads can observe different local runs. Use the same
locked inspection to show available producer identities alongside
pending work. Do not claim a file comparison until the entire panel
is ready.

Require a separate field in the full study and counts in its receipt.
Restrict identities to built, committed, current validation products.
Exclude stale, missing, scratch and adopted products, upstream inputs
and omitted final runs. Handle individual benchmark subjects. Keep
the receipt bound to the full report, including changed producers.
Leave complete reports, approved build plans, verification, coverage
and check semantics alone. Exercise partial steps and benchmarks,
changed bytes, a replacement run with identical bytes and an untouched
complete check. Use CPU and disposable PostgreSQL. Verify the live
W41 result against the exported inventory and note with no history
lookup, no execution and one fewer API call in the partial state.

## Results on December 29, 2026

With 1c34f6a4, the [study receipt](../../contracts/script-v1.md)
and its expansion agreed on the fresh 29abc6df clone in both isolated
stores. The full partial report named just steps/motion and exactly
the Git commit and run ID in the local export. The inspection used
the existing product status and passed with history lookup disabled.
The original check and history pair became one check. Both workflows
still require the summary to pin the study. No widening of permissions.

| Built | Files state | Compared files | Compared producers | Pending producers |
| --- | --- | ---: | --- | --- |
| Motion | needs-build | 0 | none | one different run |
| Motion and transfer | matched | 2 | two different runs | omitted |

A separate SHA-256 calculation found all three available CSVs
identical to the originals. Tuldok deliberately withheld the partial
comparison. Pending counts cannot establish that the files match.
The two-state
reader trial stayed on its original code. This change has no measured
effect yet on model interpretation.

The two missing-field tests failed before the change. An HTTP client
test also caught acceptance of pending producer counts on a complete
report. A validation study cannot include final work. A fixture trying
to combine them failed before the read, so the HTTP test uses two
validation targets. The complete receipt keeps its existing format.

Under Python 3.12.3 on private PostgreSQL 16, 87 paired history,
history, case note and replay tests passed. Four agent HTTP tests
passed in the agent environment, including a read-only partial
study. Run the following with tests and the repo on PYTHONPATH,
a private TULDOK_PROJECT_HOME and a disposable TULDOK_DATABASE_URL.

```sh
python -m unittest test_tuldok_project_paired_history test_tuldok_project_history \
  test_tuldok_project_case_notes test_tuldok_project_replay
python -m unittest test_project_study_check.StudyCheck
```

The private agent-jepa-handoff-2026-12-29 archive retains both
exports, the check script and results in the a28 directory. Original
and final runs and exported products matched exactly. The partial
plan's free disk advisory changed by 1 GB. Its work stayed unchanged.
