# Can a steering policy benefit from time during training alone?

The [earlier steering study](https://github.com/MrScripty/Tuldok/tree/0eadd36569374b05b4c6a681061541b89af99c7a/examples/model-families/horizons)
found that freezing a countdown improved 50 of 64 clock policies.
The frozen value was the average late reading, −10/19. The control
policy always saw zero. We needed to separate training effects from
that difference at evaluation.

For each of 32 fresh seeds, we trained three policies from the same
weights. One saw zero, one saw the countdown and one saw the same
readings shuffled separately for every training episode. The shuffled
policy tests whether a varying input without reliable time information
behaves like the countdown. It also introduces noise.

## The primary result

**Training with the countdown did not reliably improve steering when
all policies received zero at evaluation.** Lower cost is better.
The clock policy won 16 pairs and lost 16 against the zero control.
Mean cost increased by 0.002431, about 8.9%. The two-sided sign test
gave p = 1. The scheduled second test against shuffled training was
therefore skipped. Its observed costs remain available.

| Evaluation input for every policy | Trained on zero | Trained on clock | Trained on shuffled |
| --- | ---: | ---: | ---: |
| Zero, final ten decisions (primary) | 0.027368 | 0.029799 | 0.030134 |
| Fixed late reading, final ten | 0.027095 | 0.020968 | 0.032073 |
| Correct countdown, final ten | 0.027552 | 0.023504 | 0.032527 |
| Zero, whole episode | 1.240161 | 1.245048 | 1.241888 |

All handovers use the same controller for the first ten steps.
Nonzero readings are outside the zero control's training distribution.
The secondary comparisons describe these fitted policies.

## Why the frozen clock helped

After seeing the primary result, we swapped the old and new sets of
512 handover states. Each entry is mean clock cost minus control cost.
The control receives zero throughout. Only the clock input changes
across the last three columns.

| Policies | Handover states | Zero | Fixed late | Fixed early |
| --- | --- | ---: | ---: | ---: |
| Earlier 64 pairs | Earlier | −0.001879 | −0.005361 | +0.010234 |
| Earlier 64 pairs | Fresh | −0.001780 | −0.005205 | +0.010476 |
| Fresh 32 pairs | Earlier | +0.002465 | −0.006549 | +0.016415 |
| Fresh 32 pairs | Fresh | +0.002431 | −0.006400 | +0.016332 |

With the earlier policies on their own panel, changing only the clock
input from zero to the fixed late reading saved 0.003482. That accounts
for 65% of the earlier 0.005361 advantage in this comparison. On the
fresh panel with fresh policies it saved 0.008831, enough to reverse
the mean. Swapping panels preserved the direction of every comparison.
The cohorts differ in training settings and seed design. These two
panels cannot establish generalization to a different simulator.

A fixed reading changes the steering rule even though it carries no
information about remaining time. For each hidden unit, multiply its
clock weight by the fixed reading and add that to its bias. Remove the
clock input. The resulting controller needs only position and velocity.
On both panels across both cohorts this reproduced **983,040 of 983,040**
greedy commands from the frozen clock policies. This explains how the
offset acts at inference. It leaves open how training shaped the weights
and whether the same offset is useful outside the late handover.

## Reproduce on CPU

Use the [model-family setup](../README.md) with `prepare.py --pilot`
and the CPU environment connected. A fresh private pilot suffices.
Run from Tuldok's checkout with `root` set to the study checkout and
`base` to a separate output folder. Review the 96 training recipes and
96 evaluations before confirming. Use an empty export destination.

```bash
d=examples/model-families/timing
python "$d/add.py" "$root"
git -C "$root" add code/timing.py code/timing_eval.py project/benchmarks/timing.json 'project/recipes/timing-*.json'
git -C "$root" commit -m 'Train with three time signals and compare identical evaluation inputs'
tu plan "$root/project" benchmarks/timing --save-review "$base/review.json"
tu build "$root/project" --review "$base/review.json" --recipe-jobs 3 --evaluation-jobs 3
tu products "$root/project" --save-to "$base/outputs" --with-lineage
tu compare-saved-seeds "$root/project" "$base/outputs" timing --metrics zero fixed moving total \
  --arms signal clock constant shuffle --limit 1
PYTHONPATH=. python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
```

The CLI subtracts its first arm (clock) from each candidate. The
study report reverses those signs to describe clock minus each control.
The verifier checks every difference. For the exploratory comparison
only, point `prior` to the trusted earlier horizons export and run
`PYTHONPATH=. python "$d/panels.py" "$prior" "$base/outputs"`.
See the [protocol and verification record](../../../docs/plans/single-computer-ai-research/f7-steering-timing.md).
