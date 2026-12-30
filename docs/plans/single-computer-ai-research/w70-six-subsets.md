# W70 · What changes if we keep six of the twelve JEPA pairs?

## Protocol before inspecting the subsets

[W56](w56-fit-omissions.md) omitted one fit pair at a time. Here we
hold the twelve-pair replication's training, calibration, test families
and checkpoints fixed. Enumerate all 924 choices of six complete seed
pairs from W19. Never split a direct and JEPA pair or select on results.
Compare with the original six pairs in W17 as a descriptive reference.
This is a retrospective diagnostic on known test panels.

For both sharp and ordinary plumes use percentage points of relative
gradient magnitude error, JEPA minus direct. The first route predicts
magnitude. The second predicts density and takes its spatial gradient.
Average both futures, then 64 families, then paired fits equally.
For every subset report the two gaps, their paired difference (second
minus first), and the count of families showing the same reversal.
Preserve the selected seeds. Require strictly negative first and
strictly positive second gaps in **every** subset on both panels
to say the ranking survives halving. Count ties as failures. Report
the range and the count at or below the corresponding W17 estimate
for each quantity. Check whether the W17 gap on each route can
fall inside the W19 subset range. No comparisons between individual
families across the two cohorts.

A stronger check asks which W19 families show the reversal under
every choice of six pairs, and which never do. Save per-family counts
for diagnosis. The 924 overlapping choices are dependent. Do not
compute confidence levels from them or claim a mechanism for the
difference between the original experiments.

Use verified W17 and W19 exports and their separate replays. Check
the paired starting state, sampling prefix, steps and complete test
panels. Build a CPU analysis in a private Git project and repeat in
fresh storage. Require new run IDs and identical analytical results.
Independently compute every subset contrast from raw predicted fields
and check the complementary halves against the twelve-pair mean within
1e-9 points. Reject invalid or incomplete pairs. Verify backup recovery
and Map navigation to both source studies. Use isolated PostgreSQL,
CUDA hidden, two CPU threads, one math thread and 4 GiB per client.

## Results on December 30

The [observed rankings](../../research/jepa-six-subsets.md) met the
strict criterion on both panels. All 1,848 subset rows matched a
separate computation from raw predicted and true fields. Every
complementary pair of halves recovered the twelve-pair mean within
1e-9 points per route and family. The [summary](../../research/jepa-six-subsets.json)
reports signed errors, with negative gaps favoring JEPA. The
[family table](../../research/jepa-six-families.csv) counts reversals
out of 924 for each W19 family.

The protocol was committed at `803e9734`. The source inventories came
from W17 at `13072ba5` and W19 at `5d24de06`. Preparation verified
both exports against the separate archive checksums and read 24 and
48 source runs respectively. The analysis at `49ecb6a5`, its clean
bundle replay and the analysis at `5d04c032` prepared from separate
W17 and W19 replays produced three distinct step run IDs. All three
reports, family tables and subset tables matched byte for byte.
Recovery in a fourth database returned the original products with
no builds scheduled. Both source restore commands passed.

At 1440 and 390 pixels the installed workspace showed both analyses,
all three backup and output receipts, the two source revisions and
navigation in both directions. A refresh of 115 repositories left
the 310-entry library unchanged. The offline viewer checked both
panels and all 924 complementary selections at each width. The
private archive retains the inputs, outputs, backup receipts, Git
bundles, verifier logs and four PostgreSQL dumps.

## Reproduce

Set SIX and TWELVE to verified W17 and W19 product directories.
Choose new ROOT and OUT directories and an isolated Tuldok database
and storage location. Use Python 3.12 with NumPy. Keep a fresh
directory for each run. Check the product manifest digests against
the original backup records before preparing a study.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
ex=examples/plume-jepa
python "$ex/prepare_subsets.py" "$ROOT" "$SIX" "$TWELVE"
git -C "$ROOT" init -b six-subsets
git -C "$ROOT" add code project
git -C "$ROOT" commit -m 'Score all matched halves'
python -m tuldok_project connect "$ROOT/project" python "$(python -c 'import sys;print(sys.executable)')"
python -m tuldok_project plan "$ROOT/project" steps/subsets --save-review "$ROOT-plan.json"
python -m tuldok_project build "$ROOT/project" --review "$ROOT-plan.json" --yes
python -m tuldok_project products "$ROOT/project" --save-to "$OUT" --with-lineage
python "$ex/verify_subsets.py" "$SIX" "$TWELVE" "$OUT"
python -m unittest discover -s tests -p 'test*jepa*.py'
```

All 63 JEPA tests passed on CPU. Synthetic controls included a tie
in one subset, a single decisive seed, a repeated seed across cohorts,
shuffled observations, an incorrect subject, missing and duplicate
measurements and invalid scores.
