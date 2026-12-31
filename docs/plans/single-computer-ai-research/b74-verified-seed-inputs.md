# B74 · Verify the fits behind a paired comparison

The steering clock study needed a separate input trace and a manual
join to tell which training run produced each score. A receiver
checking the earlier fit of a revised evaluator also needs its
historical settings. The [optional check](../../contracts/project-folder.md#verify-the-fits-behind-a-seed-comparison)
does this in the same CLI or Python request as the comparison.

## Acceptance on December 30

Started from `bb875a8c`. Used CPython 3.12.3 on CPU with private
PostgreSQL 16 for builds. The comparisons ran offline without a
database. For each copy, `pin` was the retained SHA-256 of its
`products.json`. The export included lineage.

```bash
tu compare-saved-seeds "$project" "$copy" clock --metrics late total masked \
  --arms signal constant clock --limit 1 --verify-fits "$pin" --json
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

The following local suites passed 120 tests, including a changed
settings file at an earlier fit revision, incomplete input history,
repeated fit trees, an inventory mismatch between reads, damaged
shared data and CLI/Python parity.

```bash
PYTHONPATH=.:tests python -m unittest test_tuldok_saved_conditions \
  test_tuldok_saved_switches test_tuldok_project_saved_cases \
  test_tuldok_project_saved_products test_tuldok_project_offline_evidence_v1 \
  test_tuldok_project_saved_evidence_cli test_tuldok_project_saved_comparison
```

**Limits.** The optional check reads the scored outputs again during
the full input trace. It compares direct recipe declarations and
resolved settings at the two commits. It does not audit historical
source equivalence, prove independence or authenticate the author.
Different log files can hide matching weights from whole-tree
comparison. A receiver should retain a trusted inventory digest and
check the relevant weight files separately when that matters.
