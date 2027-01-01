# Does predicting the controller matter beyond two steps?

**Yes on all 24 fresh countdown controllers.** A point mass has ten
commands to brake near a target. At the first opportunity to skip an
extra thrust, we compared paths with and without the skip. We changed
only how the controller predicted the cost of those paths. Each trained
controller faced the same 2,048 starts under every policy.

| Forecast | Mean saving over two steps | Better / tied / worse fits | Mean range omitting one fit |
| --- | ---: | ---: | ---: |
| Four steps with learned feedback | +219.4 | 24 / 0 / 0 | +203.6 to +228.9 |
| Two steps then two coasts | −461.6 | 11 / 1 / 12 | −501.0 to −377.6 |
| Best choice in hindsight | +399.2 | 24 / 0 / 0 | +386.5 to +416.2 |

Units are millionths of ten-command cost per start. The feedback
forecast beat drift by 681.1, with a range of 597.9 to 710.6 dropping
one fit. The gains over two steps on the four panels were 200.8, 193.3,
225.4 and 258.3. The smallest fit gain was 1.3 on seed 305. The two-step
rule lost to the original veto on fits 303 and 316. Four-step feedback
beat that veto on every fit.

## What did predicting two more commands buy?

Longer forecasts helped when they accounted for how this particular
network would brake or accelerate. Simply prolonging the simulation
with passive drift hurt on average. Compared with two steps, four-step
feedback changed 6,665 choices, helping on 5,214 and hurting on 1,451.
It closed about 55% of the gap to picking the cheaper completed path
for each start. This ceiling considers only one binary choice. It is
unavailable at decision time.

There was a cost. Each policy used 3,840 batched network calls for
ordinary decisions. Two-step and drift each added 3,192. Four-step
feedback added 9,084. The simulator predicts entire batches including
reflections whenever any member needs the next prediction. These are
call counts. We did not measure deployment latency.

## Where did the longer forecast fail?

On fit 310 at `p718302-122` the two paths differed immediately.
Four-step feedback gave up 0.000589 in the first two commands, then
gained 0.001177 in commands three and four. That apparent lead
disappeared by command six. The loss reached 0.005826 at the end,
the worst reversal against two steps in the study. A fifth prediction
would still have picked the losing path.

After seeing the results we replayed both paths through five commands
or the end of the trip. Compared with two steps, 624 of the 1,451
losses went away, 827 remained and 478 new losses appeared. The extra
prediction gained 73.5 over four steps on average but cost 4.7 on fit
305. This exploratory check reuses the same starts and fits. We would
take four-step feedback forward and test any adaptive stopping rule on
new data. The result depends on known dynamics and countdown training.

See the [decision criteria](../../../docs/plans/single-computer-ai-research/f20-steering-depth.md),
[paired results](../../../docs/plans/single-computer-ai-research/f20-results.json)
and [fifth-command replay](../../../docs/plans/single-computer-ai-research/f20-fifth.json).

## Reproduce on CPU

Start from a trusted recovery of Steering tail at f5b50ce0 connected
to the model family CPU environment. Set `root` to that checkout and
`base` to an empty directory. From the Tuldok checkout run

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=.
d=examples/model-families/depth
git -C "$root" switch -c study/steering-depth
python "$d/add.py" "$root"
git -C "$root" add code/depth_eval.py project/benchmarks/depth.json 'project/recipes/timing-clock-3*.json'
git -C "$root" commit -m 'Predict learned steering versus drift on 24 fresh countdown fits'
tu plan "$root/project" benchmarks/depth --save-review "$base/review.json"
```

Check the plan for 24 CPU fits and one benchmark. To repeat the study
use the same committed project revision in a separate recovery and
review its own plan. For each recovery run

```sh
tu build "$root/project" --review "$base/review.json" --recipe-jobs 2 --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
tu select-products "$base/outputs" --benchmark depth --with-inputs --save-to "$base/scores"
pin=$(sha256sum "$base/scores/products.json" | cut -d' ' -f1)
python "$d/verify.py" "$base/scores" "$pin" > "$base/report.json"
tu compare-saved-cases "$root/project" "$base/scores" depth timing-clock-310 feedback --baseline-metric lookahead --limit 1
```

Keep each inventory pin separately. With the second recovery in
`root2`, its export under `base2` and its pin in `pin2`, run

```sh
python "$d/verify.py" --repeat "$base/report.json" "$base2/report.json"
python "$d/fifth.py" "$root/project" "$base/scores" "$pin" "$root2/project" "$base2/scores" "$pin2"
```
