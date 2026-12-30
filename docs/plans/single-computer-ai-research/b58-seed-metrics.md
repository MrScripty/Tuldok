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
