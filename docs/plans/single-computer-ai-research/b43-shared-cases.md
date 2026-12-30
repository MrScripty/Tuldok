# B43 · Which cases appear high on several rankings?

## Before implementation

[B38](b38-evaluator-cost.md) ranks by one metric, then finds other
values for the same cases. That cannot find a case outside the first
page which ranks high on two other metrics. At 80a4d6b5 a fresh
decoder profile spent 0.416 s checking product trees. Repeating the
command also repeats Git and database checks and Python imports.

Rank each requested metric separately in one checked project read.
Use independent traces, direction, summary and missing-value handling
per page. Match overlap by case and full group on the visible pages.
Exclude unavailable readings. Report one-based positions including
offset with deterministic tie ordering. Suppress overlap on an
incomplete request. Preserve single-page and comparison results.

Use the three B38 validation studies in a fresh local PostgreSQL 16
profile and relocated storage with CUDA hidden. Ask for the first
five rows of every metric in declaration order, using subject baseline.
Require exact equality to separate CLI reads for every page, including
lineage and traces. Check local Python parity. Independently calculate
all rankings and intersections from the results files. Change one byte
of a fit on a private copy per project and require refusal. Check
every original producer again and require no new launches.

Compare fresh processes running separate current CLI calls, the new
combined call and direct Python starting from a trusted run index.
Include finding the current subject and its input graph, checking the
three full product trees, ranking, matching cases and encoding results.
Give Python the same tree digest code, plus a prepared index with
current flags, run links and expected hashes. Exclude registration.
It can trust the checkout and assume complete ungrouped numeric panels.
Give all methods the same study, subject, metric IDs and page size.
Include package imports with warm Linux and Python bytecode caches.
Use one warmup per method then all six orders on CPU 4, one math
thread, no swap and a 4 GiB ceiling. Keep the one-metric decoder
as a control. Require at least 2x lower median elapsed time than
separate calls on both multi-outcome studies and no more than 10%
overhead on the decoder. Report a competitive advantage only for at
least 10% less time than the fastest alternative. Report every miss.
These are automated diagnosis times on the CPU pilot projects.

Also time the strongest existing single-request shortcut. On these
small complete panels, --show-metric with a limit of 50 can retrieve
every row once, then Python can sort each outcome. This route lacks
individual traces for the other rankings. Include it for the common
numerical answer. Rotate its position through the three-method orders
twice at the beginning, twice in the middle and twice at the end.

## Results on December 30, 2026

The [independent rankings](../../contracts/script-v1.md#find-cases-that-rank-high-on-several-outcomes)
matched every separate CLI page, including the selected case, trace
and producer history. Python matched all three CLI reports. Across
the [recorded rounds](b43-timing.csv) all 84 numerical answers agreed,
including warmups. The direct index included 13 runs per project.
The three current trees were verified for each diagnosis. Each
project retained the same 13 runs and three current products.

| Median ms | Metrics | Separate CLI | All rows then sort | Combined CLI | Direct index |
| --- | ---: | ---: | ---: | ---: | ---: |
| Byte decoder | 1 | 564.89 | 566.44 | 572.47 | 421.19 |
| Character flow | 7 | 2,126.69 | 309.26 | 317.49 | 85.82 |
| Plume world | 6 | 1,583.96 | 257.48 | 274.62 | 94.56 |

The combined CLI was 6.70x and 5.77x faster than repeated CLI calls.
The decoder took 1.3% longer using the same single-metric command.
All three met the internal thresholds. The combined CLI took
2.7% and 6.7% longer than the one-request shortcut on images and plumes.
The direct index won every project. No competitive timing win.
The shortcut requires every case to fit in one page and returns one
prediction trace. The combined reader can page larger panels. Other
regression suites ran on CPU 8 during part of the comparison.

Scene 50 and scene 54 ranked in the first five on all six plume
metrics. Scene 99 appeared on the average, persistence and teacher
pages despite missing the endpoint page. The image pages shared
all ten class IDs across at least two metrics. No class appeared
on all seven pages. Page overlap depends on panel size and cutoff.

A same-size change in each evaluation, dataset and recipe on each
project stopped both interfaces. All nine repairs restored the same
answer. No refusal identified the affected run by ID. Follow up on
the guidance a researcher receives before launching another fit.

### Reproduction

Restore the private B38 projects and products into a disposable
PostgreSQL 16 profile. For a new root use relocate-runs followed by
open --rebind on each copy. Use 80a4d6b5 for OLD and the updated
checkout for NEW. Keep the projects, indexes and logs private.
The diagnosis-latency-2026-12-30 directory holds the restored path
checks, profiles, original and updated results, index generation,
fault test, timings and test logs. Use CPython 3.12.3 on Linux.

```bash
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
unset PYTHONDONTWRITEBYTECODE
mkdir "$OUT"
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4 \
  python docs/plans/single-computer-ai-research/b43_replay.py "$OLD" "$NEW" "$PROJECTS" "$OUT"
PYTHONPATH=.:tests python -m unittest -v test_tuldok_project_case_inspection \
  test_tuldok_recurring_cases test_tuldok_seed_pairs test_tuldok_project_assessment \
  test_tuldok_project_v1 test_tuldok_project_cli test_tuldok_project_service
```

All 163 tests passed. Ruff and the whitespace check passed.
