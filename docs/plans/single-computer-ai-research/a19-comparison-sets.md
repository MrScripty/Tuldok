# A19 · Reuse verified evidence across paired comparisons

## Before implementing the read

The conservation study has 14 planned pairs of subject prefixes and
three panels with two outcomes each. Its retained 42 JSON reports
repeat the same fit and evaluation history. A static representation
experiment suggested over 50% smaller compact JSON. Measure an actual
read on a fresh local replay. Only the sharp raw versus joint JEPA
comparison was primary. Reuse of its criteria elsewhere is exploratory.

Give the existing uncertainty reader a reusable JSON selection in the
CLI and Python. Select literal prefixes and match recorded seeds on
one current benchmark under one project lock. Read and verify each
selected evaluation once. Bound the whole read and require the same
revision, evaluator, environment and data. Keep all existing lineage,
unit, missing-data and interval checks and the single report contract.
Reject invalid groups and incompatible options without partial answers.
Keep distinct outcomes visible, with shared provenance and an exact
way to recover every report. Warn that overlapping comparisons do
not provide independent replications or protect against selection.

Use the original W33 project bundle at c70e040a with CPU Python 3.12
and isolated PostgreSQL 16. Rebuild from scratch with four jobs each
for training and evaluation, no GPU. Compare against separate Python
reads in the same interpreter. Alternate order for three rounds after
a warmup of both paths. Require identical expanded JSON on the current
revision, no new runs, at least 50% fewer compact UTF-8 bytes, a faster
median and exactly one verification of each of 120 evaluation outputs
per batch. Measure time from selection through compact serialization.
Report costs and limits, including verification work and failed criteria.
Check the original archived reports separately for exact round trips,
and check seed effects, intervals and decisions on replay against
the archived results within 1e−9. Keep changed run IDs and wording
distinct from scientific changes. Do not infer agent or human outcomes.

Changes are confined to paired study capture, the local uncertainty
reader, CLI, focused tests and the study example and documentation.
