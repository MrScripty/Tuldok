# Does steering use the countdown to choose a better action?

A steering policy can learn different weights when given a clock.
It can also change its actions in response to the time it sees.
We held the trained weights fixed to separate those explanations
on the [earlier grid of 128 policies](https://github.com/MrScripty/Tuldok/tree/a8bf20a8ef65ac0ba1d34ebbfd2f344ea0ee7224/examples/model-families/sources).

## What changed

We handed the same 512 states to every policy with 1, 4, 7 and 10
decisions left. We tried each possible first command and found the
cheapest possible continuation. Regret measures the extra cost of
the chosen command even with perfect subsequent decisions.

On the 64 clock policies, reversing the countdown changed 26,568 of
131,072 commands. Correct time helped 13,572 choices and hurt 12,996.
It reduced mean regret by 0.00004681. On the 8,192 comparisons where
the two horizons shared no optimal command, the reduction was larger
at 0.00015359. The real policies have to make their own subsequent
decisions. Here is what happened from the same handovers over ten steps.

| Policy and input | Mean cost, lower is better | Wins over paired control |
| --- | ---: | ---: |
| Trained without time, zero input | 0.029254 | — |
| Trained with time, correct order | 0.025768 | 34/64 |
| Same weights, reversed order | 0.025467 | 37/64 |
| Same weights, fixed at the mean late reading | 0.023893 | 37/64 |

The predeclared test failed. Correct time beat reversal for only 30
of the 64 policies averaged across starts. Freezing improved 50 policies and
changed which policy won against the control in just five pairs.
The frozen policies saved 0.005361 relative to controls. Updating
their clock cost 0.001875, leaving a mean saving of 0.003486.
Most of the differences between pairs persist without a moving clock.
The frozen comparison still includes both different weights and
a different constant input. A training mechanism remains unresolved.

## Where the extra cost appeared

After seeing those results we replaced one frozen reading at a time
with its correct value. Replaying from the beginning captures the
later consequences of the changed decision. Replacing readings from
first to last assigned 57% of the penalty to decisions 19 and 20.
Working backwards assigned 26% to the same two decisions. The effects
depend on the earlier states and the policy used to finish the episode.

We can isolate the last decision exactly. With the first nine correct
readings fixed, using the real final time in place of the mean reading
changed 9,042 commands in 32,768 episodes. In 1,302 cases the policies
chose opposite thrust directions. Coasting was optimal in 1,147 of
these. Those opposite commands contributed 0.000192 of the 0.000411
mean final penalty. This comparison uses the same state and weights
on both sides. It does not tell us which gradient updates caused
the sensitivity. These are exploratory checks on the original panel.

## Repeat on CPU

Start with a private, trusted copy of the crossed study, its
`products --with-lineage` export in `previous` and its connected CPU
environment. For a fresh project, follow the linked grid instructions,
also copying the [pilot planner](https://github.com/MrScripty/Tuldok/blob/8845471aaf16b2765e52470bbffe23e4696de2fc/examples/model-families/steering/planner.py)
to `code/planner.py` before committing the grid. Use Python 3.12 with
CPU PyTorch, NumPy and SafeTensors. Set `root` to the private checkout
and `base` to a separate output directory. Run from Tuldok's root.

```bash
d=examples/model-families/horizons
git -C "$root" switch -c study/steering-horizons
python "$d/add.py" "$root"
git -C "$root" add code/horizon_eval.py project/benchmarks/horizons.json
git -C "$root" commit -m 'Study steering under clock interventions'
tu plan "$root/project" benchmarks/horizons --save-review "$base/review.json"
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 3
tu products "$root/project" --save-to "$base/outputs" --with-lineage
PYTHONPATH=. python "$d/verify.py" "$previous" "$base/outputs" > "$base/report.json"
PYTHONPATH=. python "$d/switch_time.py" "$base/outputs" > "$base/switch.json"
```

Check that the plan reuses all 128 fits. Read the [protocol and
verification record](../../../docs/plans/single-computer-ai-research/f6-steering-horizons.md)
before interpreting the results. The two scripts read trusted local
exports offline and do not need a live training database.
