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
