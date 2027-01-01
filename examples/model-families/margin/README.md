# Which steering decisions deserve extra predictions?

**Close decisions were the best place to spend a limited budget.**
They retained 49.29% of the benefit of always predicting four steps
while using 24.28% of the extra network inputs. We required at least
50%, so this policy missed the target.

At each opportunity to skip thrust, a controller compares keeping
its ordinary veto against using it now. It looks ahead two commands.
For each group facing a new choice at the same time we extend a
quarter of the predictions, rounded down, to four commands or the
end of the trip. Close prioritizes the smallest absolute difference
between the two predicted costs. Far prioritizes the largest.

We evaluated the same 24 countdown controllers on four fresh panels
of 512 starts each. Gains below are millionths of ten-command cost
saved per start relative to two steps. Each fit has equal weight.
The final column shows the range of means after dropping one fit.

| Extra forecasts | Mean saving | Better / tied / worse fits | Omit one fit |
| --- | ---: | ---: | ---: |
| All | 201.43 | 23 / 0 / 1 | 185.6–210.2 |
| Close decisions | 99.29 | 23 / 0 / 1 | 95.6–103.6 |
| Large gaps | 13.77 | 14 / 8 / 2 | 10.5–14.4 |
| Random draw | 43.05 | 19 / 1 / 4 | 38.7–45.3 |
| Expected random draw | 48.35 | 23 / 0 / 1 | 44.5–50.5 |

Close beat expected random selection on every fit and all four panels.
We computed the random expectation by weighting each eligible start's
two possible outcomes by its exact selection probability. The recorded
draw checks one realized policy. The expectation averages over all
such draws without running an extra controller.

## Why close decisions helped

All three restricted policies extended 6,942 opportunities. On 2,908
of these the extra predictions changed the commands under the close
rule. A random allocation would change about 1,555 in expectation.
A small predicted lead is easier for later costs to reverse.

Of the 50.94 advantage over expected random selection, 42.07 came from
changing more decisions if we hold net saving per change at the random
value. The remaining 8.88 came from a higher net saving per changed
decision. This decomposition depends on which rate we hold fixed.
It describes these starts and controllers.

## Why it missed

Close helped on 2,148 starts and hurt on 760. On all 760 losses it was
ahead or tied through the forecast horizon. Across those starts it
gained 0.6102 total cost units by that point, then lost 2.0149 in the
remaining commands, finishing 1.4047 behind. The only losing fit,
seed 305, changed one decision. Its apparent saving of 0.000841 became
a loss of 0.000122. These reversals explain observed losses. They do
not tell us which decisions will reverse on a new panel.

Close fell short of the half-gain target by 1.42 millionths per start.
It also used 810 of the 1,024 extra network calls needed for full depth,
despite processing only 82,806 of the 341,040 extra input rows. A single
selected start can still trigger a call. We measured network work here.
End-to-end latency, including ranking and indexing, remains open.

## Repeat with Tuldok on CPU

See the [protocol](../../../docs/plans/single-computer-ai-research/f22-steering-margin.md),
[all fit changes](../../../docs/plans/single-computer-ai-research/f22-results.json)
and [loss analysis](../../../docs/plans/single-computer-ai-research/f22-losses.json).
Start from two trusted recoveries of [Steering packing](https://github.com/MrScripty/Tuldok/pull/724)
at 9e5aa888 with the CPU model family environment connected. Use
separate empty output directories. From the Tuldok checkout run

```bash
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
d=examples/model-families/margin
git -C "$root" switch -c study/steering-margin
python "$d/add.py" "$root"
git -C "$root" add code/margin_eval.py project/benchmarks/margin.json
git -C "$root" commit -m 'Compare equal forecast budgets on fresh validation starts'
tu plan "$root/project" benchmarks/margin --save-review "$base/review.json"
```

Review both plans before building. Each should show the 24 existing
fits and only one benchmark with 24 pending CPU evaluations. Use
the same committed revision in the second recovery with its own
review. For each copy run

```bash
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
tu select-products "$base/outputs" --benchmark margin --with-inputs --save-to "$base/scores"
pin=$(sha256sum "$base/scores/products.json" | cut -d' ' -f1)
python "$d/verify.py" "$base/scores" "$pin" > "$base/report.json"
```

Keep the two pins separately. With the second directory and pin
in `base2` and `pin2` respectively, run

```bash
python "$d/verify.py" --repeat "$base/report.json" "$base2/report.json"
python "$d/explain.py" "$base/scores" "$pin" "$base2/scores" "$pin2"
```

The independent verifier reconstructs the commands from the saved
weights and both possible full trajectories. It also checks the
forecast allocation, exact work counts and all 294,912 readings per
copy. The follow-up uses the same validation starts. No new trained
model or held-out test result is implied.
