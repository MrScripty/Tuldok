# Do the steering choices hold at higher speed and equal network work?

**Higher speed alone preserved the result. Matching the amount of
network work changed it.** On the faster starts, choices made on
earlier trips predicted 23 of 24 winning rules. After limiting both
rules to the same network work, they predicted 17 of 24. Always
using near then had slightly lower mean cost.

## The experiment

The vehicle has one chance to skip thrust in ten commands. When
coasting would save immediate cost, the controller estimates the
saving over two commands. The **reverse** rule looks farther if
the second command cancels or reverses the saving. **Near** looks
farther when the absolute saving is at most 0.00075. Either can
extend the forecast up to four commands. **Chosen** uses a rule
fixed on earlier trips, reverse on eight controllers and near on
the other sixteen.

We gave each fitted controller 2,048 new starts. Each trip was
repeated with the same position and 50% higher starting speed.
These are paired validation measurements on existing models.

To match work at each step, grant all requests made by both rules,
then let each rule keep the smaller of the two remaining counts.
Use panel order to break ties. An independent check confirmed the
same sequence of network batch sizes under both matched rules.
This cap makes the decision depend on other vehicles in the batch.

| Starts and rule budget | Correct choices | Saving vs near | Saving vs reverse | Four-step benefit retained | Extra input share |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original speed, unrestricted | 22/24 | +12.94 | +22.41 | 63.51% | 24.88% |
| Original speed, matched | 17/24 | +0.84 | +8.02 | 44.65% | 14.95% |
| Faster, unrestricted | 23/24 | +15.53 | +29.44 | 62.56% | 27.28% |
| Faster, matched | 17/24 | −1.93 | +14.22 | 46.87% | 17.93% |

Savings are millionths of trip cost. Shares compare the chosen rule
with the extra work and benefit of four commands over two. One
controller tied at original speed under matched work. The small
positive advantage over near there also disappeared when omitting
one controller. Both matched comparisons failed the advance criteria.

## Which decisions explain the reversal?

Only the eight controllers assigned reverse can separate the chosen
rule from always using near. For those eight on the faster starts,
the cap removed **1,630 reverse forecasts** and **211 near forecasts**.
We reconstructed every affected trajectory with and without extending.

| Removed forecasts | Commands changed | Helped when kept | Hurt when kept | Net trip cost saved when kept |
| --- | ---: | ---: | ---: | ---: |
| Reverse | 587 | 499 | 88 | 1.0223 |
| Near | 124 | 115 | 9 | 0.1643 |

The unrestricted advantage for these eight controllers summed to
0.7631. Removing 1.0223 of benefit from reverse and 0.1643 from near
left −0.0949. Dividing by all 49,152 trips gives the observed loss
of 1.93 millionths. This is an accounting of actual changed decisions.

Would a different order rescue the result? Averaging uniformly over
which requests get through gives a loss of 1.61 millionths against
near. With just one decision per vehicle, each exclusive forecast's
chance of being kept is the quota divided by the requests for that
rule. Its cost contribution can be weighted by this probability.
The expected result still fails. Some individual orders may differ.

**Use the rule appropriate to the deployment budget.** A controller's
best unrestricted rule can be a poor choice when forecasts are capped.
This study changed both total work and its allocation across controllers.
It does not isolate a pure effect of computation, establish a latency
advantage or predict behavior on newly trained controllers.

## Repeat

Start with two trusted recoveries of [Steering choice](https://github.com/MrScripty/Tuldok/pull/739)
at f910d1da with their CPU environments connected. Set `root` to the
workspace. From the Tuldok checkout run

```bash
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
d=examples/model-families/shift
git -C "$root" switch -c study/steering-shift
python "$d/add.py" "$root"
git -C "$root" add code/shift_eval.py code/shift_stats.py project/benchmarks/shift.json
git -C "$root" commit -m 'Change start speed and match forecast work'
```

Use the same commit on both recoveries. For each copy set `base`
to a new output directory and review the plan before building.

```bash
tu plan "$root/project" benchmarks/shift --save-review "$base/review.json"
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
tu select-products "$base/outputs" --benchmark shift --with-inputs --save-to "$base/scores"
pin=$(sha256sum "$base/scores/products.json" | cut -d' ' -f1)
python "$d/verify.py" "$base/scores" "$pin" "$root/code/choices.json" > "$base/report.json"
python "$d/compare.py" "$root/project" "$base/scores" "$pin" "$base/report.json" > "$base/paired.json"
python "$d/removed.py" "$base/scores" "$pin" "$base/report.json" > "$base/removed.json"
```

Keep the pins. With the replay output directory in `base2`, run

```bash
python "$d/verify.py" --repeat "$base/report.json" "$base2/report.json"
cmp "$base/removed.json" "$base2/removed.json"
```

The [protocol](../../../docs/plans/single-computer-ai-research/f27-steering-shift.md)
and [results](../../../docs/plans/single-computer-ai-research/f27-results.json)
give the thresholds, effects and limitations.
