# Does the amount of material change when the empty-field correction helps?

**Yes for the direct models.** With the observed plume shape and
steering fixed, lowering total material increased the benefit of the
correction in all 18 fits on each shape. The increase was bigger on
ordinary shapes than sharp ones. For JEPA the increase was clear on
ordinary shapes and uncertain on sharp ones.

The [earlier experiment](https://github.com/MrScripty/Tuldok/pull/454)
showed that both models respond to commands on an empty grid. Removing
that response helped on sharp plumes. For direct models it often hurt
on ordinary plumes. Changing width had also changed how much material
was present. The [planned amount test](../plans/single-computer-ai-research/w46-material-response.md)
passed. The separate test for reliably switching from harm to benefit
missed. These findings concern the correction. They do not explain
the full performance difference between trained objectives.

## Changing amount independently of shape

For each of 128 fresh families we simulated sharp and ordinary plumes
up to step 8. We kept each field's spatial proportions and set its total
material to either the sharp amount (low) or the ordinary amount (high).
Both forecasts received identical steering commands across conditions.
We ran the nonlinear simulator forward from each new field to obtain
the two possible futures. The 36 original networks and calibration
readouts stayed frozen.

The response is half the difference in forecast density between
opposite commands. To correct it we subtract the predicted response
to those same commands on an empty grid. Benefit is the reduction
in squared response error. Positive values favor correction.

For every condition of a given family, divide by the same mean squared
norm of its two ordinary, high-amount true futures. **Tables below use
thousandths of this reference energy** for readability. They measure
absolute changes on a common scale within each family.

| Observed shape and amount | Six direct | Twelve direct | Six JEPA | Twelve JEPA |
| --- | ---: | ---: | ---: | ---: |
| Sharp, low (original) | 0.897 | 1.323 | 0.748 | 1.018 |
| Sharp, high | 0.024 | 0.747 | 0.657 | 0.927 |
| Ordinary, low | 0.870 | 1.296 | 0.754 | 1.047 |
| Ordinary, high (original) | −0.364 | 0.186 | 0.478 | 0.844 |

### Does reducing the amount help each fixed shape?

The three planned direct comparisons cleared zero in both cohorts.
Each did so in all 18 individual fits. Brackets give two-sided 95%
paired t intervals over seed means, conditional on the shared families.
The analysis assumes independent, approximately normal fit contrasts.
Each family gets equal weight within seed.

| Difference in benefit | Six direct | Twelve direct |
| --- | ---: | ---: |
| Original sharp minus original ordinary | 1.262 [0.651, 1.872] | 1.138 [0.823, 1.452] |
| Low minus high at fixed sharp shape | 0.873 [0.421, 1.325] | 0.576 [0.363, 0.789] |
| Low minus high at fixed ordinary shape | 1.235 [0.636, 1.833] | 1.110 [0.794, 1.427] |

In the six direct fits the ordinary shape changed from harm at high
amount (−0.364 [−0.655, −0.074]) to benefit at low amount
(0.870 [0.519, 1.222]). The twelve fits also benefited at low amount
(1.296 [0.872, 1.720]), but their high-amount mean was slightly
positive (0.186 [−0.088, 0.459]). That misses the sign criterion.

**Shape still mattered.** The sharp minus ordinary effect at low
amount was 0.027 [−0.005, 0.059] and 0.027 [−0.011, 0.065].
At high amount it was 0.389 [0.166, 0.612] and 0.562 [0.302, 0.822].
The difference between the low and high effects was negative in all
18 direct fits. Increasing sharp inputs required factors from 2.16
to 3.97. Their peaks reached 3.48, compared with at most 1.33 in the
two original conditions. This high-amount effect includes unusually
concentrated inputs.

### What changed in JEPA?

These are descriptive checks. The low-minus-high difference on
ordinary shapes was 0.275 [0.223, 0.328] and 0.204 [0.060, 0.347].
On sharp shapes it was 0.091 [−0.087, 0.268] and 0.091 [−0.153, 0.334].
The latter intervals allow either sign. Estimating how much correction
to apply from the observed amount would need separate calibration
families and a fresh test.

## Why the score changes

Write P for predicted response, T for the simulator's response and
Z for the response on an empty input. The reduction in squared error
before normalization is `2 P·Z − 2 T·Z − ||Z||²`. When the observed
amount changes, the empty input and its commands stay identical.
The last term cancels. The correction becomes more useful when the
error in the real forecast aligns more closely with Z in the sense
of a larger inner product.

On ordinary shapes, lowering the amount changed the prediction term
by +1.869 and +2.126 in the two direct cohorts. The simulator term
offset that by −0.634 and −1.015. The net increase comes from how
the model responds to the new input relative to the simulated change.
This decomposition does not tell us which layers learned that behavior.

Using each condition's own energy changes the question to relative
error reduction. It can make a similar absolute improvement seem much
larger in a low-energy scene. For example, in twelve direct fits the
low-minus-high effect on ordinary shapes rises from 1.110 to 14.462
in thousandths when each cell uses its own denominator. On the earlier
panel, using the common denominator, the two direct amount effects were
0.871 and 0.571 on sharp shapes and 1.280 and 1.165 on ordinary ones.
These repeat measurements use the same trained fits.

## Reproduce the study

The [per-fit CSV](jepa-material-response.csv) uses **unscaled** units.
It includes raw and corrected errors, the two denominators, all contrasts
and their additive prediction and simulator terms for the common scale.
The interaction is the sharp amount effect minus the ordinary amount
effect. Only the common scale cancels the normalized empty cost.

Use the original W17 and W19 saved product directories as SIX and
TWELVE. Set NEW and OUT to unused absolute paths outside the checkout.
From the Tuldok root with a configured local store and CPU environment run

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
p=examples/plume-jepa
python "$p/prepare_material_response.py" "$SIX" "$TWELVE" "$NEW"
git -C "$NEW" init
git -C "$NEW" add code project
git -C "$NEW" commit -m 'Freeze the amount intervention'
tu connect "$NEW/project" cpu "$(command -v python)"
tu build "$NEW/project" steps/amount --yes
tu products "$NEW/project" --save-to "$OUT"
python "$p/verify_material_response.py" "$SIX" "$TWELVE" "$OUT" "$OUT-means.csv"
```

On 29 December 2026 two trusted W45 clones extended with `--extend`
and one new project produced byte-identical tables. The step took
51–58 seconds. All used Python 3.12.3, CPU torch 2.14.0, NumPy 2.3.5,
safetensors 0.8.0 and PostgreSQL 16.15. The verifier checked 36,864
rows per build to 1e-8 absolute and relative tolerance with a separate
flux calculation and NumPy projections. Both extended exports also
matched W45's native scores by family. They retained the previous
run IDs. A second calculation using the CSV alone reproduced all
384 reported means, interval endpoints and positive counts. The saved
handoffs matched, editing notes required zero builds and fresh clones
recovered the protocol at each cited run commit.
