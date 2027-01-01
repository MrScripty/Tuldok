# B74 · Verify the fits behind a paired comparison

The steering clock study needed a separate input trace and a manual
join to tell which training run produced each score. A receiver
checking the earlier fit of a revised evaluator also needs its
historical settings. The [optional check](../../contracts/project-folder.md#verify-the-inputs-behind-a-seed-comparison)
does this in the same CLI or Python request as the comparison.

## Acceptance on December 30

Started from `bb875a8c`. Used CPython 3.12.3 on CPU with private
PostgreSQL 16 for builds. The comparisons ran offline without a
database. For each copy, `pin` was the retained SHA-256 of its
`products.json`. The export included lineage.

```bash
tu compare-saved-seeds "$project" "$copy" clock --metrics late total masked \
  --arms signal constant clock --limit 1 --expect-inventory "$pin" --json
```

| Export | Evaluation revision | Fit revision | Verified fits |
| --- | --- | --- | ---: |
| Original | f7b8552d | f7b8552d | 32 |
| Independent rebuild | f7b8552d | f7b8552d | 32 |
| Evaluator guard added | 89eb7a08 | f7b8552d | 32 reused |

The first two reports matched independently replayed action costs
and every direct fit ID. All 48 seed differences in each agreed to
1e-12. In the rebuilt checkout we changed only the evaluator to
refuse non-finite states. The plan requested one benchmark and
reused all 32 recipes. The third comparison reported new evaluation
IDs, identical fit records and identical metrics. All 49,152 saved
values matched the second export exactly. The two extra exports add
no new scientific replications.

The following local suites passed 123 tests, including a changed
settings file at an earlier fit revision, incomplete input history,
repeated fit trees, an inventory mismatch between reads, damaged
shared data and CLI/Python parity.

```bash
PYTHONPATH=.:tests python -m unittest test_tuldok_saved_conditions \
  test_tuldok_saved_switches test_tuldok_project_saved_cases \
  test_tuldok_project_saved_products test_tuldok_project_offline_evidence_v1 \
  test_tuldok_project_saved_evidence_cli test_tuldok_project_saved_comparison
```

## Consolidation and repeat checks

PR #643 at `6b76cc8f` supersedes the prototype in PR #651 at
`a79b33f3` on `feat/verified-seed-inputs`. The command above uses the
consolidated reader. Use `--verify-inputs` to inspect the recorded
inputs without a prior digest. Use `--expect-inventory` with a trusted
digest to check identity as well. The prototype's `--verify-fits`
spelling never shipped on main.

Rechecked all three retained exports with the CLI and Python. The
reports agreed exactly within each export. Each matched the earlier
metrics, seed differences, run IDs, benchmark digest, evaluation to
fit mapping and groups of identical fit trees. Each trace covered
64 products. The combined reader hashes each distinct tree once and
bounds historical document reads across revisions. Including the
benchmark audit (`4897f3e8`) and crossed factors (`e81d3bcb`) with
this reader on `4a31febe` in a temporary merge passed 143 tests and
the three export checks.

Repeated the [B72 timing protocol](b72-verified-seeds.md) on two CPU
cores. All 300 answers including warmups matched. All 24 checks of
damaged copies refused. The [recorded times](b74-check.jsonl) give
these medians in milliseconds.

| Study | Separate | Combined | Direct | Direct parallel |
| --- | ---: | ---: | ---: | ---: |
| Decoder | 20.467 | 20.035 | 20.519 | 13.525 |
| Image | 32.048 | 32.652 | 33.062 | 25.084 |
| Plume | 55.135 | 52.291 | 44.620 | 46.510 |

All three missed the target against the faster direct reader.
Profiling the earlier `fa2c93ab` implementation showed six Git calls
per comparison. They accounted for 38–41 ms of 63–81 ms under the
profiler. Measure historical lookup separately before changing it.
These profiled durations are separate from the timing series.

**Limits.** The reader checks recorded inputs, direct recipe
declarations and resolved settings. It leaves `fit_lineage_verified`
false because matching files cannot establish what training actually
consumed. It cannot prove historical source equivalence, independence
or authorship. Different log files can hide matching weights from
whole-tree comparison. Check weight files separately when that matters.
