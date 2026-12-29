# Does JEPA gain more if we move both forecasts equally?

**Yes, on this simulator.** On 128 new sharp plume families, applying
the same position correction to each model reduced JEPA's density
error more than direct prediction's. This held at two different
distances in both the original six pairs and the twelve-pair replication.
Unequal corrections cannot fully explain the previous result.

The [earlier experiment](https://github.com/MrScripty/Tuldok/pull/446)
moved each forecast further in the direction of commanded steering.
The correction learned on a separate cohort was 41/192 of that motion
for direct prediction and 7/24 for JEPA. Giving JEPA a longer shift
could have affected the comparison. Here both models received each
distance, with the networks, readouts, commands and cases held fixed.
We used no future observations to choose a correction.

## Density

These are relative L2 errors as percentages. Lower is better.

| Pairs | Model | No shift | Short, 21.35% | Long, 29.17% |
| --- | --- | ---: | ---: | ---: |
| 6 | Direct | 25.932 | 25.193 | 25.952 |
| 6 | JEPA | 30.799 | 27.885 | 27.593 |
| 12 | Direct | 26.962 | 25.663 | 26.175 |
| 12 | JEPA | 31.113 | 28.633 | 28.495 |

Gains below are reductions in error, in percentage points. Extra gain
is JEPA's reduction minus the direct model's. Brackets give two-sided
95% paired t intervals. The last column counts positive extra gains.

| Pairs | Shift | Direct gain | JEPA gain | Extra gain | Positive |
| --- | --- | ---: | ---: | ---: | ---: |
| 6 | Short | 0.739 [0.138, 1.341] | 2.914 [2.638, 3.191] | 2.175 [1.443, 2.907] | 6/6 |
| 6 | Long | −0.020 [−0.941, 0.902] | 3.206 [2.803, 3.610] | 3.226 [2.149, 4.303] | 6/6 |
| 12 | Short | 1.300 [0.896, 1.703] | 2.480 [2.073, 2.887] | 1.180 [0.646, 1.714] | 11/12 |
| 12 | Long | 0.787 [0.148, 1.426] | 2.618 [1.999, 3.236] | 1.831 [0.984, 2.677] | 11/12 |

The [primary criterion](../plans/single-computer-ai-research/w42-equal-motion.md)
passed all four contrasts. The separate requirement that both models
benefit at both distances missed on the six direct fits with the longer
shift. Both shifts helped all 18 JEPA fits. The shorter one helped 17
direct fits and the longer helped 13. Mean density error still favored
direct at both distances. All four remaining gap intervals include zero.

### How much did the unequal treatment change the result?

Reapplying the earlier rule here narrowed the density gap by 2.467
[1.698, 3.236] points in six pairs and 1.318 [0.610, 2.026] in twelve.
Relative to the short shift for both, the unequal rule gives JEPA extra
motion. Relative to the long shift for both, it spares direct the extra
motion. Those changes have opposite effects.

| Pairs | JEPA gain from going longer | Direct gain from going longer | Difference |
| --- | ---: | ---: | ---: |
| 6 | 0.292 [0.138, 0.446] | −0.759 [−1.101, −0.417] | 1.051 [0.659, 1.444] |
| 12 | 0.138 [−0.082, 0.357] | −0.512 [−0.754, −0.271] | 0.650 [0.330, 0.971] |

Moving further helped 14 of 18 JEPA fits and hurt 17 of 18 direct
fits relative to the shorter move. A very large apparent advantage
in correction can therefore partly reflect pushing the control too far.

## Front strength

The table shows JEPA minus direct error in percentage points.
Positive favors direct. We either calculate gradient magnitude from
shifted density or shift the learned magnitude prediction directly.
The swing subtracts the learned gap from the calculated gap.

| Pairs | Shift | Calculated | Learned | Swing |
| --- | --- | ---: | ---: | ---: |
| 6 | None | 5.118 | −2.882 | 8.000 [1.386, 14.614] |
| 6 | Short | 3.596 | −3.601 | 7.196 [0.508, 13.885] |
| 6 | Long | 2.739 | −3.796 | 6.535 [−0.030, 13.100] |
| 12 | None | 4.834 | −4.517 | 9.351 [5.591, 13.110] |
| 12 | Short | 3.892 | −5.266 | 9.158 [5.433, 12.883] |
| 12 | Long | 3.279 | −5.480 | 8.759 [5.177, 12.340] |

The swing stayed positive in every pair. Three corrected intervals
cleared the persistence test. The six-pair long shift missed. For the
twelve pairs with a short shift, the calculated gap was 3.892
[0.366, 7.419] points and the learned gap was −5.266 [−7.000, −3.532].
The calculated route gave lower average error for both models.
JEPA's advantage within the learned route survives controlling for
this particular location error.

We averaged the two futures within each family and families within
each fit. The intervals assume approximately normal independent seed
contrasts on a fixed panel. Both cohorts used the same new families
and earlier weights. Correcting the outputs does not identify which
training decision, feature or simulator property produced the error.
Next, hold the initial field fixed, vary steering amplitude and directly
measure the uncorrected response of the plume center.

## Reproduction

Use the [original readout](jepa-readouts.md) and
[replication](../../examples/plume-jepa/REPLICATION.md) product exports
as SIX and TWELVE. Set NEW, OUT and MEANS to new absolute paths outside
this checkout. Use Tuldok with PostgreSQL, Python 3.12.3, CPU PyTorch
2.14.0, NumPy 2.3.5 and safetensors 0.8.0. From the repository root run

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
p=examples/plume-jepa
python "$p/prepare_equal.py" "$SIX" "$TWELVE" "$NEW"
git -C "$NEW" init
git -C "$NEW" add project code
git -C "$NEW" commit -m 'Compare equal shifts on fresh families'
tu connect "$NEW/project" cpu "$(command -v python)"
tu build "$NEW/project" steps/equal --yes
tu products "$NEW/project" --save-to "$OUT"
python "$p/verify_equal.py" "$SIX" "$TWELVE" "$OUT" "$MEANS"
```

For an existing private clone of the motion study, use its root as NEW
and append `--extend` to preparation. Omit Git initialization.
The preparation checks source files and weights against the imports.
Use trusted projects only.

The two extensions retained both earlier runs and took 12.0 and
11.6 seconds around the new build. Independent ridge reconstruction
and Fourier shifts matched all 27,648 rows per copy to absolute and
relative tolerance 1e−9. Both output files and a third stand-alone
build were byte-identical. [Per-fit values](jepa-equal-motion.csv)
use fractions. The verifier prints percentage points and all contrasts.
