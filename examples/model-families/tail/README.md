# Could better steering have rescued the early choice?

**Yes for some controllers.** A point mass has ten commands to slow
down near a target. The steering network can skip one thrust. The
two-step rule simulates one additional command before deciding whether
to skip. Sometimes it saves money early and loses much more later.

We revisited the 618 losses in five countdown controllers selected
after the previous experiment. For each competing path we kept the
first differing command and the next command, then searched every
legal ending. Each path could choose its own sequence of thrusts
and coasts. We measured position, speed and thrust costs throughout.

## What the controller could still change

Each row compares the two-step rule with the named alternative.
The last two columns show savings per start in millionths of a cost
unit over all 2,048 starts, including wins and ties. Negative means
the two-step rule cost more.

| Fit | Alternative | Losses | Still lost with best endings | Actual savings | Savings with best endings |
| --- | --- | ---: | ---: | ---: | ---: |
| 202 | One step | 154 | 122 | −44.8 | +79.3 |
| 228 | One step | 335 | 304 | −165.6 | −3.4 |
| 208 | Original veto | 6 | 6 | −6.4 | −4.0 |
| 214 | Original veto | 9 | 6 | −13.5 | −4.7 |
| 224 | Original veto | 114 | 14 | −57.9 | +181.0 |

On fit **224**, the two-step rule's worst loss occurred at
`p717202-29`. It lost 0.00939, yet with the best ending on each path
it would have won by 0.00358. The controller left more potential
savings unused on the new path. On fit **228** the largest loss at
`p717203-286` shrank from 0.01148 to 0.00235. Even with both endings
optimized, the earlier thrust still left that path at a disadvantage.
Across fit 228 the number of losses that persist is high, but the
average disadvantage nearly disappears. Counting wins alone hides this.

## Should the controller plan for an ideal ending?

**We would keep the two-step rule.** In a second comparison we used
the minimum possible total cost to decide between the two alternatives,
then let the trained controller finish. We applied this rule to all
32 fits per arm, including those without known failures.

| Training | Choices changed | Expected gain with ideal endings | Extra cost above those minima | Actual gain vs two-step |
| --- | ---: | ---: | ---: | ---: |
| Countdown | 6,315 | +118.2 | 146.9 | −28.7 |
| Constant clock | 9,911 | +178.2 | 272.6 | −94.4 |

Units are millionths per start. The extra cost is the difference in
how far the two controllers finished above their own achievable minima.
The changed choices looked cheaper assuming perfect future actions.
The controllers then gave up more than that advantage. The countdown
rule reduced the number of fits below the original veto from three to
one, but lost on average on every panel. For constant-clock training
it introduced a new loss on fit 216.

This is an analysis of the saved lookahead trajectories. No new fits
or starts were sampled. The exhaustive search is affordable only
because there are at most eight commands left and three choices at
each step. The best ending replaces the entire controller after the
decision. It may require a different sequence of actions than this
network can produce.

## Reproduce on CPU

Use the [protocol and checks](../../../docs/plans/single-computer-ai-research/f19-steering-tail.md)
and two trusted [F18](https://github.com/MrScripty/Tuldok/pull/707)
exports. Each scores directory must contain the 64 evaluations and
64 training inputs selected for the lookahead benchmark. Set the two
pins to the SHA-256 values of products.json recorded independently
at export. Run from the Tuldok checkout in the CPU model family environment.

```sh
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
d=examples/model-families/tail
python "$d/endings.py" "$first/scores" "$first_pin" > first.json
python "$d/endings.py" "$second/scores" "$second_pin" > second.json
python "$d/compare.py" first.json second.json > summary.json
```

The reader checks each input tree before and after replay. Use the
original F18 project revision db771a97. The comparison rejects shared
run IDs and mismatched results. Fit arrays follow seeds 201 through 232.
Each sign count lists gains, near ties and losses in that order.
In the desktop library choose **Reinforcement learning → Steering
tail** or search for **rescued the early choice** in the Map.
