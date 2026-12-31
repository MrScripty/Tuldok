# B75 · Which setting changes the winner?

The local steering study varied initial weights, training starts
and action sampling independently. A single seed label merges the
three interventions. Anchored two-setting comparisons also leave
most cells unused. Extend the [offline switch comparison](../../contracts/project-folder.md#separate-variation-across-a-complete-grid)
to a balanced grid of paired evaluations.

## Acceptance on December 30

Built from Tuldok `bb875a8c` and tested the combined tree with main
`4a31febe`. Tested locally on CPython 3.12 with CUDA hidden. After
export, both comparisons ran offline. The project at `afb5edc3`
held 128 independent training executions across 64 cells. They
shared random streams across cells and are statistically dependent.

```bash
for metric in late total
do
  tu compare-saved-switches "$project" "$copy" sources "$metric" \
    --arms signal constant clock --grid init starts seed --json
done
```

Compared the original export and a clean rebuild against a separate
NumPy calculation from the model-family study. For each outcome,
all 64 gaps agreed to 1e-12, all seven component shares and the
combined interaction share agreed to 1e-10, including all twelve
level omissions. Every reversal count matched. The integration
tree produced byte-identical JSON on both original comparisons.

The observed late interaction share was 85.53%. Displaying the
uniform-shuffle expectation of 85.71% alongside it prevents reading
a large share as sufficient evidence for an interaction mechanism.
Among the 96 pairs that differ only in action noise, 54 changed
the winner. The corresponding counts were 52 for training starts
and 38 for initialization. These comparisons overlap.

The local suite passed 100 tests. It included every permutation
of six distinct cell gaps, exact known interactions through order
four, constant and very small gaps, missing cells, grouped readings,
CLI and Python parity and invalid option combinations. The combined
tree passed the 42 switch and condition tests again.

```bash
PYTHONPATH=.:tests python -m unittest test_tuldok_saved_switches \
  test_tuldok_saved_conditions test_tuldok_project_saved_cases \
  test_tuldok_project_offline_evidence_v1 test_tuldok_project_cli
```

This validates descriptive calculations and matching on trusted
saved evaluations. Separate checks remain necessary for fit lineage,
random-stream isolation and causal claims. Arbitrarily missing
cells are refused. A level absent from every committed recipe
cannot be inferred from the saved design.
