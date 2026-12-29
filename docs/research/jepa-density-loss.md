# Can density supervision help JEPA without losing spatial information?

## W26 protocol

The paired plume studies found less density information accessible
through a local linear readout after JEPA training than after direct
training. Changing target normalization failed to improve density
reliably. Test a different intervention, changing only the coefficients
of two objectives on the same network. Write L for smooth L1 on
normalized teacher features and D for smooth L1 on future density
from a learned pointwise linear head. Fit L, L + 0.1 D, L + D and D.
Evaluate both losses and update the EMA in every arm. Use local
normalization throughout. The zero coefficient is applied inside the
graph. Keep optimizer, clipping and schedule unchanged. Head parameters
exist everywhere, but receive no loss gradient in the L arm.

Reuse eight W24 seeds (203, 211, 223, 227, 233, 239, 251 and 263)
and the 96 training families starting at 6000000. Match initialization,
all 687 updates of eight samples and estimated convolution work.
Require L to reproduce the W24 encoder and predictor weights. Use
one CPU thread per trainer with CUDA hidden. Fit all readouts afresh
on 32 ordinary calibration families starting at 16000000. Test 64
fresh families starting at 17000000 in ordinary and half-width
conditions. Keep both futures together. Check initial state hashes
and IDs. No model selection, optional stopping or tuning.

The primary contrast is sharp density error for L + D minus L.
Require a decrease over one percentage point with the paired two-sided
95% t interval across eight seeds excluding zero. Report each dose
and endpoint. Do not pool replays. Inference assumes independent,
approximately normal seed contrasts for these fixed panels.

Keep every outcome. Descriptively compare signed gradient components
decoded from a single location against components decoded from aligned
neighbor differences, and magnitude predicted directly. All probes
use frozen predicted features, ridge 0.01 and a free intercept. Score
relative L2 on density or gradient magnitude, averaging first across
two futures, then families and seeds. Record both unweighted gradient
norms and their cosine at the predictor output on steps 1, 32, 128
and 687 before updating. These diagnostics describe the local learning
signals, not parameter gradients or the optimizer's actual step.

Verify original weights, sampled streams, evaluator predictions, scores
and intervals. Rebuild from an empty store and clean checkout. Require
identical weights and forecasts across builds and independent probe and
score agreement within 1e-8 absolute and relative tolerance. Retain
the project and audit scripts. Check whether Tuldok can show a tradeoff
across the same fits without treating the different probes as replicates.

## Outcome

**Equal weights failed the primary test.** On sharp plumes the density
error changed by −0.40 percentage points (95% paired t interval −3.67
to +2.87). Three of eight seeds improved. The interval remains compatible
with a useful benefit or harm. The lighter weight is worth testing on
new data. Selecting it here would use the test panel for tuning.

| Sharp panel, lower is better | L | L + 0.1 D | L + D | D |
| --- | ---: | ---: | ---: | ---: |
| Density | 30.22% | 29.17% | 29.82% | 26.86% |
| Front strength from local signed components | 43.80% | 43.75% | 47.81% | 65.53% |
| Front strength from neighbor differences | 35.07% | 34.72% | 33.86% | 30.48% |
| Front strength learned directly | 55.09% | 54.96% | 55.06% | 58.69% |

Relative to L, D had worse local signed-component results for every
seed, by 21.73 points on average (descriptive interval +18.66 to
+24.80). Six of those seeds also improved on density. They demonstrate
a tradeoff under the same initialization, data, architecture, updates
and probe procedure. Giving the probe neighboring differences changed
the mean ranking again. This replicates the effect of spatial access
when the loss coefficients are the only training intervention.

Only two of eight L + D fits improved density while losing local front
accuracy. One improved both. For L + 0.1 D, one improved density at
the expense of local accuracy and four improved both. The evidence
does not support an inevitable tradeoff for mixed training.

## Why equal coefficients are hard to interpret

At step 1, the norm of D's gradient at the predictor output was on
average 8.56 times the norm for L. In the equal-weight arm, D had
the larger norm in all eight seeds at each of the four measured
steps. By step 687 the mean ratio was 2.42. A coefficient of 0.1
produced a mean weighted ratio of 0.86 at step 1. These ratios average
within-seed ratios, not the norms separately.

In the equal-weight arm, the two gradients had negative cosine in
five seeds at step 32 and none at step 128. Persistent opposition is
a poor description of these snapshots. Their relative scale is a
plausible contributor. The gradients through the network, the clipping
threshold and AdamW can all change the effective balance. A stronger
test would intervene on gradient scale before the optimizer and verify
the effect on actual parameter updates.

See [per-seed errors as fractions](jepa-density-seeds.csv) and
[the unweighted gradient measurements](jepa-density-signals.csv).
A zero-weight signal is diagnostic only. The head in L receives no
supervised learning signal and the EMA in D supplies no loss gradient.

## Verification and workflow

On December 28, 2026 Tuldok 9d7f49ba built project 94ef520 in two
isolated stores with CPU PyTorch 2.14.0. Each build recorded 65
successful products and then scheduled zero additional work. All
weights, forecast arrays, objective traces and gradient diagnostics
matched. The audit checked 21,984 weighted losses per build, reproduced
step 1 gradients using the closed-form derivatives and checked the
original JEPA tensors against the
[normalization study](https://github.com/MrScripty/Tuldok/pull/412).
The independent probe calculation used augmented least squares and
wrapped differences, sharing the model forward pass. It checked all
32,768 individual errors and reproduced Tuldok's fit intervals for
density and local signed gradients on sharp plumes.

Both Git bundles, products, source, interactive paired results and
audit are in the private jepa-density-loss-2026-12-28 collection.
At 60a35dc0, the recorded seed selector recovered each outcome with
a separate call. The matrix-only secondary outcome option refused the
ordinary benchmark. Establishing which seeds improved both metrics
needed a separate join, including checks for direction and matching
evaluations. That is an opportunity for the paired report.
