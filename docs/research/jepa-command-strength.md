# Does JEPA respond too little to a change in steering?

**A weak response explains only part of what went wrong.** On the
original six and twelve training pairs, JEPA changed its predicted
density field less than the direct model in every pair on average.
It also tended to put the change in the wrong places. Even choosing
the best nonnegative multiplier separately for every forecast and
for each model left about 98% and 96% of the respective mean gaps in
response error. This calculation uses the answers.

The [earlier readout experiment](jepa-readouts.md) measured how well
each model could predict density or gradient strength. This study
examines **the difference between two density forecasts** when the
command changes. A good estimate of gradient strength can still miss
which cells should gain or lose material. We did not retest that
separate task here. The results cannot attribute the pattern to JEPA
in general, the data, training or the linear readout.

## Did the plume center move far enough?

The [planned test](../plans/single-computer-ai-research/w43-command-strength.md)
missed. Both models lagged behind the simulation in every seed at full
strength. Extra lag for JEPA appeared in all six original pairs, then
only six of the twelve replication pairs.

We kept the 36 fits frozen and simulated 128 new sharp plumes. Starting
from the same history through step 8, we changed the strength of the
uniform steering in two opposite directions while preserving background
flow. We measured half the separation of the step 16 centers along the
command in cells. On the 114 families with concentrated centers on
both axes at step 8, the average movements were as follows.

| Strength | Simulation | Six direct | Six JEPA | Twelve direct | Twelve JEPA |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 | 0 | 0 |
| ¼ | 0.307 | 0.304 | 0.241 | 0.265 | 0.249 |
| ½ | 0.615 | 0.597 | 0.477 | 0.528 | 0.490 |
| ¾ | 0.921 | 0.875 | 0.678 | 0.753 | 0.708 |
| 1 | 1.228 | 1.086 | 0.852 | 0.959 | 0.911 |

At full strength the signed perpendicular means in the same order
were 0.008, 0.046, 0.011, 0.023 and 0.044 cells. Opposite errors
can cancel. Across strengths the minimum selected concentration was
0.0786 in simulation, 0.003817 in forecasts and 0.004145 after
clipping. No center was ambiguous. Clipping negatives or including
all families still left the comparison inconclusive.

| Simulation minus predicted movement | Six pairs | Twelve pairs |
| --- | ---: | ---: |
| Direct slope deficit | 0.099 [0.045, 0.153] | 0.239 [0.156, 0.323] |
| JEPA slope deficit | 0.344 [0.240, 0.447] | 0.296 [0.216, 0.375] |
| Extra JEPA slope deficit | 0.244 [0.107, 0.382] | 0.056 [−0.067, 0.179] |
| Direct full lag | 0.142 [0.060, 0.223] | 0.269 [0.181, 0.357] |
| JEPA full lag | 0.376 [0.275, 0.478] | 0.317 [0.240, 0.394] |
| Extra JEPA full lag | 0.235 [0.083, 0.386] | 0.048 [−0.070, 0.167] |

Slopes fit all strengths through zero. Intermediate strengths are
outside the original training design. Brackets throughout give two-sided
95% t intervals over seed means or paired differences, conditional on
these families. They assume independent, approximately normal seed
contrasts. The 128 families do not provide 128 independent training
replicates. Replaying the same weights adds no independent evidence.

## Would stronger changes fix the response?

We [specified a second test](../plans/single-computer-ai-research/w43-response-scale.md)
after seeing the center results. This exploratory analysis includes
all 128 families. For each case we took half the difference between
opposite branches as a vector of 576 density changes. Its length ratio
`r` compares predicted to true size. Cosine `c` measures agreement
between the two spatial patterns. Gain along the true change is `r*c`
per case. The table gives means at full steering.

| Model | Length ratio | Cosine | Gain | Response error | Match true length | Best scalar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Six direct | 0.977 | 0.884 | 0.865 | 0.03749 | 0.03775 | 0.03504 |
| Six JEPA | 0.748 | 0.832 | 0.624 | 0.05226 | 0.05497 | 0.04945 |
| Twelve direct | 0.929 | 0.869 | 0.809 | 0.04096 | 0.04259 | 0.03914 |
| Twelve JEPA | 0.766 | 0.825 | 0.636 | 0.05319 | 0.05697 | 0.05083 |

Direct had higher length ratios in 18 of 18 pairs and higher cosines
in 16 of 18. The direct advantages were 0.230 [0.178, 0.281] and
0.163 [0.113, 0.212] in length ratio, 0.052 [0.004, 0.099] and
0.044 [0.003, 0.086] in cosine.

| JEPA minus direct response error | Six pairs | Twelve pairs |
| --- | ---: | ---: |
| Original | 0.01478 [0.00084, 0.02871] | 0.01223 [0.00060, 0.02387] |
| Match true length | 0.01722 [0.00169, 0.03275] | 0.01437 [0.00075, 0.02800] |
| Gap removed by matching | −0.00244 [−0.00506, 0.00017] | −0.00214 [−0.00434, 0.00006] |
| Best scalar, post hoc | 0.01442 [0.00136, 0.02747] | 0.01169 [0.00050, 0.02288] |
| Gap removed by best scalar | 0.00036 [−0.00164, 0.00236] | 0.00054 [−0.00047, 0.00156] |

Matching length increased both models' mean errors. The gap persisted.
Its change is uncertain. To see why length matching can hurt, divide
the squared error by the average squared norm of the two true fields.
Write E for the true response's squared norm divided by that same
denominator. The resulting error is `E * ((r - c)² + 1 - c²)`.
Scaling a prediction amplifies misplaced changes too. Holding the
pattern and midpoint fixed, the best possible nonnegative length ratio
is `max(0, c)`. After seeing the increase we computed this bound using
each true field. Neither intervention is usable at inference.

For the weaker commands the same ordering appeared. Each entry gives
mean gain followed by mean response error. At zero steering the two
branches matched exactly and gain was undefined.

| Strength | Six direct | Six JEPA | Twelve direct | Twelve JEPA |
| ---: | ---: | ---: | ---: | ---: |
| ¼ | 0.729 / 0.00612 | 0.511 / 0.00768 | 0.687 / 0.00667 | 0.517 / 0.00789 |
| ½ | 0.794 / 0.01672 | 0.560 / 0.02229 | 0.747 / 0.01846 | 0.567 / 0.02295 |
| ¾ | 0.838 / 0.02740 | 0.596 / 0.03784 | 0.786 / 0.03023 | 0.606 / 0.03884 |

Next, measure where the remaining errors occur in the plume core,
fronts and background with these same commands. A global score cannot
distinguish misplaced edges from errors throughout the plume.

## Reproduce the evidence

The [per-fit table](jepa-command-strength.csv) gives the selected
slope and full lag, then full-strength field diagnostics on everyone.
Use the original W17 and W19 saved product directories as SIX and
TWELVE. Choose unused absolute paths for NEW and OUT outside this
checkout. Use a configured local Tuldok store and CPU environment.
We ran Python 3.12.3, torch 2.14.0+cpu, NumPy 2.3.5 and safetensors
0.8.0. From the repository root run

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
p=examples/plume-jepa
python "$p/prepare_strength.py" "$SIX" "$TWELVE" "$NEW" --scale
git -C "$NEW" init
git -C "$NEW" add code project
git -C "$NEW" commit -m 'Freeze steering experiment and length diagnostic'
tu connect "$NEW/project" cpu "$(command -v python)"
tu build "$NEW/project" steps/scale --yes
tu products "$NEW/project" --save-to "$OUT"
python "$p/verify_strength.py" "$SIX" "$TWELVE" "$OUT" "$OUT-means.csv" --diagnostics "$OUT-diagnostics.csv"
```

The original runs added the scale analysis separately. Two extensions
of the equal displacement study and one fresh project produced identical
strength and scale tables byte for byte. The second step reused the
first run's output without rerunning prediction. First builds took
34–40 seconds and the added diagnostic took 5–9 seconds on this CPU.
Both older equal displacement results kept their run IDs.

The offline check reconstructed the forecasts with independently
fitted readouts, used Fourier coefficients for circular motion and
checked 23,040 steering and 18,432 scaling records per export to
1e-8 absolute and relative tolerance on both extensions. An initial
verifier error used the wrong cell's velocity for incoming material.
Correcting that check reproduced the simulator without changing any
results. The checks include zero steering, the original control at
full steering and direct vector calculations of the length correction.
