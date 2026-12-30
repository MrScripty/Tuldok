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
