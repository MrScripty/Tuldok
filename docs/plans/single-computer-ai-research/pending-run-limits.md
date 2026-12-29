# Reconcile declared resources with pending work

In the W33 evaluator-only plan at a10fb30e, the capacity note allowed
30 GB for 120 subjects. The final text showed 0.25 GB and 0.167 hours.
The declared totals correctly describe one benchmark definition.
Researchers deciding what fits also need limits across pending runs.

Count each current pending evaluation, ordinary build and possible
sweep trial. Preserve existing JSON totals, review identity, disk
advice and whole-definition estimates. Show totals of explicit per-run
limits with undeclared counts. Avoid presenting the sums as time or
space forecasts. Verify blocked, reused and partial work, sweep
caps and estimates. The W33 plan must account for 30 GB and 19.992
summed run hours without launching any project commands.

## Evidence on December 28, 2026

All 175 tests passed across pending limits, plans, CLI, sweeps,
build commands and service. In the isolated replay checkout we
changed only the scoring script after saving both sets of products.
The new plan showed one benchmark step, 120 pending evaluations,
30 GB and 19.992 run hours. The combined line appeared once. All
265 run history records remained byte-identical. No build requested.

36 tests passed in a local combined checkout with the concurrent
recipe, three-factor, error breakdown and paired margin changes.
