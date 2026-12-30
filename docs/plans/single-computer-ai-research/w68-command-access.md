# W68 · Which features carry the cost of a mismatched teacher?

## Decision before analysis

The teacher-start grid at 593e6c6 found larger penalties for sharp
density than for learned edge magnitude. The initial loss was large
even on identical frames. Where does the final penalty appear?
Use all 72 frozen fits, one training stream, the same 32 ordinary
calibration families and both futures of the same 64 test families.
No new training or selection on held-out results. Use the original
linear ridge probe and intercept, fitted separately on each feature
source. Keep the forecast target fixed.

1. **Context** uses normalized student features of the starting frame.
2. **Zero** adds the predictor with commands set to zero.
3. **Forecast** uses the actual commands.
4. **Pooled** averages the two forecast feature grids of a family
   before fitting and scoring. Both futures get the same features.
   This diagnostic preserves shared information in the commands
   while removing the distinction between futures. It requires both
   commands and cannot serve as a single-command deployment baseline.

For each fit, width, target and feature source, average relative L2
error over futures then families. Within each teacher view and
student, subtract the matched start from the average of its five
mismatches. Average these six differences and express in percentage
points. Use sharp density as primary. Repeat on ordinary density and
learned edge magnitude for both widths.

Split the forecast mismatch penalty into the context penalty, the
change from context to zero and the change from zero to forecast.
Credit one of these with a majority only if the total is positive
and its contribution exceeds half the total in both teacher views,
also after dropping each seed from both grid axes. Repeat with
pooled features replacing zero. Report disagreement between controls.
Apply the same calculation to the excess penalty on sharp density
over sharp magnitude. Negative contributions may offset positive
ones. These are differences between frozen probe tasks. They cannot
isolate the effect of one training update, assign causality to a
single module or establish a general JEPA result.

Require replay from the separate teacher-start export. Verify
disjoint family IDs and paired input frames. Check original forecast
errors and an independent numerical calculation within 1e-8.
Retain all cells, leave-one-seed results and the exact branch from
the original study. Require a verified backup, no launches on a
repeat plan and a link to the parent in the desktop Map.

## Results on 30 December 2026

The [four probe results](../../research/jepa-command-access.md)
place most of the sharp density penalty in the gain from distinguishing
the two futures. The same holds for the excess penalty over learned
edge magnitude. The table gives the smallest amount by which the
command contribution exceeded half of the penalty, taking the minimum
over both teacher views, the full grid and the six omissions. Positive
values pass. All totals were positive. Neither of the other contributions
passed the same test.

| Width and penalty | Zero control, points | Pooled control, points |
| --- | ---: | ---: |
| Sharp density | 4.341 | 1.054 |
| Sharp magnitude | −2.273 | −1.144 |
| Sharp density minus magnitude | 3.472 | 1.791 |
| Ordinary density | 4.075 | 1.936 |
| Ordinary magnitude | −1.356 | −0.971 |
| Ordinary density minus magnitude | 3.768 | 1.634 |

The [effects table](w68-effects.csv) contains all 168 comparisons.
For each row, context is the first-frame penalty. Middle is the change
from context to the selected control. Command is the change from the
control to the actual forecast. The three sum to total. An empty omit
column denotes all six seeds. These contrasts use separately fitted
probes. The allocation depends on the choice and order of controls.

### Verification

Protocol b04faa3a preceded the two CPU runs. The analysis code at
ca315e66 produced projects d04ff41 and 202eb07 with teacher-start
593e6c6 as parent. Full and replay exports supplied separate inputs.
Each step completed in under 26 seconds. Both repeat plans scheduled
zero launches. The two error arrays, cell tables and effects tables
were byte-identical. The verifier used augmented least squares, a
periodic stencil and a separate aggregation of ordered student and
teacher pairs. It reproduced 147,456 relative errors per project
within 1e-8 including 36,864 forecasts from the original benchmark.
Both backups verified. Restoring d04ff41 in a fresh Tuldok home and
database recovered the complete export with zero builds.

An isolated combination of both study branches on 02ec758c passed
58 CPU tests and the full numerical check. A standalone fixture
initially missed the simulator import path. With the example paths
isolated, 33 focused tests passed on this branch.

The private archive jepa-command-access-2026-12-30 contains both
projects, reports, exports, verified backups, database dumps and
browser checks. Search the desktop Map for **teacher mismatch**.
The inventory link and Git parent both lead to Starting teacher
and student. The 169 entries survived refresh unchanged. Chromium
opened this path from Small research experiments at 390 and 1440
pixels and exercised all 56 report selections at each width.

## Reproduce

Supply SOURCE as a complete trusted product export of the full
[teacher-start study](https://github.com/MrScripty/Tuldok/pull/582)
and PARENT as its matching Git workspace. Use the Linux CPU study
environment with Python 3.12, PyTorch, NumPy, SafeTensors and an
isolated local PostgreSQL 16 profile. OUT must be a fresh directory
outside both checkouts. The Git project will contain the copied
panels and probe weights. Keep it private.

```bash
set -eo pipefail
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
ex=examples/plume-jepa
root="$OUT/workspace"
mkdir "$OUT"
python "$ex/prepare_access.py" "$root" "$SOURCE"
git -C "$root" init -qb command-access
git -C "$root" fetch -q "$PARENT" HEAD:refs/heads/teacher-start
git -C "$root" reset --soft teacher-start
git -C "$root" add -A
git -C "$root" commit -qm 'Probe command access on intact and mismatched teacher starts'
python -m tuldok_project connect "$root/project" cpu "$(command -v python)"
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 4 \
  python -m tuldok_project build "$root/project" steps/access --yes
python -m tuldok_project products "$root/project" --save-to "$OUT/outputs" --with-lineage
python "$ex/verify_access.py" "$SOURCE" "$OUT/outputs"
python -m tuldok_project plan "$root/project" steps/access --impact --json
```

Repeat with the separately reproduced product export and its matching
parent in another empty profile. Compare errors.npz, cells.csv and
effects.csv inside the output run directories.
