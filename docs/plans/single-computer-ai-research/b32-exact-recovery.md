# B32 · Return to a known evaluation beyond recent history

## Protocol fixed before execution

Use the archived B25 quick templates for byte decoder, character flow and plume world, CPU only. In independent Git projects per tool, run the original top-one diagnostic, then 16 committed evaluation edits. Show the top two through nine errors first with an extra best-case printout, then without. Leave fit and data alone. Require the same scores, ranked cases and stable declared artifacts across tools. Check actual stage launches.

Return to the original committed source with the original plan ID in hand. Record whether automatic discovery and guarded restoration work at 3e70d454. For the proposed explicit selection require a read-only preview, a verified export, exact restoration of producer IDs, zero pending steps, and unchanged run history. Exercise refusal separately in integration tests.

Rotate tool order across six warm returns per project with a reset to version 17 between returns. Time a fresh process through verification of results and sample files. Exclude source edits, Git commits, cache preparation, preview and follow-up plan checks. Compare with DVC 3.68.0 repro and the B25 direct Python oracle switching preselected directories by symlink. Require at least 10% lower median per study against each comparator separately for a machine-time win. Report every return. This measures recovery with a known ID. It excludes finding the ID, human effort and cold setup.

## Follow-up fixed during the first timing series

The decoder and image timings prompted an installation check. The
checkout and the retained CPU environment's psycopg package had zero
bytecode files. The pip-installed DVC environment had 3,876. The
harness disables writing bytecode while permitting reads. This can
charge one tool for compilation on every invocation.

Keep the original results. Profile a separate restore. Then repeat
all six rotations per study with a new private Python bytecode cache
shared by all three commands. Warm each command by switching back to
version 17, including the verification steps. Keep CPU settings and
the threshold unchanged. Check all outputs, producer IDs and run
histories again. This is an exploratory sensitivity check with the
warm series always second. It cannot separate timing drift from every
effect of caching.

## Results on December 29, 2026

All three original lookups and all three guarded restores missed plan
one at 3e70d454. At d941164c the same automatic requests still refused
and directed the caller to the full plan ID. Explicit selection found
the correct result in one check. Each preview and verified export left
version 17 active. All 36 timed Tuldok returns selected the original
run and left zero build steps. The 19 run records per project stayed
identical. Each tool had run one data stage, one fit and 17 evaluations.
All 17 versions agreed across tools on evaluator bytes, stages, scores,
rankings and stable artifacts. No timed return executed a stage.

[Individual times in seconds](b32-exact-recovery.csv) include each reset
preceding a return within the same series. These are medians in ms.

| Series | Project | Tuldok | DVC | Direct Python |
| --- | --- | ---: | ---: | ---: |
| Original | Byte decoder | 874.78 | 774.54 | 16.99 |
| Original | Character flow | 884.36 | 708.27 | 16.39 |
| Original | Plume world | 794.02 | 665.47 | 20.43 |
| Warm bytecode | Byte decoder | 266.22 | 560.75 | 12.27 |
| Warm bytecode | Character flow | 378.77 | 581.33 | 13.67 |
| Warm bytecode | Plume world | 394.19 | 749.40 | 22.55 |

Tuldok missed both original speed targets in every study. A separate
profile of restoring an already selected decoder run spent 384 of
690 ms compiling Python. With bytecode warmed for everyone, Tuldok took
52.5%, 34.8% and 47.4% less time than DVC respectively. The prepared
direct path won every median. It requires the caller to map the source
to the right directory and omits the dependency and provenance checks.
Measure installation state alongside process startup in future comparisons.
These measurements establish neither a general speed lead nor researcher
time saved.

The inspect-only MCP research list stayed byte-identical at 14 tools
and 7,837 bytes. Adding evaluation tools yielded 25 tools at 16,059
bytes, up 79. These counts use compact sorted UTF-8 JSON over name,
description and input schema. The optional selector adds no new operation
or write scope. It is available on the existing matching_cases read.
Restoration remains a local CLI write.

## Reproduction

The private library entry `plan-recovery-2026-12-29` retains the quick
projects, 9 Git bundles, both source trees, controls, output inventories,
raw timings and runner. Set TULDOK_DATABASE_URL to a fresh private
PostgreSQL 16 database and run `bash repeat.sh /absolute/cpu/python /absolute/dvc`
in the archive. Use Linux, Python 3.12.3, PyTorch 2.14.0+cpu and DVC
3.68.0 as pinned. The original machine was a Core Ultra 9 275HX.
CUDA was hidden and thread limits were one. Other work on the host
was uncontrolled. Preparation ran concurrently across projects on the
original run and runs serially in the convenience script. Timings are
serial in both. During setup the harness first misclassified an edit,
then reused archived project identities in an occupied database. Those
attempts were discarded before timing. A fresh isolated database kept
the original project bindings intact.
