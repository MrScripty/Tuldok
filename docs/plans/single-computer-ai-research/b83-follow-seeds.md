# B83 · Which seeds drove this regression?

## Protocol before implementation

On 2a988865, the [seed reader](b58-seed-metrics.md) counts losses
across training seeds, but obtaining the two scores and difference
for each seed on a particular case requires another comparison per
pair. Reuse the checked readings within one request. Preserve all
ordinary results. Never cache a selection across calls.

Support a list of named cases or follow each candidate's displayed
primary mean losses in the same order across all requested outcomes.
Keep victories and ties visible. Return absolute arm means and the
paired change for each seed, mean change and position among all
mean regressions on that outcome, even outside the displayed list.
Keep signs in candidate minus baseline order. Preserve within-reading
subtraction, equal case weighting, metric-specific grouping and
matching by case identity. Reject missing or repeated cases and
conflicting requests. Check Python, CLI, discovery, inventory changes,
damaged inputs and compatibility with the pending paired comparison
work. Require one capture per evaluation. Retain descriptive labels.

Use B42's three pilots and the W19 JEPA replication. Check every
case and directed outcome against a separate Python calculation on
the exported readings. Rotate the primary and check truncation.
Check the 32 steering seed pairs on both F10 exports. Require exact
agreement on identities, ranks and signs and absolute error at most
1e-12 on scores and differences. Check original archive digests
before and after. Work offline with CUDA hidden.

For timing use all directed metrics in definition order on each
B42 pilot. Follow the first five primary mean losses. For plume
request the first five case IDs in sorted order because no case
lost on average. The previous API requires the seed report and
one multi-outcome case report per seed. Compare it with the new
API and a direct reader using trusted labels and directions. Check
the same four evaluation trees and encode the same case and run
identities, ranks and scores. Use descriptive calls. Time checks
of upstream integrity separately if needed. Exclude setup, imports
and direct label preparation. On CPUs 4 and 6 with one math thread,
4 GiB and no swap, clear file digests each time. Warm each method
once and run all six method orders twice. Repeat with method and
pilot order reversed. Require a 20% median reduction against the
previous API on each pilot in both series. Report the separate
10% competitive target against direct Python and every miss.
