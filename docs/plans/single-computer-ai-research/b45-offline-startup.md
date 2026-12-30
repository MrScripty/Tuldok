# B45 · Can a recipient diagnose a saved study without the database driver?

## Protocol before implementation

At 0a3daf33 B43 already included identifying the current producers and
checking their trees. The direct index was faster. A fresh live plume
diagnosis spent about 92 ms importing psycopg in one import profile.
Live checks use PostgreSQL. A recipient using compare-saved-cases also
loads the driver through result_rows just to check a values file. The
offline seed and condition readers reach live builds through study_runs
for three constants. Remove this coupling. Keep the same validation,
error messages, historical Git selection, byte and row limits and
reported scope. Do not change PostgreSQL access for live checks.

Require all three saved commands and local Python readers to work with
the driver unavailable, including refusal of damaged results. Replay
every B31 pair on fresh clones from the original four projects. Require
exact agreement with the original CLI and the independent B31 rankings.
Also check the 12-pair JEPA saved-seed comparison and both W60 cohorts
using saved case means over the two futures. No new training, network
or database connection. Only the supplied evaluation products are
verified on these paths. Keep fit lineage explicitly unverified.

For latency take the first pair per B31 project, all directed metrics
and 20 rows per metric. Compare the original and updated CLI with a
direct Python script using B31's independent calculation. Start a fresh
process with warm file and bytecode caches for each request. Include
imports, locating subjects, checking complete evaluation trees,
ranking, JSON serialization and reading the answer. Give direct Python
the metric directions already checked, without charging for historical
Git and schema validation. Use the same CPU interpreter, Linux CPU 4,
one math thread, 4 GiB and no swap. Hide CUDA. Take one warmup per
route then all six orders twice. Compare medians within each project.
Require at least 10% lower elapsed time on each reference project for
a startup improvement. Apply the same threshold separately against
direct Python. Keep all misses. A script timing cannot establish
independent researcher usability.

## Results on December 30, 2026

At 0a3daf33 the three commands failed with a missing driver even
before detecting a same-size change to a values file. With ac481a13
the six fresh interpreter checks passed. The damaged exports produced
a refusal with empty stdout. Only live storage operations import the
driver in the shared values reader. Both study paths use the same
limits on pairs, rows and bytes.

[Measured startup and ranking](b45-timing.csv) in milliseconds.
Round zero was warmup. Every updated request was faster than the
original within its round. The independent direct control won on
all four medians.

| Saved project | Original | Updated | Direct | Reduction vs original |
| --- | ---: | ---: | ---: | ---: |
| Byte decoder | 178.83 | 97.66 | 30.79 | 45.4% |
| Character flow | 185.17 | 98.83 | 32.59 | 46.6% |
| Plume world | 196.84 | 114.50 | 41.95 | 41.8% |
| JEPA | 196.02 | 109.66 | 40.02 | 44.1% |

The 156 timed requests including warmups returned the expected
rankings. All 18 pairs and the twelve-pair seed report matched
the previous CLI. A separate run with Python site packages disabled
matched the CLI, Python reader and all 18 frozen B31 answers. On
the teacher exports the same setup also returned 9,216 matching
family comparisons across two interventions and four metrics.
Each mean over families matched the study score within 1e-8.
These were valid files. Keep the schema validation dependencies
available to explain malformed inputs.

The direct control applies to these complete flat exports only.
It resolves the subjects and hashes their files but trusts the given
metric directions and input format. The live reader checks additional
properties including checkout freshness. The earlier B43 timing used
live reads. These elapsed times cannot be compared across tasks.

## Reproduce

Use CPython 3.12.3 on Linux. Set ORIGINAL to a clean 0a3daf33 export
and CLONES, CASES and REPLICATION as in [B31](b31-saved-case-set.md).
Run from the updated checkout. Do not disable assertions in B31.

```bash
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD:$PWD/tests"
unset PYTHONDONTWRITEBYTECODE TULDOK_DATABASE_URL
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4 \
  python docs/plans/single-computer-ai-research/b45_replay.py \
  "$ORIGINAL" "$PWD" "$CLONES" "$CASES" "$REPLICATION" > timing.csv
python -m unittest test_tuldok_saved_conditions
```

The private diagnosis-startup-2026-12-30 archive holds the profiles,
offline cross-check and regression logs. The original live profile
also showed that only a small share of the time went to the sweep
module. Deferring it would have left the database dependency intact.

On an isolated PostgreSQL 16 cluster with CPU PyTorch and CUDA hidden,
314 tests passed across saved conditions, cases, products, offline
evidence, uncertainty, result rows, results, case inspection, assessment,
seed pairing, Python v1 and the project CLI. Ruff passed on the changed
Python files. These checks include the database-backed readers.
