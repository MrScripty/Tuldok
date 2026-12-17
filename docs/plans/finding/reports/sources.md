# Source review and clean handoffs

The [planned source test](../plan.md#review-python-sources-once)
passed on both tasks. Clean handoff initially failed for Lab.
The two outcomes measure different things.

## Which files do the commands use?

At af9bdbac the optional preview exactly matched the two previous
authors' declarations and the files observed in separate clean
clones. Each baseline and validation command opened the same set
for its task. The four outputs matched the original standalone
artifacts byte for byte. No extra or missing project files.

| Task | Local files opened | Suggested | Prior manually named paths per trial | New manually named paths per trial |
| --- | ---: | ---: | ---: | ---: |
| Digits | 1 | 1 | 0 | 0 |
| Lab | 10 | 10 | 9 | 0 |

The one Digits file was digits.py. Lab included two package
initializers, five experiment modules, the bench results module,
the native case definitions and the JSON protocol. The import
inside a function is statically named. Dynamic imports and other
ways of building configuration paths remain review items. This
sample cannot estimate coverage for arbitrary Python programs.

The observer used [source_check.py](../source_check.py) with
the assigned CPU, -B and one thread, in cache-free clones of
d1ff231 and d7eee9cdd. Run it from the code root with the task
(digits or lab), stage (baseline or validation) and a new absolute
output path outside the tree. Supply DATA and tu as in the
[harness](../README.md). The observer runs only those trusted
validation commands under a Python open hook. This checks existing
project files seen through Python. Native reads, subprocesses and
other branches can escape observation. The product preview only
reads syntax. The first audit also logged two post-finish calls
per old profile. Exclude them from author sessions.

## Independent use

Fresh GPT-6.2 Sol Low authors received the [same brief](../adopt.md),
standalone revisions, inputs, CPU environments and budgets as the
[previous adoption](adopt.md). Neither received instructions about
the new operation. Both ran sources once, inspected the suggestions
and reused the list unchanged for both trials. No adapter code,
manual additions or changed science. Both pairs of exploratory
outputs matched their Git rebuilds. No final scoring.

| Task | Setup s | Baseline s | Second s | Verified s | Finish s | Timed s | CPU s | Clean recipient |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Digits | 1.97 | 20.53 | 25.38 | 41.68 | 70.11 | 6.28 | 4.58 | Matched |
| Lab | 2.74 | 31.14 | 32.23 | 47.60 | 76.13 | 8.66 | 7.36 | Refused |

Clocks start after setup. Timed commands overlap elapsed work.
CPU sums timed user and system seconds. Sessions overlap with
other work. No usage totals or wait deductions. One author per
task at each revision cannot establish a timing advantage.

* Digits 156c0f9 → 26f44a2 → c97b3a7. A preview before the manifest
  commit failed. The author recovered by committing and repeating.
  The success message pointed to --recover. The author chose
  check-trials from the guide. They also used cmp after observing
  different hashes for a product directory and its single CSV.
  Five neighbors scored 349/360, centroid 333 and majority 34.
  The paired result still had 18 gains and two losses.
* Lab 30b076717 → da90a943e → 3f79f3515. Both validation gaps
  narrowed. Neither reached .001. All eight discrete controls
  passed. The author copied the portable receipt into the root
  of project/. Two local replays matched with zero work. A clean
  profile refused the unrecognized entry before any build.
  Count this as a failed handoff even though the author finished.

## Recovery

The existing attachment shortcut compared definitions and
results but skipped unexpected entries. The [shared root rule](../../../decisions/project-source-review.md)
at 0d5bf6c5 catches the same misplaced receipt on both profiles.
The receipt writer now refuses that destination before a build.
The trial footer shows how to preview a comparison after committing
the project files and keeping the private data local.

In a separate Lab clone a71b9c1ce moved the identical receipt
beside the project and changed three commands in REPLAY.md.
No other edits. Recipient checks used fresh databases, product
stores and copies of the data at new paths. Neither corrupted
copy produced a run. Both valid pairs matched the standalone
outputs byte for byte. Unchanged repeats needed zero jobs.

| Checkout | Comparison and control runs | Rebuild s | Repeat s |
| --- | --- | ---: | ---: |
| Digits c97b3a7 | 2009b835 and 551410f9 | 1.81 | 0.47 |
| Lab a71b9c1ce after repair | acc0e43f and abd372ba | 3.12 | 0.75 |

The observer made separate disposable commits and planned the
two targets after each. An unrelated new Python file scheduled
zero jobs in each clone. Adding a newline to digits.py scheduled
both Digits steps. Changing surrogate/bench/results.py or
scripts/shear_wave_protocol.json individually scheduled both
Lab steps. Returning to the delivered revisions scheduled none.
These were plan inspections only. Run lists were unchanged.

## Fresh Lab repeat

At 0d5bf6c5 a third new Sol Low author started from 30b076717,
committed d9a1fc398 and delivered 594dd3b7a. They reviewed the
ten suggestions once, kept the receipt beside project/ and
checked the folder. No failed evaluations. They still repeated
the source list option, local data, output options and trial IDs.
Setup took 3.08 s. The baseline was ready at 40.39 s and the
second run at 44.72 s. The author marked verification at 73.35 s
and finished at 85.12 s. Timed commands took 10.71 s with 9.42
CPU seconds. This session overlapped a regression suite.

A clean observer needed no corrections. An altered bank was
refused before a job. Runs 69c95594 and cd20ab4f matched the
original standalone outputs in 2.29 s. The 0.55 s repeat scheduled
no jobs. The independent module, protocol and unrelated-file
probes gave the same plans as on the repaired clone.

## Delivery and regression checks

The integrated version e701ece9 exposes file_sha256 for a CSV
and retains content_sha256 for the entire product. Both values
come from the existing verification. Direct paired tables and
replayed tables agreed with the original two receipt entries.
The Digits error counts and the receipt were unchanged.

Each local Git bundle was verified and cloned. The trees matched
the authors' trees. Both full rebuilds used relocated data, only
the two validation commands and compatible local runtimes.
All four files matched and both repeats scheduled zero jobs.

| Local bundle | Revision | Bytes | Comparison and control | Rebuild s | Repeat s |
| --- | --- | ---: | --- | ---: | ---: |
| digits-sources.bundle | c97b3a7 with history | 9,412 | e9a42005 and 9395917a | 2.05 | 0.59 |
| lab-sources.bundle | cc18471ef snapshot of 594dd3b7a | 9,214,051 | 45787843 and 5e4fc16d | 2.88 | 0.78 |

Start at REPLAY.md in each clone. Supply the CPU interpreter and
pinned DATA separately. The Lab snapshot omits older revisions.
Use the source repository for original history. Both bundles are
local only.

Four initial source tests failed on the missing operation. The
139 project, dependency, trial and export checks and 31 CLI and
preview checks passed. Five regression tests exposed the folder
and guidance issues. After correction 218 store, annotation,
comparison, checker and trial tests passed, including 100,000
annotations. A further 55 replay, result, service and script checks
and 16 focused checks passed. Two new table assertions initially
failed on the absent digest. All 21 table and case checks passed.
These sets overlap. The integrated application repeated the
source audit and reassessed 594 shear, 234 transfer, 3,186 wave,
12 text and 1,782 equal-duration statistics with zero differences
at the original tolerances.
All 22 focused checks passed again on the integrated application.
