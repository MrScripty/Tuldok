# B51 · Follow one case across metrics

## Protocol before implementation

At 53311038 the live CLI can rank several metrics in one call. Only the
first row on each page supplies its trace. For a named scene that changes
rank, following the forecast involves locating the row, then requesting
the appropriate offset on each metric. An offset can change between reads.

Accept a case ID and its full group on the CLI and in Python. Preserve
each position, total, score, trace and producer chain. Find the row past
the first page and in paired regression order. Keep pinned selections and
page-local workspace selection intact. Never substitute another group or
row for a missing measurement. Check stale products and edits.

Repeat on CPU with CUDA hidden and private copies of the B38 projects
and the S3 pilot. Use one CPU and 5 GiB with no swap for clients, with
PostgreSQL 16 on the same host outside that scope. Choose the worst case
on the first declared metric. Retrieve its positions on every metric,
scores, prediction series when present and producer IDs. Compare the old
and new CLI, and direct Python with a new and prepared index per B49.
Give the controls the ID, metric definitions and panel sizes up front.
Use one combined ranking on the old CLI and request extra offsets only
for traces it cannot return in that call. All panels fit one page.
Require identical answers. Run one warmup and eight measured rounds
rotating the four methods, including process launch and output parsing.
Report wall times, call counts and answer sizes. A competitive speed
advantage requires 10% below the fastest control. No human claims.

## Results on 30 December 2026

The [new lookup](../../contracts/script-v1.md#follow-a-named-case-across-rankings)
found the same case on every metric. For validation scene 50 the
endpoint, average and response errors were first, teacher error and
mass drift second, and persistence error fifth. In the [S3 copy](https://github.com/MrScripty/Tuldok/pull/569)
this required three calls at offsets 0, 1 and 4 on the old CLI. One
request now returns all six 48-step series. The base projects have no
traces. One call sufficed on both versions for their small panels.

| Median ms | Old CLI | New CLI | Python, fresh | Python, prepared | CLI stdout bytes, old → new |
| --- | ---: | ---: | ---: | ---: | ---: |
| Byte decoder | 597.38 | 615.21 | 540.99 | 430.92 | 6,446 → 2,429 |
| Character flow | 337.77 | 329.43 | 210.78 | 96.54 | 29,598 → 18,855 |
| Plume world | 269.67 | 271.10 | 202.44 | 95.62 | 28,037 → 15,877 |
| Plume with traces | 832.87 | 293.15 | 214.51 | 103.19 | 141,760 → 84,567 |

All 144 answers including warmups agreed. The S3 median fell 64.8%
from the old CLI. No study met the competitive target. These short
measurements on a shared host include concurrent regression tests.
Small differences between the CLI versions on the original three
projects do not establish a speedup. [Timings and sizes](b51-timing.csv)
include warmup round zero. Sizes count all stdout bytes across calls,
including CLI metadata absent from the purpose-built Python answers.
The ID was supplied. These times exclude discovering it and authoring
the Python reader.

Checked all four results separately through `v1.case_readings`. Then,
one at a time in each disposable project, appended a comment to the
tracked evaluator and flipped the first byte of the largest regular
top-level recipe output. The CLI and Python API refused all eight
changes and returned no rows or trace. Both controls rejected changed
products but returned the previous answer on all four evaluator edits,
including with a fresh index. All repairs restored access to the same
producers. A live result must still correspond to the checkout.

In a separate profile on a8debdc0, the built-in usage log over four
one-CPU calls per study after warmup showed median startup of 249–274 ms,
database waits of 47–72 ms and Git checks of 19–92 ms. Decoder file
verification took 572 ms. Load differed between trials. Do not add
these times to the table or infer savings from their difference.
Next compare repeated reads through an already open project against
Python reusing its interpreter and index, including source changes.

## Reproduction

Use the [B43 restore procedure](b43-shared-cases.md#reproduction) and
53311038 as OLD. For a second invocation restore the S3 pilot bundle,
product archive and dump in a different database and home. It shares a
project ID with the B38 plume project. Relocate and rebind both copies
separately. Give PROJECTS just the three project roots for B38, then
just the root named trace for S3. Use a fresh OUT for each invocation.
Run in the updated checkout on Linux with CPython 3.12, PostgreSQL 16
and CPU dependencies. Keep generated indexes and answers private.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 4 \
  python docs/plans/single-computer-ai-research/b51_replay.py \
  "$OLD" "$PWD" "$PROJECTS" "$OUT" > "$OUT.csv"
PYTHONPATH=.:tests python -m unittest test_tuldok_project_case_inspection \
  test_tuldok_recurring_cases test_tuldok_seed_pairs test_tuldok_project_assessment \
  test_tuldok_project_v1 test_tuldok_project_cli test_tuldok_project_service
```

The private diagnosis-path-2026-12-30 folder retains the fault checks,
source revisions, answers, usage logs, timings and test output.

The first suite run had one error. The new stale-data test asked for
a group the fixture did not declare. It now reads an existing case
before changing the input. All 164 tests passed on a fresh run of
the seven modules in four isolated databases. Ruff and the whitespace
check passed.
