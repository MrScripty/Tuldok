# Can better priority rescue steering under the same budget?

**Yes on the fresh validation panels.** When two requests competed
for one forecast, giving it to the vehicle with the closer decision
reduced average cost. Higher-speed trips used exactly the same 5,180
network calls and 2,221,506 input rows for every matched policy.
The largest gains came from changing which negative predictions
received a second look.

## What changed?

Each controller steers for ten commands and may skip thrust once.
If coasting now looks cheaper, it estimates the saving over two
commands. It can spend an extra forecast to check up to four.

* **Near** requests a check within 0.00075 of zero.
* **Reverse** requests a check if the saving disappears or reverses.
* **Chosen** uses the gate fixed by earlier trips for each controller.
  Eight use reverse and sixteen use near.

At every tick keep all shared requests and give both gates as many
exclusive slots as the smaller queue can use. In each exclusive queue
rank by **close** (smallest absolute two-command saving), **far**
(largest) or **order** (original position). Signed gaps for exclusive
reverse requests are below −0.00075. Close here means the least negative
ones. The gate decides which requests qualify. Priority decides which
of those survive the cap.

## What improved?

Positive values are millionths of ten-command cost saved per start
at 1.5 times starting speed. Each of 24 existing controllers gets
equal weight. Every row compares the frozen assignment with using
a single gate for everyone under that same priority.

| Priority | Saving vs two commands | vs near | vs reverse | Correct gate choices |
| --- | ---: | ---: | ---: | ---: |
| Order | 123.96 | +0.05 | +18.31 | 18/24 |
| Close | 132.99 | +7.77 | +14.42 | 19/24 |
| Far | 116.95 | −5.47 | +21.05 | 18/24 |

Close saved **9.03** relative to order and **16.04** relative to far.
Both savings remained positive after omitting any controller or whole
panel separately. Order's tiny advantage over always using near
disappeared in some omissions. At ordinary speed, close saved 5.05
versus order and 10.34 versus far, with 18 correct choices and one
tie. Both speeds passed the [predeclared checks](../../../docs/plans/single-computer-ai-research/f28-steering-priority.md).

## Which forecasts made the difference?

Compare close with order at higher speed. Each vehicle has just
one chance to extend. We can replay both trajectories and count
how often extension helped or hurt compared with stopping at two
commands. Requests with no cost change still count against the quota.

| Assigned gate | Swapped slots | Helped / hurt among added | Helped / hurt among displaced | Net saving per start across all fits |
| --- | ---: | ---: | ---: | ---: |
| Reverse | 391 | 157 / 16 | 68 / 22 | +8.48 |
| Near | 359 | 146 / 61 | 137 / 22 | +0.55 |

The reverse group accounts for **94%** of the improvement. In the
near group more helpful decisions came with more harmful ones.
The results do not explain how the networks learned these margins.

Under the same quotas a selector that already knew every trip
outcome could save 155.19 against two commands. Close recovered
29% of the possible improvement from order toward that bound.
Always granting both gates their requested forecasts for their
respective vehicles would save 161.04 with different network work.
No timing or generalization claim follows from matching batch shapes.

## Does the earlier failure go away?

Only partly. A retrospective replay on the earlier, faster
[Steering shift](https://github.com/MrScripty/Tuldok/pull/741)
trips changed the chosen policy's advantage over near from −1.93
to +4.17. Close also saved 4.67 versus order there. But **only
15 of 24** assignments picked the better gate, below our threshold
of 18. The advantage on those trips came from the size of the
winning margins. This is a reanalysis of earlier validation data.
Both experiments share the same fitted controllers.

## Repeat

Recover the trusted Steering shift project at `be278ef5` in two
separate profiles. Connect the CPU environment in each. Set `root`
to the first workspace and run from the Tuldok checkout.

```bash
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
d=examples/model-families/priority
git -C "$root" switch -c study/steering-priority
python "$d/add.py" "$root"
git -C "$root" add code/priority_eval.py code/priority_rules.py project/benchmarks/priority.json
git -C "$root" commit -m 'Compare request priority with fixed steering budgets'
```

Use the same new commit in both copies. For each, set `base` to a
new directory and review the plan before approving the build.

```bash
tu plan "$root/project" benchmarks/priority --save-review "$base/review.json"
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
tu select-products "$base/outputs" --benchmark priority --with-inputs --save-to "$base/scores"
pin=$(sha256sum "$base/scores/products.json" | cut -d' ' -f1)
python "$d/verify.py" "$base/scores" "$pin" "$root/code/choices.json" > "$base/report.json"
python "$d/compare.py" "$root/project" "$base/scores" "$pin" "$base/report.json" > "$base/paired.json"
python "$d/audit.py" "$base/scores" "$pin" "$root/code/choices.json" priority > "$base/audit.json"
```

Keep the inventory digests. Set `base2` to the second directory.
For the retrospective check use the earlier score export and
its originally recorded digest.

```bash
python "$d/verify.py" --repeat "$base/report.json" "$base2/report.json"
cmp "$base/audit.json" "$base2/audit.json"
python "$d/audit.py" "$earlier" "$earlier_pin" "$root/code/choices.json" shift > "$base/earlier.json"
python "$d/audit.py" --table "$base/earlier.json" "$base/audit.json" "$root/code/choices.json"
```
