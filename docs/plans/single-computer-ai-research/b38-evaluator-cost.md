# B38 · What does a fresh evaluator request spend time on?

## Diagnostic protocol

Use ef1c07a9 and previously recovered B37 decoder, character-flow
and plume studies. First collect fresh CPU profiles for a single
edit, increasing the worst-case ranking from three to five, and for
an immediate no-work request. Capture function counts and elapsed
times for validation, process startup, dependency checks, file
verification, Git, SQL and waiting for trainer commands. Distinguish
nested elapsed costs and profiling overhead from performance evidence.
Do not relax file checks or accept a stale producer to save time.

Run each study with CPU affinity 4, CUDA hidden, 4 GiB group ceiling,
one math thread, isolated PostgreSQL 16, same physical host and local
files. The only managed launches permitted are new evaluator runs.
Use the measurements to choose a change and fix comparison criteria
before implementation. Keep all measurements separate from B37.

## Diagnostic and comparison fixed before the reader change

In the decoder profile the CLI waited 13.258 s for evaluator launch
and exit. Product tree checks took 0.442 s in total. A fresh no-work
request still spent 0.449 s on trees. The image and plume profiles
spent 4.026 and 3.696 s waiting. These waits cover child execution.
Do not add inclusive profile timings together. The first check of
each product is intentionally a full read inside a fresh process.

[B2](plan.md#b2--inspect-ranked-cases-directly-from-a-terminal) already
lets a researcher rank one metric without launching inference. For
the five worst cases, what happened on the other outcomes of the
same subject? Independently sorted pages do not answer this question.
Use one current verified evaluation. Pair by case and full group,
preserve the primary ranking, label missing and unavailable readings
and check the run behind every metric. Do not alter service contracts.

Time three routes from process launch through parsed JSON and assembly
of the same ordered readings. Compare the original fresh CLI cases
plus one values call if needed, a single fresh CLI case request with
the other metrics alongside, and direct Python given the result file,
its expected digest and run IDs. Include the digest check on direct.
Use the first declared metric and all others in declaration order,
five rows. Require identical values, ranks, keys and producer IDs
and no new runs. Preserve the ordinary page including its prediction
trace. Confirm the local Python API matches the CLI.

Use all six permutations of the three routes once per study after one
warmup each. Require a median at least 10% below the original workflow
to claim faster lookup. Check separately against direct Python using
the same margin. Byte decoder is a single-outcome control. Flag over
10% slower than the original here. Report all misses. Do not equate
timing with researcher usability. The direct control has no automatic
checkout or upstream verification. The two CLI commands can see
different evaluations if another build publishes between calls.

## Results on December 29, 2026

[Raw elapsed milliseconds](b38-timing.json) from a Core Ultra 9 275HX
on Linux, Python 3.12.3 with bytecode writes disabled and PostgreSQL
16.15. The original was a clean export of ef1c07a9. Both versions
used the same projects, database socket and Python environment.
The host was shared, including regression tests on CPUs 6 and 8.

| Validation study | Metrics | Original median ms | Combined median ms | Direct median ms | Less time vs original |
| --- | ---: | ---: | ---: | ---: | ---: |
| Byte decoder | 1 | 961.27 | 959.63 | 27.96 | 0.2% |
| Character flow | 7 | 1023.58 | 590.46 | 25.98 | 42.3% |
| Plume world | 6 | 1019.48 | 591.35 | 30.23 | 42.0% |

Both multi-metric lookups cleared 10%. The decoder single-command
control met the regression bound. The direct script was fastest on
every project. It checked the digest of a known results file with
the producer IDs supplied. It did not resolve a checkout, identify the
producer, verify the upstream products or supply traces. The two-command
control's second read fetched the whole small panel. This result
describes the cost of a specific terminal workflow on these projects.

All 54 timed responses matched on the three producer IDs, the top
five cases and all requested readings. Each combined response matched
the Python API. Removing the new fields recovered the original page
including its first trace. Run lists and products stayed unchanged.
These panels have no repeated groups. Tests cover shuffled readings,
repeated IDs, missing rows, zero, an unavailable measurement and a
metric detached from its producer.

### A diagnostic example

On the pilot plume model, scene 50 had the largest endpoint error
(92.14%). Scene 54 ranked third (82.85%) but had the largest mass
drift of all 12 scenes (96.05%). Checked the displayed endpoint,
maximum mass drift and teacher-forced errors of the top five directly
against the two futures and 48 steps in curves.npz. All 15 matched
exactly. These are descriptive validation examples from one fit.

### Reproduction

Use the three recovered CPU projects from the private
evaluator-cost-2026-12-29 archive. It holds both profiles per project,
the code edits, raw controls, plan checks, test logs, a local database
dump and the curve verifier. A second import using the original file
locations reopened all three pages with no pending work. Keep paths
and the database private. Use a separate source export in ORIGINAL
and set TULDOK_DATABASE_URL and TULDOK_PROJECT_HOME for this profile.

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4 \
  "$CPU" -m scripts.benchmark_case_readings "$ORIGINAL" "$PROJECTS" "$OUT"
```

All 110 case inspection, result, Python v1 and CLI tests passed.
Five focused tests passed after adding the timing checks and a
same-size change to a producer's weights. Ruff passed.
