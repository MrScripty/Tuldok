# Which calibration change flips the winner?

**Changing one coefficient was enough to switch the winner from direct
training to JEPA on sharp plumes.** We held the forecasts, test fields
and two fitted density curves fixed. We changed only how much weight
the final prediction gave the part of the learned front signal that
those density estimates could not predict. JEPA then won on every
paired fit in both cohorts.

This explains one reversal in the combined local predictor. The
[original readout comparison](jepa-readouts.md) asked a different
question. We still do not know why training produced the underlying
differences in density and gradient magnitude.

## What changed?

A plume can be dense at its center and have a steep gradient near its
edge. The predictor starts with a curve estimating front strength from
the predicted density of a single cell. A second curve estimates the
learned front signal from that density. Subtract the second estimate
from the learned signal, multiply the remainder by a weight and add it
to the first estimate. This gives the same prediction as fitting all
terms together. Now we can exchange the weight separately.

We fitted each part on 32 ordinary or sharp calibration families.
We measured relative error in front strength on 64 separate sharp
families with two futures each. The same 36 frozen networks supplied
every row. Positive gaps favor JEPA. Gaps are differences in percentage
points of error, direct minus JEPA.

| Calibration of both cubic curves | Calibration of weight | Six pairs | Twelve pairs |
| --- | --- | ---: | ---: |
| Ordinary | Ordinary | −2.50 | −0.69 |
| Ordinary | Sharp | +1.66 | +1.98 |
| Sharp | Ordinary | −1.49 | +0.36 |
| Sharp | Sharp | +2.11 | +2.42 |

On the twelve-pair panel, changing only the weight lowered JEPA's
error from **53.59% to 49.03%**. Direct training improved too, from
52.89% to 51.01%. That difference in improvements switched the ranking.
Across the six pairs the same change reduced JEPA's error by 5.82
points and direct training's by 1.66 points.

The [fitted weights](jepa-curves-weights.csv) tell us what the
adjustment did. On average JEPA's weight fell from 0.95 to 0.51
in the six pairs and from 1.00 to 0.51 in the twelve. It fell for
all 18 JEPA fits. The corresponding direct means went from 0.79 to
0.46 and 0.85 to 0.42. The ordinary calibration gave the extra
signal too much influence for these sharp fields. These coefficients
belong to individual fits. A value of 0.51 is not a general prescription.

## Could another change do it?

Yes, in the twelve-pair cohort. Changing both curves while keeping the
ordinary weight moved the gap just above zero. Dropping a single fit
pair could erase that lead. In the six-pair cohort the same change
left direct training ahead. The effect of changing the weight also
depended on the curves. With both curves fitted on sharp examples
its effect on the gap was smaller by 0.56 and 0.61 points respectively.

Under the [rule recorded before scoring](../plans/single-computer-ai-research/w59-calibration-curves.md),
the weight was sufficient in both cohorts and necessary only in the
six-pair cohort. **No single component passed both criteria across
both cohorts.** Omitting any one pair preserved the switch from the
first row to the second. Neither of the curves alone produced that
switch in both cohorts.

The controls help limit the claim. On ordinary fields, JEPA already
led before changing the weight. With straight lines in place of the
cubic curves it also led on sharp fields from the outset. See the
[64 combinations](jepa-curves.csv) for individual curve exchanges,
directions and omission ranges. All scores are fractions in the CSV.
This is a retrospective sensitivity analysis. None of these exchanges
changes the training objective or the learned representation.

## Repeat the study

Start with a trusted checkout of the [local density study, W58](https://github.com/MrScripty/Tuldok/pull/529)
and its saved products. Use the W58 Git root for W58 and its original
export for W58_OUT. Use unused absolute paths for ROOT and OUT.
Run the commands from the Tuldok repository with the CPU environment
used for W58. Keep CUDA hidden. We used one math thread and a 4 GiB
memory limit without swap.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python examples/plume-jepa/prepare_curves.py "$W58" "$ROOT"
git -C "$ROOT" init -b curves
git -C "$ROOT" fetch "$W58" HEAD:refs/heads/signals
git -C "$ROOT" reset --soft signals
git -C "$ROOT" add -A
git -C "$ROOT" commit -m "Compare three calibration components"
python -m tuldok_project connect "$ROOT/project" cpu "$(command -v python)"
python -m tuldok_project build "$ROOT/project" steps/curves --yes
python -m tuldok_project products "$ROOT/project" --save-to "$OUT" --with-lineage
python -m tuldok_project plan "$ROOT/project" steps/curves --json
python examples/plume-jepa/verify_curves.py "$OUT" "$W58_OUT" --weights "$OUT-weights.csv"
python -m unittest -v test_jepa_curve_exchange test_jepa_pattern_strength
```

To reuse existing predictions, first recover a trusted W58 backup
into a new checkout and a fresh profile. On that copy create a Git
branch and give prepare_curves.py the recovered root as both arguments.
This adds a score step, code and notes to the existing project.
Commit the additions, connect the matching interpreter, then check
the plan before building. The original prediction should remain ready.
