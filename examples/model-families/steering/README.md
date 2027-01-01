# Where do the steering policies lose ground?

A point mass starts away from its target and can thrust left, coast or
thrust right for 20 steps. The [original policies](../README.md) beat
coasting easily. How close were they to the best possible sequence?
We kept both policies fixed and changed only the evaluation.

On 256 fresh starts, the policy at seed 29 beat a simple feedback
controller on 38 and tied on 24. The policy at seed 17 won on only
three. Feedback had lower mean cost on both panels. The controller
knows the simulator and remaining horizon. The networks observe
position and velocity and learned from reward. This comparison measures
room for improvement in this environment.

| Panel | Policy seed | Learned cost | Feedback | Optimal | Excess in first 10 | Excess in last 10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original 128 | 17 | 1.1648 | 1.1175 | 1.1122 | 0.0280 | 0.0245 |
| Original 128 | 29 | 1.1366 | 1.1175 | 1.1122 | 0.0186 | 0.0057 |
| Fresh 256 | 17 | 1.0538 | 1.0039 | 0.9975 | 0.0322 | 0.0242 |
| Fresh 256 | 29 | 1.0188 | 1.0039 | 0.9975 | 0.0154 | 0.0059 |

The cost of a poor decision can arrive later. To separate that effect,
we let an optimal controller take over halfway through each recorded
episode. The cost above optimal that remained after takeover was due
to the first ten choices. The rest could have been avoided by changing
the final ten choices.

Early decisions accounted for 72–76% of excess cost at seed 29 and
53–57% at seed 17. The predeclared two-thirds rule failed across
policies. On the fresh panel seed 17 incurred about four times as much
avoidable late cost as seed 29. Only two policies were trained. A useful
next experiment is to test whether adding time remaining to the
observation changes late control, using fresh seeds and matched budgets.

## Repeat on CPU

Follow the [pilot setup](../README.md) with the two-seed option
`--pilot`. Use a private Git study and the CPU runtime. Start with
`benchmarks/control` built. Run these commands from the Tuldok checkout
with `root` set to that study, `dest` to a new export directory and
the repository on PYTHONPATH. Set `CUDA_VISIBLE_DEVICES` to an empty
string. Use the same configured environment throughout.

```bash
d=examples/model-families/steering
python "$d/add.py" "$root"
git -C "$root" add code/steering_eval.py code/planner.py 'project/benchmarks/steering-*.json'
git -C "$root" commit -m 'Compare steering policies with finite-horizon controls'
targets=(benchmarks/steering-original benchmarks/steering-repeat)
tu plan "$root/project" "${targets[@]}"
tu build "$root/project" "${targets[@]}"
tu products "$root/project" --save-to "$dest" --with-lineage
python "$d/verify.py" "$dest"
```

In the retained collection, search Map → Research library for
**steering policies lose ground**. Each score points to the exact fit.
The new Git revision adds two benchmarks and reuses the same two
recipes. Both policies started independently.

[Protocol, checks and limitations](../../../docs/plans/single-computer-ai-research/f3-steering-regret.md)
