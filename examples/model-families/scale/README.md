# Why did steering suffer more when position was disturbed?

**The size of the input change alone cannot explain the pattern.**
The countdown controllers still lost more of their steering benefit
when we moved position and velocity equal distances at the network
input. Changing position shifted twice as many decisions and the
average penalty was 4.6 times as large. The ordering was much less
stable for controllers trained with a constant clock.

## An example from one start

Vehicle 459 on countdown seed 204 is almost at the target and moving
to the right. The ordinary controller would alternate left and right
thrust for ten steps. A second reading of the same controller with
the clock set late can veto one thrust. After that skip the controller
regains control with its clock at zero.

| Reading shown to the veto | First skipped thrust | Cost saved |
| --- | --- | ---: |
| Actual position and velocity | First | +0.002338 |
| Position increased by 0.015904 at the first step | Second | −0.002994 |
| Velocity increased by 0.003181 at the first step | First | +0.002338 |

The network sees velocity multiplied by five. Both positive changes
therefore move the input by the same distance. We keep the sign
fixed and recompute the distance at each step until a veto. The
vehicle itself never receives a push from the measurement error.
We chose this example after looking for a delay that reversed the
benefit. The estimates below use both signs and all starts.

## How often did a decision change?

The [previous experiment](https://github.com/MrScripty/Tuldok/pull/697)
swapped readings between vehicles that proposed identical commands.
Position and velocity could move very different distances. Here we
group vehicles by their original commands and measure the spread of
each network input at each step. We try half the geometric mean of
the two spreads for each axis. We also try half of each axis's own
spread. A group with one vehicle makes no change.

| Countdown input changed | Changed veto decisions out of 32,768 | Mean loss of savings |
| --- | ---: | ---: |
| Position, equal distance | 2,972 | 0.00009977 |
| Velocity, equal distance | 1,484 | 0.00002168 |
| Position, own spread | 2,826 | 0.00010831 |
| Velocity, own spread | 1,572 | 0.00001824 |

The intact veto saved 0.001385 per start. In the equal-distance
comparison, 18 training seeds lost more after a position change,
four lost more after a velocity change and ten tied. The 32,768
decisions count two signs on 512 starts for each of 32 fits. The
training seed is the unit of comparison.

## Which decisions account for the gap?

We examined this breakdown after seeing the primary result. Positive
numbers mean higher cost. All contributions retain the full denominator.

| Change relative to the intact veto | Moving position | Moving velocity | Difference |
| --- | ---: | ---: | ---: |
| Skip a thrust on a previously uninterrupted path | −0.00004343 | −0.00002717 | −0.00001627 |
| Lose an existing skip | +0.00008299 | +0.00003573 | +0.00004726 |
| Move an existing skip to another step | +0.00006021 | +0.00001313 | +0.00004709 |

Changing the timing and losing an existing skip made nearly equal
contributions to the gap. **Adding skips helped on average.** That
offset part of the loss. A useful follow-up is to test whether a
rule using only information available before acting can identify
those extra opportunities on unseen starts.

Changing a sensor reading can produce an observation inconsistent
with the dynamics. The intervention tests the veto on these trained
policies. It cannot establish that position is inherently the more
important variable, or that velocity can be omitted.

## Reproduce on CPU

Recover **Steering cues** at 26d73476 with its 64 trained fits.
Use the CPU model family environment, a fresh checkout at `root`
and an empty directory at `base`. From the Tuldok repository run

```sh
export PYTHONPATH=. OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
d=examples/model-families/scale
git -C "$root" switch -c study/steering-scale
python "$d/add.py" "$root"
git -C "$root" add code/scale_eval.py project/benchmarks/scale.json
git -C "$root" commit -m 'Test equal and local distances at the steering veto'
tu plan "$root/project" benchmarks/scale --save-review "$base/review.json"
```

Check for 64 evaluations with no training and no GPU steps. Then run

```sh
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
```

With the retained full export, use only the final command. To compare
two independent recoveries run
`python "$d/verify.py" --repeat first.json second.json`.
See the [protocol and results](../../../docs/plans/single-computer-ai-research/f16-steering-scale.md)
for other change sizes and the constant-clock control.
