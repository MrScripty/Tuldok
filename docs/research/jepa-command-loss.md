# Can paired training improve JEPA's response to commands?

## What changed when we trained on the difference?

**The model became more responsive, but the main comparison missed
both requirements.** Giving JEPA an extra loss on the difference
between two possible futures reduced mean response error on sharp
plumes by 14.4% relative to ordinary JEPA. A control using different
scenes for the extra loss also improved. The results leave open
how much of the change actually requires the correct pairing.

All models saw the same paired examples. The control called rotated
cyclically shifted which second example entered the extra loss.
The density and front columns below are relative L2 errors.
Response error measures the squared error in the difference between
futures, scaled by the energy in the target fields. Lower is better
for those three metrics. Gain measures the amplitude along the true
pattern of change. A gain of one matches that component.

| Sharp plumes | Response error | Gain | Density error | Learned front error |
| --- | ---: | ---: | ---: | ---: |
| Base | 0.04718 | 0.671 | 29.13% | 53.69% |
| Rotated | 0.04372 | 0.730 | 28.27% | 53.88% |
| Paired | 0.04040 | 0.738 | 28.58% | 51.91% |

Compared with the rotated control, paired training changed response
error by −0.00332 (95% paired t interval −0.00789 to +0.00126).
The upper bound needed to be below −0.005. Density changed by
+0.31 percentage points (−1.48 to +2.09). The upper bound needed
to be below +0.50 points. Both intervals include zero. Against base,
response error changed by −0.00678 (−0.01238 to −0.00118), a
descriptive comparison.

Paired training improved the directly learned front estimate on
10 of 12 seeds against each control. The mean improvement was
1.78 points against base and 1.97 against rotated. These are
secondary outcomes. On ordinary plumes mean response error was
0.01586 for base, 0.01457 for rotated and 0.01352 for paired.
See [all 36 fits](jepa-command-loss.csv) for both domains.

## Why did response and density disagree?

A model can get the difference between two futures right and still
put the same error into both forecasts. On sharp plumes the paired
loss improved the differences but increased errors in the shared
midpoint. These two components add to the ratio of total squared
error to total target energy within each family. This diagnostic
weights the two futures by target energy before averaging families.
It differs from the original mean relative L2 score.

| Sharp plumes | Shared midpoint | Response | Total |
| --- | ---: | ---: | ---: |
| Base | 0.04385 | 0.04718 | 0.09104 |
| Rotated | 0.04177 | 0.04372 | 0.08549 |
| Paired | 0.04708 | 0.04040 | 0.08748 |

Relative to rotation, the midpoint cost of 0.00531 exceeded the
response saving of 0.00332. Paired training improved mean response
in 59 of 64 families. In 37 of those families mean density error
got worse. Relative to base, paired training improved response in
61 of 64 families. The remaining families 63000001, 63000023 and
63000048 also had larger midpoint and density errors. Family 63000023
was worse than both controls on all three measures. The families
share trained models. They do not provide 64 independent training
replicates.

The experiment identifies a tradeoff in these predictions. It does
not prove an inherent limit on JEPA. The two auxiliary losses change
the gradient scale and distribution as well as which examples are
compared. A useful next control would keep the same paired batches
and isolate how much learning signal goes to the midpoint.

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

## Reproduction and checks on December 28, 2026

Use the [replication CPU environment](../../examples/plume-jepa/REPLICATION.md)
with a new project path in `root`, an isolated Tuldok home and
PostgreSQL database. Add `--quick` to preparation and verification
for the wiring check. The first full comparison needs the full set
of twelve seeds.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
example=examples/plume-jepa
python "$example/prepare_commands.py" "$root"
git -C "$root" init
git -C "$root" add code project
git -C "$root" commit -m 'Compare paired command training'
python -m tuldok_project connect "$root/project" python "$(python -c 'import sys; print(sys.executable)')"
python -m tuldok_project plan "$root/project" benchmarks/test
python -m tuldok_project build "$root/project" benchmarks/test --evaluation-jobs 4
python -m tuldok_project products "$root/project" --save-to "$root-outputs"
python "$example/verify_commands.py" "$root-outputs" --per-family "$root-families.csv"
tu uncertainty "$root/project" sharp_response --unit fit --interval-method paired-t \
  --pair-seeds test rotated- paired-
```

Repeat the comparison for `sharp_density`. Pass the verifier a second
independent export with `--replay`. With the [offline seed report](https://github.com/MrScripty/Tuldok/pull/430)
compare the saved study without a database.

```bash
tu compare-saved-seeds "$root/project" "$root-outputs" test sharp_response \
  --arms arm base paired rotated --limit 4
```

Protocol 859fbf74 preceded training. The first quick check caught a
missing metric direction and the generator at 2fba4d9e uses `none`
for gain. All 13 quick runs succeeded. Project 095b43d and its clean
clone ran on CPU PyTorch 2.14.0 with Python 3.12.3 using 290be4a0
and the additional build flag `--recipe-jobs 4`. The 73 runs in each
store took 114.90 and 132.47 seconds including evaluations. Replanning
scheduled zero work. We counted four identical adjacent window draws
out of 32,976 rotated comparisons across the study.

All 36 fitted states and 18,432 scores matched exactly on replay.
The verifier re-simulated from each stored training frame using the
same simulator. It checked initialization and draws, used augmented
least squares with the same frozen network and independently scored
both commands. All 18 live comparisons agreed with the raw values
and independent interval calculations. Ten targeted tests passed.
Follow-up 74abd4d2 preceded the shared-error decomposition. All 4,608
family measurements including squared error terms matched on replay.
