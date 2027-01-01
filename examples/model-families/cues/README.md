# Does the steering veto use position or velocity?

**Position had the larger effect on the countdown policies in this
test.** Replacing just position cut the average benefit of skipping
thrust by about half. Replacing velocity cut it by about 7%. Both
inputs mattered. The comparison holds the physical trajectory up to
the decision and the proposed commands fixed.

## A decision that reversed

For countdown seed 202, cases 116 and 245 both proposed negative
thrust, positive thrust, then eight coasts. Consider the first
vehicle. It started at position 0.08141 with velocity −0.00296.
The second started at 0.06182 with velocity −0.00330.

| What the first vehicle's veto saw | Thrust skipped | Cost saved |
| --- | --- | ---: |
| Its own position and velocity | Second | +0.012728 |
| The other position | First | −0.002889 |
| The other velocity | Second | +0.012728 |
| Both other readings | First | −0.002889 |

We exchanged readings at each decision along the original paths.
Only the veto saw the exchange. Control resumed on the vehicle's
own changed state one step after the skip. The ordinary controller
would still have proposed the same ten actions under either mixed
observation. This illustration was chosen after looking for a
decision reversal. The full comparison follows.

## How much each exchange cost

We simulated 512 new starting conditions with their reflections
for each of 32 matched training seeds. We used every ordered pair
of starts with the same ten original commands, including each start
paired with itself. We averaged within a recipient first. That
gives a start with one possible donor the same weight as one with
fifty. The four conditions changed only the information delivered
to the gate deciding whether to skip a thrust.

| Readings exchanged | Countdown cost saved | Constant cost saved |
| --- | ---: | ---: |
| Neither | +0.001279 | −0.000069 |
| Position | +0.000634 | −0.000267 |
| Velocity | +0.001195 | −0.000245 |
| Both | +0.000755 | −0.000117 |

Savings compare each policy with its own uninterrupted commands.
For countdown training the loss from exchanging position exceeded
the velocity loss by 0.000561 on average. Twenty-three seeds favored
position, three favored velocity and six tied. The corresponding
gap under constant training was only 0.000022.

**The assignment of a skip to the vehicle mattered.** Reversing an
ordered pair exchanges the two hybrid observations. A position swap
for one vehicle gives the gate the same inputs as a velocity swap
for the other. Both hybrids therefore have the same overall timing
histogram. The vehicle paying the cost differs. For the position
exchange, moving an existing veto to another step accounts for
0.000502 of the 0.000645 loss. The rest comes from adding or removing
a veto entirely.

## How far can we trust the mixed observations?

When the position and velocity come from different vehicles, the
two readings may be inconsistent. In a sensitivity check we asked
the ordinary controller what it would propose under both hybrid
observations at every step. In 34.2% of the weighted comparisons
at least one proposed command changed. Those cases contributed
0.000349 of the 0.000561 gap. Cases where all proposals stayed the
same contributed 0.000212. These are contributions on the original
denominator. The latter contribution favored position on 20 seeds,
velocity on one and tied on 11.

Exchanging both readings hurt less than exchanging position alone.
That can happen when the readings work together. This experiment
does not establish a specific internal computation. Position and
velocity also vary by different amounts among matched starts.
A useful next test is to vary one reading at a time by a distance
scaled to that cue's local variation and measure how far it has to
move to change a decision.

## Reproduce on CPU

Recover the retained **Steering schedule** project at a344a8ef with
its original fits. Use a new checkout, the CPU model family environment
and a fresh directory for base. From the Tuldok repository run

```sh
export PYTHONPATH=. OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
d=examples/model-families/cues
git -C "$root" switch -c study/steering-cues
python "$d/add.py" "$root"
git -C "$root" add code/cues_eval.py project/benchmarks/cues.json
git -C "$root" commit -m 'Exchange observations at the veto gate'
tu plan "$root/project" benchmarks/cues --save-review "$base/review.json"
```

Check for exactly 64 evaluations, no training and no GPU steps.
Then build and verify the results.

```sh
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
python "$d/proposals.py" "$base/outputs" "$base/report.json"
```

With the full saved export use the last two commands. The smaller
scores folder lacks the previous schedule evaluations used to verify
fit identity. Compare independent reports with
`python "$d/verify.py" --repeat first.json second.json`.
See the [protocol](../../../docs/plans/single-computer-ai-research/f15-steering-cues.md)
for the decision criteria and verification details.
