# B54 · Does asking for more metrics repeat the same checks?

The seven image rankings needed seven lookups of the same training
history. A request now reads the requested summaries in one query
and looks up the checked producers once. Each metric keeps its own
ranking, counts, comparison and trace. The [reader](../../../tuldok_project/case_inspection.py)
discards the shared data after the request. Removing one linked
summary invalidates the result at the next check, including on the
same open project.

## Decision before implementation

Compare 9fc1c37e to this branch on the three [B38](b38-evaluator-cost.md)
studies. Require identical answers and fewer database calls for seven
metrics, with one summary and one checkpoint lookup on this fixture.
Require unchanged call counts on one metric. Target at least 10% lower
median time on the seven image rankings. Flag slowdowns above 10%.
Require 10% less time than the faster Python control for a competitive
win. Keep the same checkout, integrity and producer checks.

## Results on 30 December 2026

| Study | Metrics | Database calls before → after | Median ms before → after | Repeat ms before → after |
| --- | ---: | ---: | ---: | ---: |
| Decoder | 1 | 22 → 22 | 24.24 → 25.55 | 34.78 → 29.07 |
| Character flow | 7 | 40 → 28 | 30.19 → 25.55 | 51.10 → 46.39 |
| Plume world | 6 | 37 → 27 | 32.40 → 29.51 | 35.72 → 36.32 |

The image median fell 15.4% and then 9.2%. The new reader won 15
of 24 rounds and 13 of 24 on repeat. The second series ran the tasks
in reverse order on a shared workstation after the first series
showed substantial variability. Even the decoder, which has only one
metric, changed direction. No task crossed the slowdown threshold.
The reduction in database calls is verified. The speed target remains
open. Each single-metric check took 22 calls on both versions. These
counts cover warmed calls through psycopg Connection.execute, including
project open and close. More than one generation of checkpoint
continuation can require extra history queries.

Prepared Python medians for all metrics were 0.605–1.101 ms across
the two series. Python rebuilding the index took 6.34–10.71 ms.
Both won on speed. Both also returned old scores after an evaluator
edit. Tuldok refused all three edits and all three same-length
result mutations with modification times restored. The direct
readers rejected the three result mutations. Each repair restored
the answer. A follow-up tested source detection separately.

All 1,200 timed answers including warmups agreed on the worst five
cases per metric, scores, shared positions and producer IDs. The
three studies have no prediction traces. Full API payloads matched
in separate old and new calls. No training ran here.

## What if Python also checks for source edits?

After the main comparison we gave the prepared reader the recorded
source paths for each of the three producers, grouped by their two Git
revisions. It checked staged paths against HEAD and ran a literal-path
Git diff against each producing commit before checking the output
trees. All nine changes to evaluator, trainer or dataset source were
refused by this reader and Tuldok. All repairs restored the results.
The original prepared reader returned old scores on every edit.

| Study | Prepared Python | With Git checks | Updated API |
| --- | ---: | ---: | ---: |
| Decoder | 0.63 | 11.89 | 25.93 |
| Character flow | 0.85 | 12.32 | 28.77 |
| Plume world | 0.80 | 6.78 | 20.24 |

These exploratory medians in milliseconds cover four cycles of all
six method orders after one warmup. All 225 timed answers matched.
The first attempt at this comparison stopped on a stale image result
because the timing script iterated over an unavailable overlap.
We fixed the extraction and reran all three tasks. The time gap
survived source checking on these projects. The prepared index still
assumed unchanged run selection, definitions and environment. Measure
the cost of checking those assumptions separately before recommending
either path. The private archive includes both attempts.

## Reproduction

Use [B43 relocation](b43-shared-cases.md#reproduction) on disposable
copies, PostgreSQL 16, Python 3.12 and one CPU with a 5 GiB client
limit, swap disabled and CUDA hidden. Refresh each copied Git index
with `git update-index --refresh` and check the staged entries stay
identical. Use the [B52 runner](https://github.com/MrScripty/Tuldok/blob/8418685d5b3c71108be456ef5193457de24ac9c2/docs/plans/single-computer-ai-research/b52_replay.py)
next to [b43_replay.py](b43_replay.py). Supply the original and
updated source directories, the project's folder and a new output
path. For the single-metric control insert
`metrics = dict(list(metrics.items())[:1])` after reading the metrics
in worker. Use all metrics first, then one, in table order. Reverse
both loops for the repeat.

The [measurements](b54-metric-reads.csv) include one first request
per persistent worker in round zero. Exclude it from medians. Each
remaining round uses a different permutation of the four methods.
The order column uses the first letter of each method. Times are
milliseconds inside workers, excluding process startup and transport.
Private copies of the protocol, scripts, audit, fault logs and raw
measurements are in metric-reads-2026-12-30.

All 194 tests below passed on a separate disposable database.
A disposable integration check also passed 30 case inspection tests
with [case location](https://github.com/MrScripty/Tuldok/pull/570)
and [trace decoding](https://github.com/MrScripty/Tuldok/pull/571)
after retaining the location argument in the page reader and its caller.

```sh
PYTHONPATH=.:tests python -m unittest test_tuldok_project_case_inspection \
  test_tuldok_project_reporting_v1 test_tuldok_recurring_cases test_tuldok_seed_pairs \
  test_tuldok_project_result_rows test_tuldok_project_assessment test_tuldok_project_v1 \
  test_tuldok_project_service
```
