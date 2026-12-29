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

## Replay on 29 December 2026

At 990d2dfd the saved c70e040a study rebuilt all 145 runs from a clean
checkout in 202.4 s with PostgreSQL 16.15, Python 3.12.3, torch
2.14.0+cpu, NumPy 2.3.5 and safetensors 0.8.0. OpenMP, MKL and OpenBLAS
each used one thread per process. The next plan showed 26 built and
zero pending. No GPU or external service. The new reader is in 4e3ad468.

Use the [selection](../../../examples/plume-jepa/conservation-comparisons.json)
from this repository with the original W33 project (the study bundle,
before adding the physics metrics). From the repository root with
Tuldok configured for a fresh database, point STUDY at the cloned
project folder containing tuldok.json. Check the plan before building.

```sh
tu connect "$STUDY" python "$(command -v python)"
tu plan "$STUDY" benchmarks/test
tu build "$STUDY" benchmarks/test --recipe-jobs 4 --evaluation-jobs 4 --yes
tu uncertainty "$STUDY" --unit within-fit --interval-method paired-t \
    --comparisons examples/plume-jepa/conservation-comparisons.json \
    --require-margins .01 .005 --json > decisions.json
```

The last command correctly returned 3. Twelve reports cleared both
thresholds and 30 missed. The sharp JEPA primary comparison missed
its minimum density improvement. Recomputing differences from the
120 exported observation files, one vote per seed, agreed with all
504 paired rows, pointwise t endpoints and decisions. Both JSON and
text commands agreed on exit status. The plan and all 145 run records
remained byte-identical.

| Path | Evaluation reads | Compact bytes | Round 1 s | Round 2 s | Round 3 s |
|---|---:|---:|---:|---:|---:|
| 42 Python calls | 1,008 | 741,415 | 25.289 | 22.389 | 25.748 |
| One selection | 120 | 343,520 | 2.876 | 2.958 | 3.429 |

After one warmup per path, run the individual calls first in rounds
one and three and the set first in round two. Each individual call
used the same v1 reader with pair_seeds, tradeoff, margins and default
limit. A counter around study_runs._observations recorded output reads
on both paths. The count excludes other lineage and freshness checks.
Time included project opening, verification and compact UTF-8 JSON
serialization with no whitespace. Median time fell from 25.289 s
to 2.958 s. The selection used 53.7% fewer bytes. Output was stable
across repeats and every expanded report matched the separate call
under canonical JSON serialization.

Separately, the 42 archived reports occupied 740,803 bytes. Sharing
their evidence alone with the same versioned envelope (without a
selection) gave 342,304 bytes and 120 distinct objects. Expansion
restored every field exactly. The fresh runs have new IDs and updated
warning text. All recorded seed effects, estimates, intervals and
margin results agreed with the originals to 1e−9 or better.

The local archive `jepa-comparison-set-2026-12-29` keeps the raw
measurements, timing and independent audit scripts, checked outputs
and source. These are three warm rounds on one workstation. The
result measures local Python calls and serialized bytes. Cold starts,
MCP retrieval, model tokens, task accuracy and researcher time remain
unmeasured here.

Passed 67 tests in the comparison set, recorded seeds, paired margins,
tradeoff, factorial, uncertainty and v1 suites. The new tests exercise
shared reads, CLI status, missing intervals, invalid combinations,
stale subjects, combined limits and a damaged product.

A subsequent compatibility check found that making the metric optional
broke earlier commands that put the metric after an option. The new
regression test failed before the parser fix and passed afterward.
Eleven checks passed across the updated set, offline CLI and plan tests.
Placing sharp_density after --pair-seeds reproduced the individual
sharp JEPA report exactly. The complete CLI output remained unchanged.
