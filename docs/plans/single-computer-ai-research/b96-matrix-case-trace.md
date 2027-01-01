# B96 · Which seed drove the result for this validation case?

## Before changing the reader

A steering comparison found controller losses hidden by case
averages. A researcher can ask the explicit seed reader for a case.
The saved matrix reader already has the observations but refuses
both --case and --follow. The researcher must recover the arm field,
type, settings, benchmark and metric before switching readers.
On cfed813c the B42 panels have 14, 10 and zero mean regressions.
A successful report must be able to show a case that improved too.

Enable the existing named case and follow choices on verified
validation matrices. Preserve the design order and full rankings.
Show the absolute values and signed gaps by seed, retain both
evaluation and training identities, and give each candidate its
own follow selection. Do not read more trees, change a reading
budget, select test results or recompute scores from rounded output.
Test missing, duplicate and excessive IDs, multiple arms, reversed
seeds, a zero-loss candidate, CLI, Python and discovery.

## Timing decision

On the three trusted B42 archives, compare the original explicit
reader with settings discovered by [B93](b93-comparison-guide.md),
the matrix reader and two direct Python controls. One direct control
uses the same discovery, the other starts with prepared settings.
Use the first and last validation IDs in lexical order, supplied to
all routes. Include locating and verifying the corresponding input
trees. Return both run IDs for each arm and seed, metric, direction,
total mean, case ranks and per-seed values and changes. Separately
check following the worst five, including the empty plume result.

Warm each route, then use all 24 permutations in forward and reverse
order. Time in-process reads through encoding the common answer,
excluding writing the control code. Clear the integrity file cache
between calls. Use Python 3.12, four logical CPUs, 4 GiB memory,
no swap, no GPU and no database. Keep the feature for exact answers
and removal of manual reconstruction without extra reads. Report a
competitive timing win only for a median at least 10% below the
fastest control on both passes per project.

## What the researcher can see

The [matrix command](../../contracts/project-folder.md#recover-a-saved-matrix-comparison)
at e548b3c5 accepts repeated `--case` or `--follow`. The design replaces
six manual choices for these two-arm studies. It supplies the benchmark
when unambiguous, the metric, the arm field and its type and both labels.
The comparison still needs the historical project, the export and the
design path. Keep the inventory digest separately.

For example, the decoder's `asyncio/subprocess.py@679` improved by
0.000711 on average. Loss rose by 0.001221 on seed 17 and fell by
0.002642 on seed 29. It has no regression rank. Follow alone would
miss it. Ask for the case by name to see the disagreement. These are
two fits and give no estimate of how often the effect will repeat.

## Timing result

No project cleared the target. Median milliseconds per two-case answer
after warm-up are below. The explicit reader includes automatic discovery.
The matrix took 9.7% to 27.8% longer than the explicit
reader. The direct controls assume the known B42 layout and
verify the inventory and outputs. They omit the full historical recipe
and design checks. The experiment does not isolate the cost of each check.

| Project | Order | Matrix | Explicit | Direct with discovery | Direct prepared |
| --- | --- | ---: | ---: | ---: | ---: |
| Decoder | Forward | 49.968 | 39.100 | 31.282 | 22.131 |
| Decoder | Reverse | 29.525 | 24.534 | 17.412 | 15.605 |
| Image | Forward | 90.195 | 76.935 | 66.685 | 60.865 |
| Image | Reverse | 47.413 | 42.630 | 34.963 | 36.023 |
| Plume | Forward | 134.744 | 118.788 | 104.728 | 99.330 |
| Plume | Reverse | 132.533 | 120.848 | 107.076 | 103.669 |

The [driver](b96_replay.py) checked all 576 timed answers and
24 warm-ups byte for byte against the direct calculation. Following
regressions returned five, five and zero cases respectively on both
passes. The [observations](b96-times.jsonl) include nanoseconds with
the warm-up first and answer digests. To repeat with the trusted
B42 inputs, put this checkout on `PYTHONPATH` and pass three paths
to the driver in order, the cfed813c checkout, archive parent
(containing each project's `lineage`) and clone parent (containing
each project's `project`). The timings exclude later Git batching,
command startup and time spent choosing arguments.

180 tests passed on the branch. In a separate local integration
with the pending comparison and design changes, all six project and
selection combinations matched the Python answers through CLI JSON.
Plain output included the evaluation and fit IDs. Each request made
the same four score reads and five Git calls as the corresponding
summary. This checks software behavior. We have yet to measure how
quickly a new researcher can identify the relevant case.
