# W65 · Does the seed 97 advantage follow the starting teacher or the student?

## Decision before training

The [weight and window intervention](w63-seed-97.md) reset the student
and its moving-average teacher together. Separate them on the same
ordered stream of training windows (97). Cross six intact student
draws (encoder and predictor together) with six initial teacher draws
from seeds 71, 83, 97, 109, 127 and 139. For every cell train both the
full and center-projected teacher variants from scratch. Use the same
687 updates, EMA rate 0.01, calibration families and evaluation as W63.
Only the starting target network changes at fixed student and view.

Let G(s,t) be the full minus center relative sharp density error in
percentage points. Negative favors full. For each other seed k compare
G(k,97), G(97,k) and G(k,k) to G(97,97). Record the student, teacher
and joint shifts and the joint shift minus both single shifts. Credit
a component with most of the shift only if all five single shifts are
positive, the mean joint shift is positive and the mean single shift
exceeds half the joint mean both overall and after every donor omission.
Both or neither may pass. Also average each component over all six
settings of the other. Compare mismatched versus matched absolute
errors separately for each arm, weighting the 30 and 6 cells equally
within each group. A mismatch changes the starting alignment too.

Ordinary density and ordinary and sharp learned edge magnitude are
secondary. This is a targeted follow-up on selected fits with shared
cases and a single window order. Avoid population and independent
replication claims.

Pilot two seeds at eight updates before the full study. Require exact
W63 matched controls, independent checks of initial weights and ordered
windows, readout and field error checks within 1e-8, replay from a Git
bundle in new storage with fresh run IDs, equal reports, tensors,
forecasts and scores, and zero planned rebuilds. Use CPU with CUDA
hidden, four single-thread jobs and a shared 5 GiB limit without swap.
Retain projects, backups, ancestry, results and failures.
