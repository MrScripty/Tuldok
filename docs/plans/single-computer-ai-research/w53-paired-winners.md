# W53 · Can the saved report distinguish two kinds of reversal?

At 96b33937 the paired conditions report shows each condition's mean
and separate sign counts. Those marginals cannot tell whether the same
case changed winner in the same paired fits. Recover that distinction
in the existing report without a new request or any new inputs.

Use the [published original readouts](../../research/jepa-case-overlap.md)
as a retrospective check. Restore the six and twelve pairs separately
from their Git bundles and saved products. Repeat on each fresh build
without counting replays as extra pairs. Check ordinary and sharp panels.
In each case and seed average the two future gaps before choosing a
winner. Require a strict win at each end, in either direction. Count
cases by reversal of the means across seeds, strict majority of paired
seeds, their intersection and unanimity. Check all counts including
[every seed](../../research/jepa-case-overlap.csv). Keep ties in the
denominator. No claim about independent fits or population effects.

Require identical previous JSON fields, CLI and Python agreement, one
capture per evaluation, no new reads and at most 640 extra compact JSON
bytes per report on these panels. Exercise a reversal of means without
any individual reversal, half the seeds, ties, higher scores and reversed
labels. Preserve incomplete panel and integrity refusals.

## Verification on December 29, 2026

At 1036c847 each CLI result matched Python and retained every
previous field from 96b33937. The eight reports each captured the
12 or 24 saved evaluations once. They grew by 238 to 269 compact
JSON bytes. Both replicas gave identical counts. All 36 published
seed and panel counts matched on each build. Independent NumPy
calculations from W47's saved error arrays also matched both directions
including every seed. The two studies and their replays reused existing
fits. No training, database or GPU was needed to read them.

| Panel | Pairs | JEPA to direct by mean | Strict majority | Both | All | Reverse count per seed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sharp | 6 | 47 | 18 | 17 | 1 | 0–12 |
| Sharp | 12 | 57 | 35 | 35 | 0 | 0–8 |
| Ordinary | 6 | 62 | 50 | 50 | 14 | 0–2 |
| Ordinary | 12 | 54 | 49 | 49 | 8 | 0–14 |

Both routes score gradient magnitude. The second derives it from
predicted density. No case reversed from direct to JEPA by mean or
majority. The first verification mistakenly expected zero reverse
counts for individual seeds as well. In the six-pair ordinary panel,
seed 71 had one and seed 139 had two. The final check recomputes these
counts independently. The CLI includes the per-seed range so this
variation is visible alongside the two aggregate counts.

Run the [existing saved comparison](../../contracts/project-folder.md#compare-saved-conditions-offline)
with each clone and export. Repeat with ordinary in place of sharp.
The private research library entry `jepa-joint-winners-2026-12-29`
retains the eight comparisons, both source snapshots, replay script,
input manifests and logs. It uses the original readouts, replication
and case overlap studies.

All 50 tests passed on Linux with Python 3.12.3 and a disposable
PostgreSQL 16 cluster. From the repository root run

```sh
PYTHONPATH=.:tests python -m unittest test_tuldok_saved_conditions \
    test_tuldok_project_saved_cases test_tuldok_project_saved_products
```

A local merge with the pending historical document, checkpoint,
factorial and cost changes also passed the first two suites.
Of 28 checks, 27 ran offline and the transfer test passed separately
with PostgreSQL.
