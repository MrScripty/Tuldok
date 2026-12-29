# Can the first training update explain a JEPA ranking change?

**The first backbone update alone never recovered most of the
difference.** Changing the training head state alone did in three
of four comparisons. Neither met the [predeclared requirement](../plans/single-computer-ai-research/w50-first-update.md)
of more than half in all four. Which combination helped depended on
the starting backbone.

The [previous head experiment](https://github.com/MrScripty/Tuldok/pull/467)
found that two initial heads sent the direct model's first update in
almost perpendicular directions. We tested whether that early change
caused the final advantage. The JEPA predictions, data, and remaining
batches stayed fixed within each comparison.

## What did we change?

For each starting backbone and window sampling stream, we ran the first
batch twice, once with each head initialization. At that point we could
choose three parts of the model independently from either result.

* The backbone weights determine which features the model computes.
* AdamW stores moving averages of the gradients and their squares.
  These influence how each weight changes on subsequent updates.
* The supervised head predicts density during training. We moved its
  weights, bias and optimizer history together.

We trained all eight combinations for another 697 updates. Then we
discarded the head and calibrated fresh linear readouts. Both readouts
score **gradient magnitude**. One predicts it directly. The other
predicts density, then uses adjacent pixels to compute magnitude.

## What explained the difference?

Numbers are reductions in relative L2 error on sharp plumes, in
percentage points, using the route through density. Higher is better.
Each entry changes the indicated parts from head donor 227 to donor
233 while the other parts stay with donor 227. The backbone update
includes weights and AdamW moments. A negative value means worse error.

| Backbone | Stream | All parts | Backbone update | Head state | Weights alone | Moments alone | Interaction |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 227 | 227 | 5.24 | 1.84 | 6.72 | 0.95 | 1.90 | −3.33 |
| 227 | 233 | 4.51 | 2.11 | 6.02 | −1.85 | 0.39 | −3.61 |
| 233 | 227 | 2.79 | −5.97 | 1.94 | −2.50 | −1.87 | 6.82 |
| 233 | 233 | 2.49 | −3.28 | 0.50 | −5.38 | −4.07 | 5.27 |

The interaction is the full gain minus the two separate gains from
the backbone update and head state. On backbone 233 and stream 227,
the original error was 28.14%. Transferring the backbone update alone
raised it to 34.11%. Transferring the head alone reduced it to 26.21%.
Transferring both reduced it further to 25.35%. The effect of transferring
the backbone update changed sign when the head changed. This is why
assigning each component a fixed share of the final gain would mislead.

The same example changed how often JEPA appeared to win on the learned
readout while direct training won via density. Against the fixed JEPA
227 forecasts, 34 of 64 families showed that pattern initially. The
counts were 13 with the backbone update alone, 41 with the head alone,
and 40 with both. Nothing about those JEPA predictions changed.

The [full table](jepa-first-update.csv) covers both widths, both
readouts and both fixed JEPA comparators. Each score averages the
two futures within each family and then the 64 families equally.
The two selected initialization seeds share streams and evaluation
families. These observations do not estimate a population frequency.
They show how a training decision on the comparison model can change
the ranking. They leave open which later updates produced the effect,
how much came from the head's own moments, and why individual JEPA
fits on other seeds were weak.

## Repeat the intervention

Use the [CPU replication environment](../../examples/plume-jepa/REPLICATION.md#run-the-study).
Set W49 to the [head study](https://github.com/MrScripty/Tuldok/pull/467)
export directory containing products.json and W48 to the corresponding
[crossed-seed study](https://github.com/MrScripty/Tuldok/pull/465)
export. Use a fresh project destination and a private database.
Run from the repository root. Inspect the plan before confirming it.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
root="$HOME/plume-first-update"
python examples/plume-jepa/prepare_update.py "$root"
git -C "$root" init
git -C "$root" add code project
git -C "$root" commit -m 'Cross the first update and training head'
python -m tuldok_project connect "$root/project" python "$(python -c 'import sys; print(sys.executable)')"
python -m tuldok_project plan "$root/project" benchmarks/test --save-review "$root-plan.json"
python -m tuldok_project build "$root/project" --review "$root-plan.json" --recipe-jobs 2 --evaluation-jobs 2
python -m tuldok_project products "$root/project" --save-to "$root-outputs"
python examples/plume-jepa/verify_update.py "$root-outputs" "$W49" "$W48"
```

Add `--quick` to both example scripts and use the corresponding quick
exports for a wiring check. To compare a fresh rebuild with the original,
add `--study` followed by the original W50 output directory to the verifier.
Use only the diagnostic states for analysis. Continuing a training run
requires a complete compatible checkpoint.
