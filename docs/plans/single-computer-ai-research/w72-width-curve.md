# W72 · Can changing plume width explain a change of winner?

In [W70](https://github.com/MrScripty/Tuldok/pull/615) two of 64
ordinary families never showed the panel ranking in any six of
twelve fit pairs. In [W71](https://github.com/MrScripty/Tuldok/pull/617)
rotations and reflections preserved those exceptions. Halving width
restored the panel ranking on both. Changing width also affects the
amount of material. Which intervention restores the pattern?

## Before observing new scores

Keep all 24 W19 models and both fitted readouts fixed. Keep both
commands for each family. Use all original 64 families for exploration
and endpoint agreement with the untransformed W71 results. Separately
test 256 new families starting at 183000000. Never add families to
reach a target count. Scale every Gaussian width before normalization
by 0.5, 0.625, 0.75, 0.875, 1, 1.125 and 1.25 while preserving centers,
strength draws and velocity fields. Forecast from step 8 to step 16.

For each family define a reversal by two strict inequalities. Mean
relative error for gradient magnitude is lower with JEPA when learned
directly and lower with direct training when derived from predicted
density. Compare on the same true gradient. Average both commands
before averaging paired fits. Count each of the 924 six-pair subsets.
These overlapping subsets describe sensitivity and are not replicates.

1. Select fresh families with zero reversals in the 924 ordinary
   subsets. Require at least four, otherwise call the test inconclusive.
   Predict that more than half show a reversal at half width across
   all twelve pairs. Also report the result on each command, and
   whether subset support increases monotonically from 1 to 0.5.
2. On those same families use the [W46](w46-material-response.md)
   intervention at the observed frame. Scale ordinary density down
   to sharp mass without changing proportions. Compare this with the
   original sharp field at that same mass. Predict more reversals for
   the sharp shape than for lowering ordinary mass alone. Also check
   sharp shape at ordinary mass as a sensitivity control. Report peaks
   outside the original observed range. Recompute the nonlinear future
   for every intervention. Do not attribute shape effects solely to
   spatial frequency, amplitude or training.
3. Show the full unselected panels, individual commands and both
   routes. Count families once. Distinguish the two selected original
   cases from the fresh test. Report misses and ties.

Run on CPU with CUDA hidden, one math thread, 4 GiB and no swap.
Verify disjoint inputs, exact commands and endpoint agreement, retain
every score, check each family count independently, repeat from a
clean bundle and independent inventories, and restore the study with
no scheduled build. Treat this as a simulator intervention on frozen
models. It cannot identify a general JEPA weakness.

## Outcomes on 30 December 2026

The first rule passed and the second missed. In the
[panel summaries](w72-results.csv) 17 fresh families qualified.
Half width restored the ranking in 16 of them. Lowering ordinary
mass did so in all 17. The two original families both recovered
under either intervention. See the [results and limitations](../../research/jepa-width-curve.md)
for the unselected panels and the subsequent RMSE check.

Each CSV row counts both commands together (`pooled`), continue
alone (`straight`), turn alone, and the intersection (`each`).
Learned and derived are mean JEPA minus direct relative errors
in percentage points. Peak is maximum observed density after eight
updates. Above counts families exceeding the larger peak of the
two natural endpoints anywhere in the same full panel.

The initial attempt 248a72ca attached the two crossed conditions in
reverse order. I found the mismatch by inspecting the generator before
reading its scores. Neither control matched its declared mass in any
family. Keep this revision as rejected. The corrected project at
5c9bc4be uses the shape and amount labels from the generator and
checks the mass of every control before scoring. The regression test
reverses generator order. All 320 masses matched in each control.

The corrected project, a clean clone and a separate preparation at
583bf3d5 from the replay inventories produced identical error arrays
and family tables. The verifier independently simulated each panel,
computed both projections in NumPy, checked all 276,480 relative
errors to absolute tolerance 1e-9 and counted all 924 subsets for
each of 2,880 rows. The W71 reference check compared both natural
endpoints on the original families to 1e-12. Commands agreed exactly.
All 64 JEPA tests passed. The recovered project required zero builds
and its exported product bytes matched. The two-run backup includes
the rejected attempt. Only the corrected product is current.

| Product | SHA-256 |
| --- | --- |
| curve.csv | 38fd253fc264fa2ae03eee3bc6085610dda25a5d0f63ee22df8f6dc239f6e889 |
| errors.npz | 3c375f4ff9c49ae49d0c86372acb3d8ff03f757ba5372409cd8550f2c6954515 |

The private jepa-width-curve-2026-12-30 archive holds the experiment
and replay, source bundles, lineage exports, backup receipts, database
dumps, checks and rejected labels. The desktop collection contains
318 entries, including the rejected parent, corrected study and
independent replay. Browser checks at 390 and 1440 pixels followed
both inventory sources and the earlier Git revision and exercised all
960 combinations of family and future per width of the display.

## Reproduce

Use trusted W19 and W71 exports from the same study or their respective
replays. Compare the inventory digests with separate records. Set ROOT
and OUT to new paths outside Git, use a disposable PostgreSQL profile
and CPU Python 3.12 with PyTorch, SafeTensors and NumPy. The experiment
uses the W71 results as data. It needs no code from that branch.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
ex=examples/plume-jepa
python "$ex/prepare_width_curve.py" "$ROOT" "$W19" "$W71"
mkdir -p "$ROOT/project/notes"
cp docs/plans/single-computer-ai-research/w72-width-curve.md "$ROOT/project/notes/protocol.md"
git -C "$ROOT" init -b curve
git -C "$ROOT" add project code
git -C "$ROOT" commit -m 'Test width and material on frozen plume pairs'
python -m tuldok_project connect "$ROOT/project" python "$(python -c 'import sys;print(sys.executable)')"
python -m tuldok_project plan "$ROOT/project" steps/curve --save-review "$ROOT-plan.json"
python -m tuldok_project build "$ROOT/project" --review "$ROOT-plan.json" --yes
python -m tuldok_project products "$ROOT/project" --save-to "$OUT" --with-lineage
python "$ex/verify_width_curve.py" "$W19" "$OUT"
python -m unittest discover -s tests -p 'test*jepa*.py'
```

The axes of scores in errors.npz are condition, paired seed, arm
(direct, JEPA), route (learned, derived), family and command
(continue, turn). For the CSV summary average both commands and
all twelve pairs within family. Count a split only when the learned
gap is strictly negative and the derived gap strictly positive.
