# B41 · Diagnose regressions from the original recipe settings

## Before changing the reader

At c48fbd81 all three B36 exports fail on the first subject with
“Expected an integer and a named arm.” The decoder uses window 0
or 32, the image generator uses gated false or true and the plume
model uses scatter false or true. The string-arm W19 JEPA test works.

Keep text as the default. Offer an explicit type on both saved seed
and condition comparisons. Never equate booleans with integers,
floats or strings. Keep labels as strings in reports and record any
non-default type. Preserve every check on roster completeness,
historical settings, repeated observations and changed products.

Use private clones of the three B36 bundles, existing outputs and
no database, builds or GPU. Check all directed validation metrics
and both seeds against an independent reading of the raw results
with arms assigned by the original study designs. Compare producer
IDs, weighted means, signs, counts, ordering and omission ranges.
Require exact keys and agreement to 1e-10 on scores. Verify CLI and
Python agreement and unchanged output on the W19 sharp comparison.
These are automated correctness checks on CPU pilots. No inference
about human effort, GPU training or speed follows.

## Results on 30 December 2026

The [saved readers](../../contracts/project-folder.md#compare-saved-seeds-offline)
at 2e7a7d76 and a5eef2e8 agreed with direct Python on all 13 directed
metrics. For each run we read the raw results named by the original
[B36](b36-repeated-losses.md) inventory. We used the known subject
names and seeds 17 and 29 independently of recipe settings. These
validation panels have one row per case per metric. Both passes
matched the 12 evaluation IDs, per-arm and paired means by seed,
counts, ordering, signs and leave-one-out ranges. CLI JSON matched
the Python API. The two passes produced byte-identical reports.
W19's text comparison matched the original CLI bytes at c48fbd81.

| Question on the CPU pilots | Mean candidate minus baseline | Cases worse on average | Worse on both seeds |
| --- | ---: | ---: | ---: |
| Decoder, local vs full attention, loss | −0.00018636 | 14/32 | 2/32 |
| Flow, gate vs addition, energy | +0.00003795 | 10/10 | 6/10 |
| Plume, scatter vs gather, endpoint | −0.02448403 | 0/12 | 0/12 |

All three scores favor lower values. For the decoder the mean changed
sign when we dropped one seed but stayed negative after dropping any
one window. The second-largest mean regression was worse on just one
seed. On flow, ten classes lost on average and four of those switched
direction across seeds. Ranking mean losses alone can overstate how
often a symptom recurs. These are short validation fits. Keep the
substantive [GPU studies](../../research/studies.md) separate.

### Repeat offline

Clone each B36 study.bundle into its original project name under a
new folder. Use the corresponding outputs directory and the examples
in the contract. The private failure-diagnosis-2026-12-30 archive
retains the independent check, original failures, both sets of reports
and the W19 comparison. Run check.py from an empty directory with
the new parent and the B36 archive as its two arguments. Put the
application checkout on PYTHONPATH. The repeat used Python 3.12.3 on
CPU 6, one math thread, 4 GiB, no swap, CUDA hidden and a nonexistent
database socket. Neither pass ran inference or updated a fit.

At 2e7a7d76 the eight suites below passed 115 tests on a disposable
PostgreSQL 16 cluster. After improving the guidance on type mismatch,
all 18 saved condition and seed tests passed with the database
unreachable at a5eef2e8. Ruff passed on all four edited Python files.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
python -m unittest -v test_tuldok_saved_conditions test_tuldok_project_saved_cases \
  test_tuldok_project_saved_products test_tuldok_project_saved_comparison \
  test_tuldok_project_saved_comparison_export test_saved_comparison_shared_batch \
  test_tuldok_project_v1 test_tuldok_project_cli
```
