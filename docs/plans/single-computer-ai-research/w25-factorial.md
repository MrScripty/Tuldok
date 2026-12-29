# W25 · Paired two-factor studies

## Decision and scope

W24 varied two normalization sites. At 6d6c1c7d the paired uncertainty
command reproduced both separate teacher comparisons from 32 fits.
It had no combined estimate or interaction. Two separately aggregated
intervals discard the covariance across the same eight seeds. Stacking
the pairs repeats seeds. Keep training unchanged. Use one read-only
operation on a current benchmark through Python and the CLI. Preserve
existing uncertainty, manual pairing, matrices and arbitrary trainers.

## Acceptance and verification

1. Use the existing locked product reader, recorded settings and fit
   lineage. Accept two named binary settings with explicit direction.
   Require one non-shared, uncontinued fit per cell per seed, identical
   residual design and matching complete measurement keys. Fail closed
   on drift, stale results or missing data. Never print other settings.
2. Compute cell means with equal weights per case, then main effects
   and difference of differences within seed. Report all seeds and
   pointwise paired 95% t intervals on a fixed panel. Distinguish
   constant contrasts. Preserve traceability to all four runs.
3. Exercise CLI and API on isolated projects and malformed evidence.
   Compare to hand arithmetic with unequal readings. Check the W24
   independent audit on both builds within 1e-8 without executing
   project code or scheduling work. Document limits and use.

Keep this branch independent from the JEPA study and other pending
PRs. Merge only after CI and tree verification. No storage changes.
The study checks the workflow and arithmetic. Independent human
usability and generality of the scientific finding remain open.

## Evidence on December 28, 2026

At ab977aeb we checked both complete W24 builds (project 2e757e8,
PyTorch 2.14.0+cpu). For each of eight metrics on each build we ran

```sh
tu factorial project test sharp_density \
  --factor teacher local frame --factor predictor local frame --json
```

Substitute ordinary or sharp and density, magnitude, center or aligned.
The private paired-factorial-2026-12-28 folder retains all 16 reports,
run lists and an offline checker against the independent W24 audit.
All 944 comparisons agreed with maximum absolute error 2.14e-13.
These cover four cell means, five estimates with both interval ends,
and five contrasts for each of eight seeds per report. Both inventories
still matched the original 65 successful runs exactly. The primary
teacher change was +0.243 percentage points, the interaction +1.361.
Their intervals included zero. No model selection claim follows.

With a disposable local PostgreSQL database and CUDA hidden we ran

```sh
PYTHONPATH="$PWD:$PWD/tests" python -m unittest test_tuldok_factorial \
  test_tuldok_project_condition_change test_tuldok_project_uncertainty \
  test_tuldok_project_matrix test_tuldok_project_sample_sensitivity \
  test_tuldok_project_v1
```

All 100 tests passed. The hand fixture has an interaction of −3 and
a t interval with one degree of freedom. The initial implementation
lost a one-unit change at a baseline of 2^53. Contrasting individual
readings before averaging fixed it. Tests reject missing observations,
shared fits, unequal settings and stale products. An isolated merge
tree with 48bf89e7 also passed the 16 factorial and recorded seed tests
and produced byte-identical sharp density output on the first build.

This command supports complete two-level studies with matching recipe
designs. Arbitrary treatment implementation, hidden differences in
trainer behavior and independence of seeds still need scientific review.
