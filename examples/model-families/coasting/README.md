# Does coasting explain the late reading advantage?

A point mass must stop near a target. At each step a neural policy
can apply left thrust, coast or apply right thrust. One set of
policies trained with a countdown and the other with a constant zero.
When we gave both a fixed late reading, the clock-trained controllers
improved. That input never changes and gives no timing information.
What does it do to the controller?

The [earlier analysis](https://github.com/MrScripty/Tuldok/pull/664)
located the savings in rollouts where the late policy coasted when
the zero policy applied thrust. Those rollouts also differed later.
We tested the explanation by intervening on the decision at every
state the controller actually visited.

## What we found

**Changing when to coast explained the average advantage on these
policies.** Letting the late reading control only the coast decision
reduced clock-trained cost by 22.93%. Giving it control only over
which direction to thrust increased cost by 0.38%. The late reading
was −10/19 throughout. Lower cost is better.

| Rule during the last ten steps | Trained on zero | Trained on countdown |
| --- | ---: | ---: |
| Zero throughout | 0.022021 | 0.024077 |
| Late throughout | 0.022113 | 0.018607 |
| Late decides when to coast | 0.022112 | 0.018555 |
| Late chooses thrust direction | 0.022022 | 0.024169 |
| Let late suppress thrust whenever it would coast | 0.022088 | 0.018514 |
| Allow only the first suppression | 0.022058 | 0.022775 |

Suppressing thrust once reduced mean clock-trained cost by 5.41%,
about 23% of the saving with repeated suppression. That first choice
can affect every later state. Subsequent decisions used the zero
policy at the new state. We kept every start in the average, including
those where neither policy ever wanted to suppress thrust.

Each rule was evaluated on 512 fresh handovers and their mirrors.
We enforced reflection symmetry for all six rules. When one reading
chooses the direction and the other chooses whether to coast, we
take the higher-scoring thrust direction even if that controller
would have preferred to coast. Both controllers see the same state
before each action. Applying thrust in the chosen direction changes
what state they will see next.

## What the numbers support

The [protocol](../../../docs/plans/single-computer-ai-research/f9-steering-coasting.md)
tests whether the clock-trained policy gained **more than the
constant-trained policy**, pairing the 32 training seeds. For the
coast decision alone, 24 pairs favored clock, five favored constant
and three tied. The clock policy itself improved in 21 seeds. These
are different questions. The second training group got slightly
worse on average.

This isolates a cause of behavior at evaluation in this simulator.
It leaves open how training produced it, how often coasting would
help at earlier states, and whether it transfers to new training
seeds. A hybrid decision uses both readings and mirrored logits.
These results measure control cost, without a speed claim.

## Reproduce on CPU

Start from the completed [reflection project](https://github.com/MrScripty/Tuldok/pull/662)
with its 64 evaluation runs and timing fits available. Use the same
CPU interpreter. Run from Tuldok's checkout with `root` set to the
study checkout and `base` to a fresh output folder. Inspect the
plan for just one benchmark with 64 subjects before building.

```bash
d=examples/model-families/coasting
git -C "$root" switch -c study/steering-coasting
python "$d/add.py" "$root"
git -C "$root" add code/coasting_eval.py project/benchmarks/coasting.json
git -C "$root" commit -m 'Compare six steering decisions at the same handover'
tu plan "$root/project" benchmarks/coasting --save-review "$base/review.json"
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2
tu products "$root/project" --save-to "$base/outputs" --with-lineage
tu compare-saved-seeds "$root/project" "$base/outputs" coasting \
  --metrics zero late gate direction veto once --arms signal constant clock --limit 1 --verify-inputs
PYTHONPATH=. python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
```

Repeat on the independently rebuilt reflection project and run
`PYTHONPATH=. python "$d/verify.py" --repeat "$base/report.json" "$rebuild/report.json"`.
The verifier checks that all training and evaluation IDs differ
between copies. It compares scores, model files and trajectory data.
