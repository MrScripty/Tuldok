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
