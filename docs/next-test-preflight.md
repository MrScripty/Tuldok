# Declare what the next test would decide

This optional, offline helper checks whether a proposed decision rule has
explicit declarations. It does not judge whether those declarations are
true, statistically adequate, independent, causal, or scientifically useful.
It never authorizes, requests, or executes work. Existing study notes,
case follow-ups, comparison reports and replay receipts are unchanged.

From an installed Tuldok checkout:

```sh
python -m tuldok_project.decision_rule PROJECT docs/examples/next-test.json
```

The example is illustrative, not a justified accuracy threshold. Copy it
to a new file for your question. The helper accepts only the fields shown
in the example, except that sampling can instead be explicitly unknown:

```json
{"state": "unknown", "reason": "No independent participant IDs were retained"}
```

Use `state: declared` with `population`, `unit`, and `basis` to explain
the asserted sampling unit. The example distinguishes people from augmented
images. Nothing checks whether a declared unit is actually independent.
For RL, consider episodes rather than correlated timesteps; for forecasting,
declare the horizon. The endpoint's `scope` should say which physical
duration, output count, subgroup, or full request it covers.

Two explanations each declare a prediction and a **closed** numeric
`favor_range: [lower, upper]` for the same endpoint. Reversed, nonfinite,
or overlapping ranges refuse. Shared endpoints overlap. Numerically disjoint
ranges are only mechanically distinct; they do not prove discriminating
power. Different prediction text is not a semantic reasoning check.
`inconclusive` explicitly describes what would leave the decision open;
the helper only checks that it is declared, not that it covers every outcome.
`held_fixed` and `changed` list the proposed factors; exact duplicated
text conflicts, but equivalent wording is not detected.

Supported endpoint statistics: `mean`, `median`, `p95`, `min`, `max`,
`count`, `proportion`, or `other`. The metric, units, scope and statistic
are declarations, not evaluated measurements.

## Link an existing comparison

```sh
python -m tuldok_project.decision_rule PROJECT NEXT_TEST.json \
  --comparison SAVED_COMPARISON.json
```

Only the explicit command-line path is read, never a path or command embedded
in the rule. The existing comparison verifier recomputes the exact Git-bound
report first. A missing revision or edited report refuses. A supplied
comparison must name the same metric and units as the proposed endpoint.
This intentionally does not validate the sampling or proposed endpoint scope:
saved aggregates cannot prove those facts. Cite your evidence in the
sampling `basis`, and retain the exact report alongside the rule.

The output includes the rule's SHA256 and exact verified comparison references
when supplied. It does not copy the free-text rationale into a new authority.
Read the rule to understand the proposal.

## Interpret results

- `declared`: required declarations exist and checked literal/range
  contradictions were absent. **Not scientific verification.**
- `missing`: one or more required declarations are absent.
- `conflicting`: unsupported fields, invalid or overlapping ranges,
  a declared/unknown contradiction, or comparison endpoint mismatch.
- `sampling: unknown` remains unknown even when the overall declaration
  is complete. Do not convert it to a verified population.

Success exits 0; missing/conflicting declarations and read/recheck refusals
exit 1. `scientific_verification` is always false. JSON files are strict
UTF-8, at most 64 KiB, regular files (not symlinks or pipes). No database,
model, dependency download, training, or scheduler is used.
