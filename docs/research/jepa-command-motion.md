# Do plume forecasts lag behind the steering command?

Moving the prediction a little further in the direction of known
steering lowered density error for **all 18 earlier JEPA fits and 17
of 18 direct fits**. This worked on new plumes without seeing the
future or retraining. A predictable position error contributes to the
pattern in the [original comparison](jepa-readouts.md). Both training
methods share it. The experiment leaves its origin open.

## Transfer to the original six and twelve pairs

After the calibration study below we [specified a separate
test](../plans/single-computer-ai-research/w41-original-pairs.md).
We froze the mean fraction of steering displacement from that study
for each objective, 41/192 for direct and 7/24 for JEPA. We applied
these to the original models on 128 fresh sharp families, with both
futures, using the original relative L2 score. Lower is better.
Each bracket is a two-sided 95% interval in percentage points.

| Pairs | Model | Raw density | Shifted | Gain over raw | Gain over sideways | Gain over reversed |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 6 | Direct | 26.49% | 25.86% | 0.63 [0.12, 1.15] | 2.59 [2.03, 3.15] | 4.91 [4.12, 5.70] |
| 6 | JEPA | 31.35% | 28.26% | 3.08 [2.75, 3.42] | 5.72 [5.11, 6.33] | 10.55 [9.91, 11.19] |
| 12 | Direct | 27.58% | 26.36% | 1.23 [0.82, 1.63] | 3.00 [2.75, 3.24] | 5.81 [5.30, 6.32] |
| 12 | JEPA | 31.53% | 29.04% | 2.49 [1.86, 3.12] | 5.14 [4.63, 5.66] | 9.43 [8.57, 10.28] |

**Transfer passed** all twelve lower bounds. The two direction controls
used the same shift length as the correction. All fits beat both.
One six-pair direct fit did worse than leaving its forecasts alone.

As an additional analysis, the JEPA minus direct density gap shrank
by 2.45 [1.74, 3.16] points in six pairs (6/6) and 1.26 [0.51, 2.01]
in twelve (10/12). The remaining gaps were +2.40 [−2.98, 7.79] and
+2.69 [−0.52, 5.90]. Neither establishes equivalence.

### Why the front measurement matters

We measured the strength of the plume boundary two ways. One uses
neighboring densities to calculate the gradient. The other trains a
local readout to predict its magnitude. We moved the density before
taking gradients and shifted the learned map by the same amount.
Positive gaps favor direct. The swing is the derived gap minus the
learned gap. See [every fit](jepa-motion-transfer.csv) for all controls.

| Pairs | JEPA minus direct, points | Raw | Shifted |
| --- | --- | ---: | ---: |
| 6 | Derived | 4.94 [−0.94, 10.83] | 2.99 [−2.82, 8.81] |
| 6 | Learned | −3.40 [−8.03, 1.22] | −4.44 [−9.24, 0.36] |
| 6 | Swing | 8.35 [0.74, 15.95] | 7.43 [−0.16, 15.03] |
| 12 | Derived | 4.46 [0.81, 8.12] | 3.18 [−0.26, 6.62] |
| 12 | Learned | −5.55 [−7.63, −3.48] | −6.61 [−8.48, −4.74] |
| 12 | Swing | 10.02 [6.25, 13.78] | 9.79 [6.12, 13.46] |

All 18 corrected swings were positive. Only the twelve-pair interval
passed the persistence check. Only the six-pair reduction passed its
check, 0.91 [0.40, 1.42] versus 0.22 [−0.20, 0.65] points. The
calculated gradient gave lower mean error than the learned magnitude
for both models. JEPA's advantage concerns the comparison *within*
the learned route. Moving the plume preserved that distinction.

## Where the correction came from

The [first protocol](../plans/single-computer-ai-research/w41-command-motion.md)
used twelve frozen pairs from the conservation study. We summed spatial
mean velocities over eight forecast steps. For each width and fit,
64 calibration families determined how far to slide the periodic
prediction along this vector, searching −1 to +1 in steps of 1/16.
We repeated the search perpendicular to the command. Translation
preserved the mean and spectral magnitudes. Both models still
received the true commands. We scored 128 other families using
**squared** relative L2 error. These scores have different units from
the transfer table.

| Width | Model | Raw | Along | Perpendicular |
| --- | --- | ---: | ---: | ---: |
| Sharp | Direct | .078488 | .068362 | .078575 |
| Sharp | JEPA | .098322 | .081077 | .098322 |
| Ordinary | Direct | .020504 | .018663 | .020504 |
| Ordinary | JEPA | .028886 | .024937 | .028886 |

All sharp along-command choices were positive. Perpendicular fits
selected zero in 10/12 direct and 12/12 JEPA runs.
[Per-fit coefficients and scores](jepa-command-motion.csv) include
the descriptive ordinary-width and front checks.

| Sharp contrast | Mean [95% interval] | Positive pairs |
| --- | ---: | ---: |
| Raw JEPA minus direct G | .019834 [−.002667, .042335] | 9 |
| JEPA gain J | .017245 [.014091, .020399] | 12 |
| Direct gain D | .010126 [.007650, .012602] | 12 |
| Extra gain J−D | .007119 [.002952, .011286] | 10 |
| Extra perpendicular gain R | .000087 [−.000043, .000217] | 2 |
| Direction contrast J−D−R | .007032 [.002839, .011225] | 10 |
| Twice extra gain minus G | −.005596 [−.023160, .011969] | 4 |
| Remaining gap | .012715 [−.007035, .032464] | 9 |

**The initial joint criterion missed.** G crossed zero. The other
three required intervals excluded zero, but the majority test was
conditional on all four. We cannot say how much of a general JEPA
disadvantage this explains.

All intervals use paired t contrasts across trained seeds conditional
on fixed panels. We averaged futures within family and families within
fit. Both cohorts share a simulator and test panel. All seeds have been
studied before. A shift cannot repair a distorted shape. Unequal
corrections also complicate attribution. Next, apply each fraction to
both objectives and compare at equal displacement. These observations
alone cannot isolate the training loss, architecture or data generator.

## Reproduction

Use a local Tuldok database, Python 3.12.3, CPU PyTorch 2.14.0,
NumPy 2.3.5 and safetensors 0.8.0. Set W33, SIX and TWELVE to the
conservation, readouts and replication product exports respectively.
Choose unused absolute paths NEW and OUT outside the repository.
Run from its root.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
p=examples/plume-jepa
python "$p/prepare_motion.py" "$W33" "$NEW"
git -C "$NEW" init
git -C "$NEW" add code project
git -C "$NEW" commit -m 'Freeze the motion protocol and weights'
tu connect "$NEW/project" cpu "$(command -v python)"
tu build "$NEW/project" steps/motion --yes
python "$p/prepare_motion.py" "$W33" "$NEW" --transfer "$SIX" "$TWELVE"
git -C "$NEW" add code project
git -C "$NEW" commit -m 'Test transfer with frozen multipliers'
tu build "$NEW/project" steps/transfer --yes
tu products "$NEW/project" --save-to "$OUT"
python "$p/verify_motion.py" "$W33" "$OUT" "$OUT-motion.csv"
python "$p/verify_transfer.py" "$SIX" "$TWELVE" "$OUT" "$OUT-transfer.csv"
```

Each project retained the original motion run after adding transfer.
The two CPU projects took 31.3 and 24.4 seconds for motion, then
16.4 and 17.4 for transfer, measured around the build commands.
They produced byte-identical tables. Separate NumPy readouts and
spatial interpolation checked all 73,728 rows per project and the
calibration choices at absolute and relative tolerance 1e−9.
