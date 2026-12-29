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
