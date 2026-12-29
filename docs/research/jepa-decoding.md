# How much density can we recover from frozen plume features?

## What the two interventions tell us

**A more expressive readout helped all 60 models. The density gap
persisted.** We tested whether JEPA's weaker density scores came
from requiring a linear relationship between local features and
density. We then tested whether the model responds too weakly to
a change in commands. Both factors matter, but neither intervention
explains away the average lead of direct training here.

Three cohorts saw the same fresh test and calibration families.
Each cell below shows **JEPA / direct** mean relative density error
in percent on sharp plumes. Lower is better. These scores measure
density itself. In the [original comparison](jepa-readouts.md)
the density route was scored on the strength of the resulting front.

| Frozen pairs | Affine | Quadratic | Change in gap, points (95% paired interval) |
| --- | ---: | ---: | ---: |
| Latest twelve, primary | 31.14 / 27.39 | 28.21 / 24.84 | −0.38 (−1.58 to +0.81) |
| Original six | 30.93 / 26.29 | 28.90 / 23.50 | +0.75 (−1.26 to +2.77) |
| Replication twelve | 32.56 / 27.93 | 29.85 / 25.06 | +0.16 (−1.19 to +1.51) |

All 60 improved individually. The gap narrowed in only 6 of the
12 primary pairs. The interval includes both a useful improvement
and a wider gap. The primary criterion failed.

Using the activations immediately **before** normalization made the
affine probe worse, with 41.49 / 35.55% on the latest twelve. The
quadratic probe on those earlier features reached 28.13 / 24.20%.
Normalization makes density easier to extract linearly here.
The gap is already visible upstream. This comparison changes the
features available to a probe after training. It does not test what
would happen if we removed normalization during training.

## What did the networks miss?

For each scene the simulator starts from one density field and follows
two different sequences of commands. Averaging the two predictions
shows what they have in common. Half their difference shows the
predicted response to changing the commands. Every model had lower
mean error with the correct futures than with swapped futures under
both final-layer readouts.

For the primary quadratic comparison, **65% of the gap in squared
error** came from the differing response. The other 35% came from
the shared pattern. The response shares were 66% and 58% in the
other cohorts. These percentages use the energy measure below.
They do not divide the original relative L2 scores into parts.

We projected the predicted difference onto the true difference.
A value of one means the prediction has the right amplitude along
that spatial pattern, even if it includes errors elsewhere.

| Quadratic readout | JEPA gain | Direct gain |
| --- | ---: | ---: |
| Latest twelve | 0.677 | 0.867 |
| Original six | 0.665 | 0.907 |
| Replication twelve | 0.663 | 0.879 |

## Does amplifying the response fix it?

We learned one multiplier per frozen model on new calibration
families. On fresh tests the JEPA multiplier averaged 1.083. Its
gain rose from 0.643 to 0.693. The squared response error **along**
the true pattern fell from 0.02408 to 0.01874, but the squared
error **orthogonal** to that pattern rose from 0.02595 to 0.03024.
A larger response amplifies both the desired signal and mistakes
in the spatial pattern. This does not identify a specific displacement.

| Paired forecasts | Original JEPA / direct | Rescaled JEPA / direct | Change in gap, points |
| --- | ---: | ---: | ---: |
| Latest twelve | 28.49 / 24.91% | 28.28 / 24.80% | −0.091 |
| Original six | 29.29 / 23.41% | 29.14 / 23.29% | −0.026 |
| Replication twelve | 30.15 / 24.95% | 30.00 / 24.82% | −0.019 |

JEPA improved on every seed. Direct improved on 28 of 30, with
an average multiplier below one in each cohort. The primary interval
for the gap change was −0.242 to +0.060 points, missing the second
criterion too. Both forecasts must be available for the correction.

See [all seed means](jepa-decoding.csv). Errors use fractions there.
The data support weaker recovery of the response to commands with
these fixed local probes. More flexible spatial decoding, optimization
and the training objective remain possible contributors. All three
cohorts share a simulator and these test panels. They cannot establish
a general limitation of JEPA or permanent information loss.

## W35 protocol

The direct model had lower mean density error with an affine probe.
Is that advantage sensitive to nonlinear access to the same features?
Do we see a different result immediately before the last normalization?

Freeze the [six pairs](jepa-readouts.md), the [twelve-pair replication](../../examples/plume-jepa/REPLICATION.md)
and the twelve [constraint study](https://github.com/MrScripty/Tuldok/pull/426)
pairs. Keep cohorts separate. Use the last cohort as primary.
No model updates, additional inputs or neighborhood access. At each
location use the same 16 features before or after the final layer
normalization. Verify the post-normalization activations against the
original forward pass. Compare affine ridge with ridge on all linear
and unique quadratic terms. Keep raw feature units, a free intercept,
penalty 0.01 on every other coefficient and the same labels. Increasing
capacity also changes the effective regularization.

Use fresh ordinary calibration scenes 57000000–57000031 and test
scenes 58000000–58000063. Test both ordinary and half-width sharp
plumes with identical commands. Keep both futures together. Evaluate
at step 16 from step 8. Score relative L2 for density and for the
gradient magnitude calculated from that density. Average futures
within family and families within seed. Check whether each model
beats the same prediction scored against the opposite future. This
control asks whether the predictions distinguish the commands.

Primary contrast on sharp density after normalization is the change
in JEPA minus direct error when replacing affine with quadratic.
Require the upper endpoint of a two-sided 95% paired t interval below
−0.01 (gap narrows by more than one percentage point). Use all twelve
matched seeds with equal weight, assuming approximately normal
independent seed differences conditional on this panel. Report both
arms and the residual gap. A smaller gap caused by degrading direct
training alone is not evidence of improved JEPA decoding. All other
comparisons are descriptive. No tuning, selection or pooling.

Use one CPU thread and hidden CUDA. Check all results against the
independent replay exports and an alternative ridge solve using
augmented least squares, retaining per-future values. Require exact
score replay and agreement within 1e-7 absolute and relative tolerance
between solvers. Verify source identities and preserve the fitted
decoders. Failure to recover density with this probe cannot establish
that the information was destroyed.

## Exploratory follow-up on command response

The quadratic readout helped both models without closing the gap.
Swapping the two true futures increased errors for both. Do the
remaining differences reflect what the two forecasts share, or
how they respond to different commands from exactly the same frame?

For each sharp family split the two field errors into their midpoint
and half-difference. Divide the squared norm of each by mean target
energy across the two futures. Their sum must equal total squared
error divided by total target energy. Unlike the primary metric,
this measure weights both futures by their energy within each family
and does not take the square root. Compare both contributions, plus
the predicted half-difference projected onto the true half-difference
(a gain of one recovers its amplitude along that direction). Report
the effect on each cohort separately using both final-layer probes.

Rebuild predictions from saved coefficients and the verified frozen
models. Check per-future scores against the first analysis and compare
the decomposition across independently built checkpoints. No further
training, selection, tuning or inferential claims.

## Intervention on a new panel

All three cohorts showed a weaker projection onto the true change
for JEPA. Raising amplitude may help when the change points in the
right direction. It may also amplify errors in the predicted pattern.
Test this on independent families with the fixed quadratic readout
after normalization. No further changes to the networks or probes.

For each model obtain one positive multiplier from the **predicted**
half-differences and true half-differences on 32 sharp calibration
families starting at 59000000. Minimize the sum of squared errors
weighted by inverse family target energy, using one common scalar
per model. Use zero if the optimum is negative. Freeze the multiplier
and apply to 64 sharp families starting at 60000000. Preserve the
predicted midpoint. Keep both forecasts in each family and never
consult test labels to choose the multiplier. This diagnostic needs
both possible commands from the same initial frame. It is not a
single-future forecasting method.

For the constraints cohort, require the upper endpoint of the paired
95% t interval for the change in JEPA minus direct relative density
error to be below −0.01. Report both arms, multipliers, before and
after gains, and squared error in the true change direction and
orthogonal to it. Treat the earlier cohorts as descriptive checks.
Compute relative L2 per future as above. Verify exact replay and
check fitted multipliers by a separate scalar least-squares solve.

## Reproduce the frozen analysis

Use the [CPU environment](../../examples/plume-jepa/REPLICATION.md)
from the repository root. Choose `six`, `twelve` or `constraints`
and set `saved` to the corresponding original product export. It
must contain all recipes with their original names. Set `out` to a
new path. Keep the original inventory protected. The optional
[offline subset](https://github.com/MrScripty/Tuldok/pull/428) can
replace the full export here.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
example=examples/plume-jepa
python "$example/decode_density.py" "$cohort" "$saved" "$out"
python "$example/decode_density.py" "$cohort" "$saved" "$out-alternate" --alternate
python "$example/command_response.py" "$saved" "$out" > "$out/response.csv"
python "$example/scale_response.py" "$saved" "$out" > "$out/intervention.csv"
```

The first command writes the fitted coefficients, a report with
source run IDs and the paired contrast, and per-future scores indexed
by subject, layer, method, domain and metric. The second uses augmented
least squares. Repeat the first command with an independently rebuilt
export. Compare the arrays in both NPZ files by key. For the intervention
average the two future errors per row, average families per seed and
subtract original from scaled within each arm. Subtract the direct
change from the JEPA change within seed. Use the same paired t procedure
as for the first contrast.

### Evidence on December 28, 2026

Protocol e0a37b9d preceded the first run at ae64caae. All 240 coefficient
vectors and 184,320 observations matched exactly on independent exports.
Maximum absolute discrepancies between solvers were below 1e-8 for
coefficients and 1.6e-10 for scores. Both solvers share the simulator,
forward pass, design matrix and evaluation. Full-export analysis took
9.27, 16.99 and 19.10 seconds for the original six, replication and
latest twelve on Python 3.12.3 and PyTorch 2.14.0+cpu.

Protocol d79271bc followed the first results. We evaluated the quadratic
forms independently of feature expansion and checked all 15,360 final
sharp density scores. Intervention protocol bde0e9a5 preceded the new
panel. The two response analyses each reproduced all 7,680 paired
family records exactly on replay. Twelve focused tests passed.
