# Can paired training improve JEPA's response to commands?

## W37 protocol

[The decoding study](https://github.com/MrScripty/Tuldok/pull/429)
found weak recovery of the difference between two futures from
one frame. Can we improve it by changing the training signal itself?

Use three action-conditioned JEPA arms. Each update shows the same
four sampled starting frames, each with both possible commands and
their corresponding simulated futures. Use smooth L1 between the
predicted and moving-average target features. Define the response
as half of the first feature map minus half of the second.

* Base uses only the standard feature loss.
* Paired adds four times the smooth L1 loss between predicted and
  target responses, comparing commands from the same frame.
* Rotated adds the same loss and weight after cyclically shifting
  the second branch by one example for both prediction and target.
  This compares across batch positions. Chance duplicate draws
  remain possible. Record their count.

Changing the pairing changes the scale and distribution of differences.
It tests the effect of the matching rule, without isolating all of
its optimization consequences. Report against both controls so that
degrading rotated training cannot be mistaken for a gain over base.

Use seeds 1709, 1721, 1723, 1733, 1741, 1747, 1753, 1759, 1777,
1783, 1787 and 1789. Share initial weights, draws, optimizer, learning
rate, teacher updates, 687 updates and 8 forecasts per update within
seed. Use the [replication network](../../examples/plume-jepa/REPLICATION.md).
Sample with replacement from 96 training families starting at 61000000,
both trajectories and every start from 8 to 40 inclusive. At each
start simulate both command sequences for eight steps from that
same state. Exclude the shared prefix from candidate start times.

Fit frozen affine ridge readouts on 32 ordinary calibration families
starting at 62000000 using penalty 0.01 and a free intercept. Test
ordinary and sharp versions of 64 families starting at 63000000,
forecasting step 16 from step 8. Keep all families disjoint across
splits. Record per-family mean relative density error across the two
futures and mean relative error of directly decoded gradient magnitude.
Record response error as squared error of the predicted density
half-difference divided by mean target field energy across the two
futures. Record gain as the projection of the predicted half-difference
onto the true one divided by squared length of the true half-difference.

The primary comparison is paired minus rotated on sharp plumes.
Require the upper endpoint of the 95% paired t interval for response
error change below −0.005 and for density error change below +0.005.
Use equal family weights per fit and one vote per matched seed.
Assume independent approximately normal seed differences on the fixed
panel. Other measurements are descriptive. Keep all outcomes. No
tuning or selecting checkpoints. No conclusions about other model families.

Use CPU PyTorch with one thread per command, CUDA hidden and at most
four trainers or evaluators in parallel. Run a separate quick wiring
check (seeds 1801 and 1811, families from 64000000, eight updates).
Build again from a clean clone into independent storage. Require
identical tensors and scores on replay. Independently check paired
training data, initialization and draws, ridge, forecasts, observations
and interval calculations, sharing the simulator and frozen forward
pass. Use 1e-8 absolute and relative tolerance for numerical checks.

## Exploratory check on the shared pattern

The first analysis showed a lower mean response error against the
rotated control but slightly higher density error. Decompose each
pair's squared field error into the energy of the error in the midpoint
and the energy of the error in the half-difference. Normalize both by
mean target energy for that pair. Check the sum against the full
squared error per family. This energy ratio differs from the mean of
the two relative L2 errors. Report both. Examine the same measurements
for the families where the direction of the average response effect
differs from the overall change. No exclusions, new tests or tuning.
