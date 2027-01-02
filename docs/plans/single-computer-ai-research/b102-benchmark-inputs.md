# B102 · Export a benchmark with its recorded producers

## Protocol before implementation

The new steering cohort needed one completed benchmark with 24 fits.
At b9753ea6, `tu products PROJECT benchmarks/demand --with-inputs
--save-to DIRECTORY` rejected the request. Saving current products with
lineage before selecting the benchmark wrote 658 MiB to retain 7.1 MiB.
Other studies in the project could contain private material.

Support that request in the CLI and Python. Require an explicit
benchmark or the existing single run selector. Resolve committed input
IDs including superseded products. Preserve per-root depth and history
limits and refuse incomplete chains or conflicting product identities.
Keep copying outside the project lock. Never implicitly export a whole
project or change the current selection.

Use both CPU recoveries of the steering project after outcome scoring.
For calibration and transfer in each copy, compare five paired rounds
of the existing two-command export and a direct benchmark export. Alternate
order. Time through successful completion with the same local storage and
project state. Require byte-identical selected directories including
the inventory, exactly 24 evaluations and 24 fits each, and no unrelated
products in the direct destination. Check timing separately from
verification. Target a 10% reduction in median elapsed time in each
condition. This tests Tuldok export overhead, without claiming an
advantage against a different research platform.
