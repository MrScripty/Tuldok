# B91 · Keep all eight veto outcomes in one analysis

## Protocol before implementation

[B85](b85-reading-budget.md) rejected the full steering comparison.
The [Steering veto verifier](../../../examples/model-families/veto/verify.py)
used two descriptive requests and manually joined four comparisons.
That preserved the predeclared seed-level contrasts but changed the
primary outcome for case overlap halfway through. Separate calls
cannot provide one Holm correction across the four contrasts.

Give the offline multi-outcome seed reader an explicit total reading
budget of 1 to 1,000,000, retaining 200,000 by default. Keep the
64 MiB aggregate results limit and a ceiling of 200,000 readings for
any one matched seed across all its arms. Bound both declared minima
before score parsing. Charge actual groups before filtering. Keep
only compact numeric arrays of case means and gaps across seeds
when expanding the budget. Preserve the existing response, CLI,
discovery, directions, history checks and defaults. No partial result.

Use isolated CPU Python 3.12 with 4 GiB, no swap, CPUs 4,6,8,10 and
CUDA hidden. Before editing record full verified reports on the
three B42 pilots and the split baseline and refusal on both F12
exports. Require exact pilot parity and the original F12 run IDs,
inputs, levels, rankings and per-seed changes. Independently check all
primary overlaps, including outcomes previously analyzed separately.
Check all four adjusted tests together against a separate calculation.
Use sign tests only to check the software under a hypothetical
independence assumption. F12 remains descriptive.

Compare one expanded verified call with the two verified descriptive
calls on each F12 export. Clear process digest caches before each
method. Include verification and report construction, exclude cloning,
imports and serialization. Require one warmup, three rounds in each
order, report median times and all observations. Count score captures.
No competitive claim against other tools from this internal comparison.

Test tight and exceeded bounds, grouped rows, a late mismatch, invalid
arguments, case follow-up and the CLI. Exercise an exact million rows
in a disposable synthetic study below 64 MiB under the same ceiling,
including peak RSS and checks against known values. Require full
verified F12 replay on both copies with no training.
