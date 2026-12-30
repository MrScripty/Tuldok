# B60 · What does keeping settings in their own files cost?

## Decision before measurement

At d96dfbd2, comparing a saved seed panel reads the recipe definitions
in groups, then launches a separate Git lookup and read for each
settings file. The benchmark and recipes also locate the same checkout
twice. Measure the effect on a complete diagnosis. Keep exact commit,
project ID, regular file, individual size, combined byte and execution
checks. Detect checkout edits by reading only the historical version.
Do not save a process-wide cache.

Clone the three [B36](b36-repeated-losses.md) validation pilots.
Move each selected recipe's settings to its own JSON file relative
to the code root. Commit, build the studies on CPU at seeds 17 and 29
and export with lineage. Compare every measurement with the original
inline study. Verify all archived products and require an empty repeat
build. No new model selection. Treat the two layouts as replays of
the same experiment.

Measure compare_saved_seeds with limit 200 on NLL, energy and
endpoint using each layout. Require the same complete report before
and after the change on each export. Include one warmup and 24 timed
calls in one interpreter per reader, pin to one CPU with CUDA hidden,
alternate reader order and repeat in reverse study order. Record
Git calls separately. Target at least 20% lower median on each
external panel with no inline regression above 10% in either series.
Compare against direct Python given prepared trusted settings and
verified file capture. Require 10% less time than the faster applicable
control for a competitive gain. Report that comparison separately.

Also read the 72 recipes of the JEPA starting teacher grid twice,
once as committed and once with only the settings externalized in
a private child commit. Compare every normalized run, the number of
Git calls and reader times. This is a recipe lookup test only.
Never relabel the JEPA scores or attribute a fit to this child commit.
Require fewer than 12 Git calls and at least a 3x speedup on the
external grid. Check missing, linked, invalid and repeated paths,
changes after checkout, exact budget and over-budget refusals.

## Intermediate result and follow-up

At c2644ba3, external median times fell by 34–39% across both series
and JEPA external lookup fell from 149 Git calls to nine. Inline plume
time rose from 20.47 to 22.72 ms in the first series (11.0%) and
from 20.70 to 21.34 in the repeat (3.1%). The first series missed the
10% ceiling. Both readers still located the same project twice.

Keep the original criteria and repeat both series against d96dfbd2
after reusing the exact project location from the verified benchmark.
Require a single repository discovery for each single-commit panel.
Retain both sets of timings. Rehearsals on other cores may affect
wall times. One decoder qualification is running on a separate core.

## Results on 30 December 2026

Rebuilt the three CPU pilots at d96dfbd2 using external settings.
Four fits and four evaluations per project plus the three datasets
gave 27 verified products. The repeat builds ran nothing. All 696
measurement rows matched the corresponding original rows, including
128 decoder, 280 image and 288 plume observations. The new commits
are 83c6e23, 0d976c9 and 4aad4f5 respectively.

Median milliseconds on CPU 12. Each pair of Tuldok readings compares
d96dfbd2 with db6aa95b. The Python column pools the two direct control
calls made in each round. The JEPA rows time only the 72 recipe reads,
including location and validation, at 593e6c6 and its child be10266.

| Project and layout | Before | After | Python | Before again | After again | Python again |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder inline | 19.69 | 16.25 | 0.67 | 19.14 | 16.52 | 0.62 |
| Decoder files | 38.75 | 21.87 | 0.63 | 40.30 | 21.68 | 0.60 |
| Images inline | 18.17 | 17.38 | 0.61 | 20.87 | 17.55 | 0.55 |
| Images files | 39.71 | 22.61 | 0.75 | 39.74 | 22.61 | 0.63 |
| Plume inline | 21.36 | 20.19 | 1.55 | 20.49 | 18.58 | 1.17 |
| Plume files | 40.39 | 23.06 | 1.48 | 40.76 | 25.10 | 1.31 |
| JEPA inline | 20.34 | 20.95 | — | 19.10 | 19.05 | — |
| JEPA files | 373.07 | 38.37 | — | 374.22 | 37.91 | — |

Both series met the internal criteria. The Git counts fell from
15 to eight per four-file panel, seven to six for inline panels
and 149 to nine for the external JEPA grid. The two JEPA layouts
returned identical normalized runs. All timed reports matched the
warmup on their own export, including full run identities. Direct
Python still won every comparison with a control. It consumed the
verified result trees with prepared settings and computed matching
case losses, directions, counts and run IDs. It skipped historical
validation. No competitive win or human time saving is established.

## Reproduction

Use the private historical-settings-2026-12-30 archive and B36
study bundles. The former contains the external commits, lineage
exports, raw nanosecond measurements, scripts and test logs. Check
both checksum lists before starting. Clone each layout separately.
Use Python 3.12.3 with the pinned CPU environments. For a new build
run external.py on a fresh inline clone with its benchmark name,
commit code and project, and follow build.sh with isolated storage,
PostgreSQL 16, CPUs 4 and 6, one thread per library, 5 GiB without
swap and CUDA hidden. Allow for concurrent work on other cores.

For the offline reader use a fresh lab with source/PROJECT for the
external clone and source/PROJECT-inline for the B36 clone. Use
jepa for the additional project, cloning both revisions from
jepa-layout.bundle. Put the original tuldok_project package in lab,
the changed checkout in lab/app and set PYTHONPATH to that checkout.
Set lab, out and data to the lab, private archive copy and B36 folders.
Run timing.py with series then repeat, pinned to CPU 12, with an
unavailable database. The script gives the baseline package priority
only in its own worker. The JEPA task includes constructing the
revision handle in both workers. Summarize with summarize.py.
The initial.py script covers the first change before location reuse.

After the naming adjustment at 7ed94c88, CLI JSON and Python still
matched every recorded report digest. The branch passed 169 tests.
An unpublished combination with 52b8a83c, 75034456, 4753650e and
18dea1ea passed 184 overlapping tests, including multiple metrics
and input links. The first integration CLI harness omitted the
benchmark argument. Correcting its argument list restored parity.
The original B36 and JEPA archives passed both checksum checks.

After #583 merged at 38bb8a35, combining that revision with the
same five branches passed 219 tests, including the case inspection
suite. The CLI and report digest checks still passed on that tree.
