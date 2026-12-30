# B58 · Does a worse mean hide disagreement between seeds?

## Decision before implementation

At eea165bc, the B36 decoder validation copy has 14 windows with a
worse mean versus two worse in both fits. These are different
questions. Checking seed counts in the top few losses misses the
rest. On the W19 JEPA export, ordinary and sharp scores have twice
as many readings per case as their change metrics. Pair by full
reading labels within each metric. Join by case only after averaging
groups and seeds. Do not pair by rank or conflate repeated readings
with independent fits.

Add an offline view for one to eight directed metrics, selected in
order. Distinguish a mean loss from a loss in every seed, and count
worse, tied and better secondary outcomes on every primary mean loss
before limiting the display. Count cases strictly worse in every seed
on both. Keep baseline subtraction within each reading, per-seed and
per-case sensitivity, directions, provenance and single-report
compatibility. Test reversed directions, ties, aggregate cancellation,
different reading counts, multiple arms, incomplete panels, changed
metadata and late corruption. Keep the aggregate 64 MiB results and
200,000 selected reading limits. Require one checked capture per
evaluation. Require Python, terminal and JSON, without database or
project code. Retain descriptive and unverified lineage labels.

Use checksum-verified disposable copies of the B36 validations and W19
test export. No new fits. Take every metric with a declared direction
in definition order. Compare all reports with the existing single
calls, and the complete mean and all-seed loss sets, counts, scores
and overlap with independent Python on the captured results. Rotate
the primary outcome for correctness. Check full counts at limit one.
Recheck original hashes. Report the observed disagreement and limits
without claiming an explanation of a network mechanism.

Time one complete diagnosis per project. Use the previous checkout's
single-metric calls with all cases visible, the new combined API
and direct Python with prepared, trusted recipe and metric metadata.
Give Python the same verified file capture. Check the output inventory
before and after. Include encoding the same compact answer containing
seed and run identities, sorted mean losses with sign counts, and
agreement across outcomes. Require exact answers. All cases in these
fixtures fit in 200 positions. Exclude registration, interpreter
startup, installation and preparing historical metadata for the
direct control. One warmup per method then four cycles of the six
orders on one CPU, 5 GiB without swap, hidden CUDA, warm OS caches.
Require a median reduction of 10% versus the original on each
multi-metric study, flag a decoder slowdown over 10%, and separately
require 10% less time than direct Python for competitive advantage.
These are repeated local calls, not independent research outcomes.

## Results on 30 December 2026

The [saved seed comparison](../../contracts/project-folder.md#compare-mean-losses-with-losses-on-every-seed)
now checks each evaluation once for the whole panel. [Python](../../contracts/script-v1.md#compare-seed-agreement-in-a-saved-export)
and CLI JSON agreed on all four exports, including the displayed
examples at limit one. Counts below cover all cases.

| Candidate versus baseline | Outcome | Seeds | Cases | Worse mean | Worse on every seed |
| --- | --- | ---: | ---: | ---: | ---: |
| Local versus full attention | NLL | 2 | 32 | 14 | 2 |
| Gated versus additive flow | Energy distance | 2 | 10 | 10 | 6 |
| Gated versus additive flow | MSE | 2 | 10 | 10 | 7 |
| Scatter versus gather | Endpoint error | 2 | 12 | 0 | 0 |
| JEPA versus direct | Ordinary error | 12 | 64 | 48 | 2 |
| JEPA versus direct | Sharp error | 12 | 64 | 40 | 0 |
| JEPA versus direct | Ordinary change between readouts | 12 | 64 | 63 | 41 |
| JEPA versus direct | Sharp change between readouts | 12 | 64 | 64 | 19 |

The first three studies are small validation pilots. The two flow
outcomes had four classes that lost on both seeds for both metrics.
The plume pilot had no worse means on any of the six directed metrics.
The decoder discrepancy is consistent with [B36](b36-repeated-losses.md),
which required a loss in both seed pairs.

On [the JEPA replication](../../research/studies.md), of the 48
ordinary mean losses, 36 also lost on sharp plumes and 12 improved.
No sharp scene lost on every seed. Here error averages both futures
and both readouts within the scene. The change metrics instead
contrast readouts within each future. A larger change is less
favorable to JEPA's density readout relative to its magnitude
readout. It does not by itself show a worse density prediction.
The results describe these saved scores. They explain neither the
network mechanism nor how performance would vary on a new dataset.
Strict agreement on 12 seeds is a different hurdle from agreement
on two. No refitting or new model selection took place.

## Performance

Median milliseconds from [both series](b58-times.json). Each method
had one warmup and 24 timed reads per study. The second series followed
the error-message change. Tests ran on other cores during both series.
The multi-metric improvement over the old reader was 71–83%. The
single-metric decoder moved by less than 4% in either direction.
The direct reader remained faster in all eight comparisons.

| Study | Serial | Combined | Direct | Repeat serial | Repeat combined | Repeat direct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | 17.51 | 17.32 | 0.49 | 17.20 | 17.80 | 0.47 |
| Images | 106.15 | 18.00 | 0.71 | 105.79 | 17.84 | 0.69 |
| Plume | 112.73 | 19.15 | 1.36 | 113.13 | 20.32 | 1.07 |
| JEPA | 351.01 | 98.23 | 37.79 | 355.15 | 102.20 | 35.10 |

All 600 answers matched including warmups. Each series also rotated
all 17 primary choices through a separate comparison at limits 200
and one. The original fields agreed exactly and the complete overlap
counts survived truncation. The Python control assumes complete,
trusted panels, uses prepared recipe settings and directions and
skips historical Git and schema validation. It verifies the selected
output trees and reads the results every time. The original reader
can reconstruct overlap on these fixtures because each additional
metric's non-losses on the selected cases were either all ties or
all gains. The benchmark checks this condition. Mixed non-losses in
a partial ranking require the new reader or the full underlying scores.

At 6c15b412 a changed result gave an error without a run ID. At
2eef0e4a changing one byte and restoring the modification time on the
last candidate of each copy stopped the Python and CLI reads, named
the run and subject, and left stdout empty. All four repairs recovered
the exact answer. Both original archives passed checksum verification
before and after. One test invocation disabled PostgreSQL for a
fixture that builds a live project before moving its saved results.
With a disposable PostgreSQL 16 cluster that setup passed. Offline
reads on the retained studies used an unreachable database address.

## Reproduction

Use Python 3.12 on Linux. In a new SOURCE directory clone the B36
study.bundle files as byte-decoder, character-flow and plume-world.
Copy each lineage export alongside its clone with the suffix -saved.
Clone W19 study/project.bundle as jepa and copy study/outputs as
jepa-saved. Use a new WORK directory outside SOURCE. Each checkout
must be at the recorded benchmark revision. The [script](b58_replay.py)
imports the old package from WORK/old. Each timing array holds
nanoseconds with warmup first. The remaining entries follow four
cycles of permutations in method insertion order.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
mkdir "$WORK/old"
git archive eea165bc tuldok_project | tar -C "$WORK/old" -xf -
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 4 \
  python "$plan/b58_replay.py" "$WORK/old" "$SOURCE" "$WORK/times.json"
```

The private seed-metrics-2026-12-30 archive retains both timings,
the fault checks, CLI reports and suite logs. The underlying projects
remain in their original archives.
The final saved conditions, switches, cases, offline evidence, v1 and CLI suites passed 92 tests.
