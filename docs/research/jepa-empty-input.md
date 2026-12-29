# What moves when the plume is empty?

**Both models respond to steering even with no material to move.**
The simulator stayed exactly empty. On fresh sharp plumes, subtracting
each model's empty response reduced its whole-field response error in
all 36 fits. The direct model gained slightly more on average. This
rules out a simple explanation for JEPA's extra error on this panel.
Removing that component still leaves a gap.

The [planned test](../plans/single-computer-ai-research/w45-empty-input.md)
missed. In the background, the subtraction helped JEPA against each
control in both cohorts. It failed to narrow the gap against direct.
We also found that the effect on direct forecasts changed with width.
The correction would be a poor default.

## What did subtraction change?

For 128 new half-width families, we gave each frozen network the same
two opposite commands twice. First it saw the real step 8 field, then
a completely empty field. P and Z are the resulting half differences
between the two predicted density fields at step 16. The corrected
response is P − Z. The midpoint of the real predictions stays fixed.
This requires two forward passes for each forecast instead of one.

We compared each response with the simulated half difference. The
error is squared distance divided by the average squared norm of the
two real targets. Lower is better. Zero-input energy uses the same
denominator. It measures the size of the spurious response relative
to the real scene. It can vary with target energy even if Z is fixed.

| Sharp, whole grid | Zero-input energy | Original error | Corrected error | Change relative to original |
| --- | ---: | ---: | ---: | ---: |
| Six direct | 0.00805 | 0.03536 | 0.03107 | −12.1% |
| Six JEPA | 0.00450 | 0.04904 | 0.04494 | −8.3% |
| Twelve direct | 0.00970 | 0.03822 | 0.03144 | −17.7% |
| Twelve JEPA | 0.00559 | 0.05012 | 0.04465 | −10.9% |

These percentages compare mean squared **response** errors. They say
nothing about the part shared by the two forecasts. The JEPA minus
direct gap changed from 0.01368 to 0.01388 in the six pairs and
0.01190 to 0.01321 in the twelve. The intervals for the reduction
were [−0.00252, 0.00212] and [−0.00451, 0.00190].

## Does it have to be the right empty response?

We tested background cells because a [previous intervention](https://github.com/MrScripty/Tuldok/pull/453)
improved the relative gap at fronts and worsened it in the background.
A background cell is below a quarter of peak density and half of peak
gradient magnitude in both true futures. Use each future's own peaks.
A low-density cell can contain material.

Moving Z by half the grid along both axes preserves its size and
spatial mean. Substituting the next family's Z in cyclic order preserves
the collection of empty responses. Neither helped JEPA on average.
Here positive differences favor the correctly matched subtraction.
Brackets give two-sided 95% t intervals across seed effects after
averaging within fit over the same families.

| Sharp background contrast | Six pairs | Twelve pairs |
| --- | ---: | ---: |
| Original JEPA minus corrected | 0.00279 [0.00123, 0.00435] | 0.00390 [0.00213, 0.00567] |
| Shifted JEPA minus corrected | 0.00687 [0.00374, 0.00999] | 0.00747 [0.00460, 0.01033] |
| Other family's JEPA minus corrected | 0.00638 [0.00327, 0.00949] | 0.00836 [0.00473, 0.01199] |
| JEPA improvement minus direct improvement | −0.00132 [−0.00278, 0.00014] | −0.00188 [−0.00424, 0.00048] |

The first three differences were positive for all 18 pairs. The last
was positive for one of six and three of twelve. Before correction
JEPA actually had slightly lower mean background error. Its overall
disadvantage was concentrated elsewhere. Direct background error
fell from 0.01078 to 0.00667 and from 0.01181 to 0.00603. After
correction, JEPA still had extra front error of 0.01017 [0.00346,
0.01688] in the twelve pairs.

## Why does subtraction sometimes hurt?

Writing E for the original response error vector, the reduction in
squared error before normalization is `2 E·Z − ||Z||²`. The empty
response has to align with the actual error strongly enough to offset
the cost of subtracting it. In the six direct fits on ordinary plumes,
the normalized first term averaged 0.00062 against 0.00125 for the
second. On sharp plumes they averaged 0.01234 and 0.00805.

| Descriptive whole-field mean reduction | Six direct | Six JEPA | Twelve direct | Twelve JEPA |
| --- | ---: | ---: | ---: | ---: |
| Earlier sharp panel | 0.00508 | 0.00446 | 0.00768 | 0.00616 |
| Fresh sharp | 0.00430 | 0.00409 | 0.00677 | 0.00547 |
| Same fresh families, ordinary width | −0.00063 | 0.00036 | −0.00013 | 0.00062 |

At ordinary width, 17 of 18 JEPA fits and 3 of 18 direct fits
improved. Width changes geometry and material together. The empty
input is outside the training distribution. This is an intervention
on the forecast, with no claim to explain how training produced it,
why the gradient readout differed, or how to correct a single future.
The intervals assume independent approximately normal seed contrasts
conditional on the shared families. Multiple widths and replays
provide no additional independent fits. A useful next control is to
vary the amount of material while keeping its spatial shape fixed.

## Reproduction

The [seed table](jepa-empty-input.csv) gives arm means by region,
including the entire field. The interaction column is the normalized
first term above. Use the W17 and W19 saved product directories for
SIX and TWELVE. With a local Tuldok store and CPU Python, choose new
absolute paths NEW and OUT outside this checkout. From its root run

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
p=examples/plume-jepa
python "$p/prepare_empty.py" "$SIX" "$TWELVE" "$NEW"
git -C "$NEW" init
git -C "$NEW" add code project
git -C "$NEW" commit -m 'Freeze empty-field intervention'
tu connect "$NEW/project" cpu "$(command -v python)"
tu build "$NEW/project" steps/empty --yes
tu products "$NEW/project" --save-to "$OUT"
python "$p/verify_empty.py" "$SIX" "$TWELVE" "$OUT" "$OUT-means.csv"
```

Two standalone builds with the original and replay exports took
24.4 and 26.8 seconds. Both produced identical results with Python
3.12.3, torch 2.14.0+cpu, NumPy 2.3.5, safetensors 0.8.0 and
PostgreSQL 16.15. An independent NumPy calculation reconstructed
the corrected pairs, checked midpoints and verified all 41,472 rows
per build at 1e-8 absolute and relative tolerance. It used the same
simulator and network. Adding `--prior` with the W44 seed CSV checked
all earlier regional raw gaps. A separate calculation matched all
168 contrasts, both endpoints and positive counts to seven decimals.
The two saved handoffs checked successfully with zero pending builds.
