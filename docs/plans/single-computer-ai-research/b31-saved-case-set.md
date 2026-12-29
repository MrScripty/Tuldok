# B31 · How expensive is a second outcome in a transferred study?

## Protocol before implementation

[B28](b28-recurrence.md) left open the cost of verifying the same
evidence again for another metric. In a checkout without its database,
rank case changes from saved evaluations. Can we check all requested
outcomes in one call without losing any evidence? Keep the selection
of subjects explicit and independent of model names or seed conventions.

Start at 52052750 with the B20 decoder (local against full), character
flow (gate against add) and plume (scatter against gather) validation
copies at seeds 17 and 29. Include all twelve W19 test pairs (JEPA
against direct). Verify retained SHA256SUMS and use fresh Git clones
from the bundles. No training, selection or new test exposure. Use
all directed metrics in declaration order, top 20 per metric, one
call per pair if possible. The single-metric decoder controls for
regression. Require each report to reconstruct the original Python
result exactly, including provenance and coverage. Require matching
CLI JSON, exit codes, missing rows, opposite directions, bounded
selection, rejection of corrupted inputs and no verification cache
between calls. Keep existing single requests compatible.

Measure the whole panel per project in one Python process with
imports excluded. Use one warmup and six timed rounds on CPU,
reversing order on alternate rounds. First capture the unmodified
serial answers. Compare serial and combined v1 reads against an
independent Python dictionary join on the same files. Check the
inventory's full output digests in the control and compare all counts
and ranked scores exactly. The control can assume trusted historical
definitions, static flat directories and complete numeric panels.
Include JSON encoding and count compact UTF-8 payload bytes. Exclude
the correctness checks. Keep every trial and report medians. Seek
at least 2x faster than serial on the three multi-outcome projects.
Claim an advantage over the control only for at least 10% lower
median time. Report automation separately from human and agent
outcomes. Inspect changes in the location of the worst regression
across metrics. Treat these as descriptive observations.

## Results on December 29, 2026

At d37ac946 the [offline case reader](../../contracts/project-folder.md#compare-saved-cases-offline)
reconstructed all 74 original reports with 18 calls. CLI JSON agreed
on every report. The Python control matched every count and ranked
reading. Compact responses fell from 271,246 to 225,134 bytes (17.0%).
The shared provenance matters less when most bytes hold distinct scores.

Median milliseconds for the whole project panel in Python 3.12.3.
[All trials](b31-timing.json) include the earlier serial baseline.
Speed ratios use interleaved serial and combined calls at d37ac946.

| Project | Calls | Original | Serial | Combined | Speed ratio | Direct Python | Payload saved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | 2 → 2 | 17.86 | 18.44 | 16.71 | same path | 0.77 | 0% |
| Character | 12 → 2 | 118.65 | 111.14 | 18.75 | 5.93× | 6.58 | 32.7% |
| Plume | 12 → 2 | 120.98 | 115.68 | 17.87 | 6.48× | 21.28 | 26.1% |
| JEPA | 48 → 12 | 944.51 | 993.59 | 273.29 | 3.64× | 92.45 | 14.2% |

All three multi-outcome panels cleared 2×. The apparent 16% plume
advantage over direct Python depended on file hashing. Tuldok checks
each selected tree and reads the results anew. Its existing integrity
layer reuses hashes of unchanged auxiliary files by filesystem identity.
The original control rehashed every file. In a follow-up giving Python
the same identity fields for auxiliary digests, plume took 3.92 ms
against 24.91 ms. Python won all four follow-ups. It trusts the
definitions and skips historical Git, schema and producer checks.
These warm local timings leave startup, discovery, task accuracy,
model tokens and researcher time open.

In both character fits the worst energy and MSE regressions belonged
to different classes. In the twelve JEPA pairs the worst ordinary and
sharp regressions matched on scene in three pairs and on the full
scene, future and method in two. Density supplied the worst ordinary
regression in ten pairs and the worst sharp one in seven. These are
extremes from the same held-out panel. They cannot explain a mechanism
or establish average superiority. The two change metrics have 128
readings each versus 256 per relative error metric. Joining the ranked
lists by position would compare unrelated observations.

## Reproduce from private copies

Use [the replay driver](b31_replay.py) with the repo on PYTHONPATH.
Supply the parent of four clean clones, the case-replay-2026-12-28
directory, jepa-replication-2026-12-28 and an empty output directory.
Clone each B20 study.bundle into its named folder and W19's
study/project.bundle into jepa. Verify both archive manifests first.
Run with --before on the original package to save answers, then
without it on the new package. Add --reuse-digests for the supplemental
check. Keep the originals stationary. The private saved-case-set-2026-12-29
folder retains the answers, timings, checks and worst-case analysis.

The branch passed 42 tests before the single-report field order was
restored. At d37ac946, 70 saved product, case, condition, comparison,
export and batch tests passed in a disposable integration checkout
with main at 4dc87de7 and the ten other pending changes. The database
used a private PostgreSQL 16 socket. CUDA stayed hidden.
