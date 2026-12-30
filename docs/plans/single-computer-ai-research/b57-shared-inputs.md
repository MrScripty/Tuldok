# B57 · Verify and hand off several results with shared inputs

## Before implementation

At 0a3c9c48, repeating `--trace` can silently lose an earlier
selection. Check with the first result damaged. Verify one recorded
input graph for several selected evaluations, including exact model
and data IDs. Keep the single-result CLI and Python contracts. Require
all inputs to be present and committed, including those unique to the
last selection. Check each reachable tree once. Never read payloads
of unrelated runs. Withhold the report on any selected failure.
Test output links, missing and changed inputs, source edits to the
inventory, aliases and duplicate selections.

Let a researcher explicitly request the same full set when copying.
Keep default selection narrow. Preserve run metadata and links.
No partial inventory after failure. Verify CLI, Python, capability
discovery and offline operation without PostgreSQL or project code.

Use the [B42](b42-saved-inputs.md) exports and the full teacher-start
JEPA grid. Select all four benchmark runs per B42 study and all 72
test runs on the grid. Give all methods the selected run IDs. Compare
single Tuldok calls joined in Python, one batch and two direct Python
graph walks, one checking trees in sequence and one sharing read-ahead
across trees. Use the same tree digest, trusted inputs and final
metadata check. Include inventory reads, traversal, complete tree
verification and encoding the same sorted records. Require exact
answers. Clear the process digest cache before every timed method.
Keep OS caches warm. Take a warmup then all 24 method orders on
Linux CPUs 4, 6, 8 and 10, hidden CUDA, 5 GiB and no swap. Use
a persistent interpreter and exclude installation and preparation.
A performance win requires 10% less median time than the faster
direct control. Apply that threshold separately to the improvement
over single calls. Keep preparation and copying outside timing.

On disposable copies, verify selected failures and unrelated changes
separately. Require the copied directory to verify after moving and
the shared input to appear once. Record any extra files and disk
cost. These timings do not establish independent researcher outcomes.
