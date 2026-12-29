# W56 · Which paired fits change a conclusion?

At b50f8714 the matrix review already reports individual seed omissions.
Offline comparisons show ranges. For an ordinary paired change between
conditions the live uncertainty reader supplies the pooled conditions
and examples of the change. A researcher must reconstruct the original
panel to identify which seed omission changes either condition's winner.
A short examples page can hide a decisive seed.

## Checks before implementation

Expose a descriptive leave-one-fit-pair-out calculation in the live
uncertainty report and Python for signed differences computed by custom
studies. Reuse matrix semantics and preserve the default reports. Drop
whole pairs one at a time, retaining equal fit weights and the existing
within-fit panel weighting. Cover both conditions and the paired change,
ties, cancellation, reordered inputs, missing or shared fits, duplicate
seeds, a one-row examples limit and unsupported requests. Include the
seed identity of every omission and leave uncertainty intervals unchanged.
These overlapping subsets are diagnostics and have no confidence level.

Rebuild W17 and W19 at their original evaluation revisions, with fresh
storage, isolated PostgreSQL 16 and one CPU thread per launch, at most
two launches and CUDA hidden. Compare sharp and ordinary predictions
against the saved originals. For each omit-one result independently
read raw evaluations, pair the two methods on the same families and
commands, and recompute the remaining estimate. Require agreement within
1e-9 and exact seed identities. Check human-readable CLI and Python,
unchanged run IDs and zero additional steps. Also use W55's complete
per-seed scoring rows to check which individual omissions fail the
predeclared half-gap rule against the independent W55 verifier. Keep
these 18 earlier pairs separate by cohort and count replays only once.

## Result on 29 December 2026

At 5db4c47c the live CLI and Python expose the complete paired
diagnostic. Rebuild the original W17 project at 13072ba5 and W19 at
5d24de06 with their own empty stores. From each checkout run the
following command once per metric.

```sh
for metric in sharp ordinary
do
    tu uncertainty project "$metric" --unit fit --pair-seeds test direct- jepa- \
        --interval-method paired-t --change method magnitude density --limit 1 --omit-one-fit
done
```

The table shows JEPA minus direct in percentage points of relative
error. Each cell gives the full estimate followed by the minimum and
maximum after omitting any one pair. Negative values favor JEPA for
the first two outcomes. The change measures how much the gap shifts
when switching readouts on the same front.

| Pairs | Panel | Learned magnitude | Derived from density | Change |
| ---: | --- | ---: | ---: | ---: |
| 6 | Sharp | −2.57 [−3.84, −1.80] | 4.51 [3.25, 5.76] | 7.08 [5.55, 8.37] |
| 6 | Ordinary | −4.59 [−4.93, −3.73] | 4.42 [3.29, 5.22] | 9.00 [8.22, 9.87] |
| 12 | Sharp | −4.28 [−4.80, −3.97] | 4.93 [4.25, 5.88] | 9.21 [8.31, 9.93] |
| 12 | Ordinary | −3.58 [−3.78, −3.46] | 5.99 [5.51, 6.58] | 9.58 [9.04, 10.23] |

No individual seed drives this reversal. That says little about the
mechanism. On the separate W55 pattern exchange panel,
we used `v1.fit_sensitivity` on each sharp route's oriented error gap
and both exchange gains minus half that gap. All three means must be
positive. For the learned readout in the six-pair cohort the rule fails
without 109, 127 or 139 individually. The other five routes and cohort
combinations pass every single omission. This reproduces W55's check.
It does not turn the exchange into a causal account of training.

Both rebuilds used the preimplementation code. All 6,144 and 12,288
ordinary and sharp scores matched the saved originals exactly. A
separate reader paired the 64 families and both commands by key for
each seed. All 108 remaining means matched within 1e-9 in natural
units, with exact seed lists. Python and CLI JSON agreed, human output
showed each seed and removing the optional field recovered the original
reports. All 26 and 49 product IDs stayed fixed and both plans had
zero pending steps. The uncertainty, condition change and matrix
suites passed 81 tests including the CPU wave example. Private runs,
verification code, project bundles and reports are under
`omit-fit-2026-12-29` in the research archive. The replays add no
new independent fits.
