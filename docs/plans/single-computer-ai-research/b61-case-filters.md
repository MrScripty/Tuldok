# B61 · Keep every condition when ranking cases

In a JEPA pilot, asking for turning plumes at update 8 silently
discarded the update filter. At 2de61efd this command returned cases
from four updates. The first result came from update 0.

```bash
python -m tuldok_project cases "$project" test --subject jepa-s307-t311 \
  --metric field_forecast --show-metric raw_forecast --follow \
  --group update=8 --group future=turn --limit 2 --json
```

The old summary counted 16 measurements with mean relative error
0.803137. The [intersection](../../contracts/script-v1.md#filter-cases-by-several-conditions)
contains four measurements with mean 0.645236. Reversing the flags
previously selected eight observations including both futures.
The study analysis reads the original arrays separately.

The new query keeps full case identities, including remaining labels.
It calculates a summary for combined filters using the same statistics
as import, before pagination. This brings the matching values into
Python for the requested metrics. Single filters and the overall
summary still use stored statistics. No new combinations are stored.
Repeated keys are invalid. The separate results command refuses
multiple filters because it reads stored summaries only.

## Verification on 30 December 2026

On PostgreSQL 16 and Python 3.12 the regression fixture failed on
the old CLI. It covers three keys, update 8 versus 80, unavailable
values, an empty intersection, extra rankings and baseline counts.
Run against a disposable cluster with TULDOK_DATABASE_URL set.

```bash
PYTHONPATH=.:tests python -m unittest test_tuldok_project_case_inspection
```

For the 72-fit timeline, repeat the command with jepa-s97-t71, limit
five, each of eight updates and each of two futures. Repeat again
replacing the extra column and follow flag with
`--baseline jepa-s97-t97 --rank regression`. Read the two exported
results files directly, filter the update and future fields, and sort
by descending error or candidate minus baseline, then case ID. All
32 pages matched the scores, means, medians, totals and order. We
checked 160 visible rows, including edge-error positions on the value
pages and win, loss, tie and missing counts over all 64 families on
the change pages. Repeating the check returned identical JSON.
Private evidence is under case-filters-2026-12-30. The test sets no
speed target and measures no human time.
