# Why does feedback matter after coasting?

In this simulator, **the average benefit of skipping one thrust depended
on how quickly the controller could react**. For policies trained with a countdown,
mean cost dropped 5.44% when the controller could choose the next command
from its new position and speed. Forcing just that next command to stay
the same as before the intervention raised cost 18.42% above the original.

The [coasting study](../coasting/README.md) used a fixed late reading
to decide whether to skip one thrust. After that, both policies saw
zero on the clock. We reused those networks, drew new initial states
and held the later commands fixed for different lengths of time.

## What happened next?

Costs cover the last ten decisions. Lower is better. Each row uses
the same 512 pairs of mirrored starts and the same 32 training seeds
per training condition. Starts where the policy never skipped a
thrust are included.

| How long the original commands were kept after the skip | Trained with countdown | Trained with constant |
| --- | ---: | ---: |
| Reference, no skip | 0.023975 | 0.021897 |
| Immediate feedback | 0.022670 | 0.021920 |
| One more command | 0.028390 | 0.023378 |
| Three more commands | 0.056749 | 0.028995 |
| All remaining commands | 0.149616 | 0.038754 |

The countdown group still had higher mean cost than the constant
group under immediate feedback. It gained more from the intervention.
It also skipped thrust much more often, on 48.5% of starts compared
with 13.4%. The group comparison includes both this difference in
exposure and the consequences of skipping thrust.

In the countdown group, the immediate response changed a later command
on 7,838 of 7,949 affected starts. The intervention improved cost in
19 seeds and worsened it in two. It never triggered in the other 11.
The corresponding constant counts were six, seven and 19.

### Why keeping the old commands can hurt

If the original command was +1, skipping it removes 0.045 from velocity.
With all later commands fixed, that difference shrinks by a factor of
0.9 each step. The position differences accumulate. A command that
would have braked the original movement can now push the vehicle
farther away. Reversing the sign reverses this displacement.

Take the first clock seed and case in order where the command right
after the omission changed, seed 202 and case `pair-0`. All paths
coasted through step five. The original policy thrust right at step
six and left at seven. After skipping the right thrust, immediate
feedback chose **right** at seven. Replaying the old left thrust
instead made the episode more expensive.

| Rule | Commands from step 6 through 10 | Episode cost |
| --- | --- | ---: |
| Reference | right, left, coast, coast, coast | 0.01077 |
| Immediate feedback | coast, right, left, coast, coast | 0.01210 |
| One held command | coast, left, right, right, coast | 0.03595 |
| All held | coast, left, coast, coast, coast | 0.12503 |

In this case immediate feedback limited the damage. Skipping was
still worse than following the original plan.

### Is it just the price of thrust?

The countdown group's mean saving of 0.001305 under immediate feedback
comprised 0.000872 less thrust cost (66.85%), 0.000279 less squared
position error and 0.000153 less weighted squared speed. Removing the
thrust charge from both paths still left 3.91% lower motion cost.
This is a rescore of the same trajectories. Training under a different
reward could change the commands themselves.

The [protocol and paired tests](../../../docs/plans/single-computer-ai-research/f10-steering-feedback.md)
cover these frozen policies on one fresh panel. They leave open why
the policies learned different responses and how they would perform
with new training seeds.

## Reproduce on CPU

Use a clean copy of the completed [coasting](../coasting/README.md)
project, including the original fits. From Tuldok's checkout set
`root` to the study checkout and `base` to an empty output directory.
Use the same CPU interpreter. Review the plan before execution.

```sh
d=examples/model-families/feedback
git -C "$root" switch -c study/steering-feedback
python "$d/add.py" "$root"
git -C "$root" add code/feedback_eval.py project/benchmarks/feedback.json
git -C "$root" commit -m 'Compare feedback delays after one omitted thrust'
tu plan "$root/project" benchmarks/feedback --save-review "$base/review.json"
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2
tu products "$root/project" --save-to "$base/outputs" --with-lineage
PYTHONPATH=. python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
```

Repeat with the independently rebuilt coasting study. Check the
two reports with `PYTHONPATH=. python "$d/verify.py" --repeat "$base/report.json" "$rebuild/report.json"`.
The verifier also needs the sibling `coasting/verify.py`. It checks
the original fit IDs within each copy and requires distinct run
identities across copies.
