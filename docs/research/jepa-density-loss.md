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
