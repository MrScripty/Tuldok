# Does a preference for one direction explain the steering split?

[Timing](../timing/) produced a puzzle. With the countdown channel
set to zero at evaluation, the clock policy beat the constant policy
on 16 training seeds and lost on 16. The simulator charges the same
for a trajectory and its mirror. Could one group of policies have
learned a stronger preference for turning in one direction?

We kept the weights fixed. At each step we scored the current state,
then negated position and velocity, scored again and reversed the order
of the three actions. Averaging the two sets of logits forces the policy
to treat both directions alike. A cheaper control corrects the preference
at the origin only. Its offset can be cached for each fixed reading.

| Input and decision rule | Constant training | Clock training | Clock wins out of 32 |
| --- | ---: | ---: | ---: |
| Zero, original | 0.027199 | 0.029447 | 16 |
| Zero, centered | 0.022881 | 0.024563 | 15 |
| Zero, reflected | 0.022418 | 0.024348 | 15 |
| Late, original | 0.026905 | 0.020843 | 20 |
| Late, centered | 0.023095 | 0.019586 | 16 |
| Late, reflected | 0.022487 | 0.019127 | 17 |

Lower mean cost is better. Each entry averages 32 policies on the same
512 new paired starts. The late input is the fixed value −10/19.

**Both groups benefited on average.** At zero input, enforcing symmetry
saved 0.005099 for the clock and 0.004780 for the constant policy.
The advantage in savings went to the clock in 15 seeds and the constant
in 17 (two-sided sign test p = 0.860). This fails the
[predeclared test](../../../docs/plans/single-computer-ai-research/f8-steering-reflection.md).
The split cannot be attributed to a consistent excess penalty in the
clock group on this evidence. The test does not establish equal effects.

## What changed in the individual policies?

On the original panel, enforcing symmetry switched the winner in only
five pairs. Three clock wins became losses and two losses became wins.
Large gaps did shrink. Among the original clock winners the average
advantage fell from 0.013842 to 0.007217. Among the losers the average
deficit fell from 0.018703 to 0.011169. These groups were chosen by
their initial results and are descriptive.

On the new panel, at the first decision with zero input, clock policies
failed to mirror their actions on 4,425 of 16,384 paired starts.
Centering cut that to 1,471. The corresponding counts for constant
policies were 3,929 and 1,398. Full reflection eliminated disagreements
by construction. Later actions may compare different states once the
trajectories diverge.

Even under reflection, the late reading saved 0.005221 on average for
clock policies compared with zero. A useful next test is whether that
input changes when a policy coasts instead of applying thrust. These
interventions change decisions after training. They cannot identify
what produced the weights during training.

## Reproduce on CPU

Start with the [completed timing study](../timing/#reproduce-on-cpu)
with its 96 fits and 96 evaluations available. Use a new study branch,
the same connected environment and a fresh output directory in
`base`. Run from the Tuldok checkout. Check that only the reflection benchmark with
64 subjects needs building.

```bash
d=examples/model-families/reflection
git -C "$root" switch -c study/steering-reflection
python "$d/add.py" "$root"
git -C "$root" add code/reflection_eval.py project/benchmarks/reflection.json
git -C "$root" commit -m 'Compare steering policies on mirrored handovers'
tu plan "$root/project" benchmarks/reflection --save-review "$base/review.json"
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2
tu products "$root/project" --save-to "$base/outputs" --with-lineage
tu compare-saved-seeds "$root/project" "$base/outputs" reflection \
  --metrics zero centered symmetric late late_centered late_symmetric \
  --arms signal constant clock --limit 1 --verify-inputs
PYTHONPATH=. python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
```

The CLI gives clock minus constant for each outcome. Subtract the
reflected gap from the original gap to obtain the primary difference
in savings. To check an independent rebuild, repeat on a separately
rebuilt timing study. Run `PYTHONPATH=. python "$d/verify.py" --repeat
"$base" "$rebuild"` with both verified output directories. The check
requires new fit and evaluation IDs.
