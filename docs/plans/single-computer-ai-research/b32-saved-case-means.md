# B32 · Compare whole families before ranking

At 29b2f25d, compare-saved-cases on the retained W19 test evaluations
for jepa-s227 against direct-s227 returned 200 sharp and 200 ordinary
rows at the largest limit. Each comparison checked all 256 pairs and
omitted 56. Ranking before grouping loses some families and can bias
the means. W48 needs both futures together, separately for each method.

## Acceptance before implementation

Extend the existing saved comparison. Require the caller to name
the group dimension and expected levels. Average within each side,
metric, case and remaining group before subtracting or limiting.
Require equal weights, every requested level exactly once, no other
levels and complete numeric measurements on a matched panel with a
declared case count. Preserve historical definitions, metric direction,
producer checks, captured inputs, order of requested metrics and
unchanged raw reports. Distinguish means in CLI and JSON. Refuse
invalid, missing or ambiguous selections, including absent levels on
both sides. Test reversed input order, a retained grouping factor,
ties, incomplete panels, damage and limits. Execute no project code.

Compare W19 and W48 on both widths against separately calculated
per-family directions. Require every difference within 1e-9 and
identical flip IDs. Verify CLI and Python agree and no retraining is
needed. Compare coverage and returned JSON bytes at the maximum limit
with the raw path. No claim about researcher time or model ability.
