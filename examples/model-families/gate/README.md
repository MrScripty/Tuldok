# Can a vehicle decide when to look farther on its own?

**Yes, on these starts.** A vehicle saved 54.22% of the benefit of
always planning four commands ahead with 19.10% of the extra network
inputs. It made identical decisions in batches of 512, in contiguous
groups of 128 and when dealt round robin into groups of 128. A
previous rule that relied on the number of vehicles deciding at
once sometimes changed commands when other vehicles joined a batch.

## What to look for

The countdown controller can skip thrust once in a ten-command trip.
At its first extra chance to coast, coasting saves cost on the first
command. Compare using the skip now with keeping the ordinary
controller's choice. Is that saving still positive after two commands?

- **Reverse** looks up to two commands farther if the saving has
  disappeared or turned negative.
- **Near** looks farther when the two-command saving is within
  0.00075 of zero, including either boundary.

Each rule acts on its own vehicle. We chose them on earlier data and
tested both on four new validation panels of 512 starts with the
same 24 fitted controllers. The table counts full batches, excluding
separate reflection checks. Savings are mean reductions in cost per
start relative to short, multiplied by one million.

| Rule | Saving | Calls | Network input rows | Fits improved over short |
| --- | ---: | ---: | ---: | ---: |
| Short, two commands | 0 | 4,406 | 2,140,764 | — |
| Deep, up to four | 183.63 | 5,449 | 2,484,132 | 20 |
| Reverse | 99.57 | 5,144 | 2,206,362 | 21 |
| Near | 91.72 | 5,132 | 2,209,944 | 23 |

Reverse saved 14.49% more per extra input row than near. The advantage
was at least 12.03% leaving out any one fit. Reverse used 12 more
calls than near. Measuring runtime requires a separate comparison.

## Why reverse led on average

The rules shared 2,063 extended forecasts. Only their remaining
choices could separate them. We replayed both possible command paths
for each vehicle. Positive totals below are reductions in ten-command
cost summed across starts and controllers relative to short.

| Which rule looked farther | Selections | Helped | Hurt | Net saving |
| --- | ---: | ---: | ---: | ---: |
| Both | 2,063 | 775 | 101 | 2.3783 |
| Reverse alone | 3,506 | 1,185 | 146 | 2.5158 |
| Near alone | 3,827 | 1,390 | 384 | 2.1298 |

Near alone changed more decisions and helped more often. It also
hurt 384 vehicles compared with 146 for reverse alone. The difference
in total cost came from the sizes and signs of these changes.

Consider start 63 in panel 720401 with fit 301. Coasting led by
0.000053 after two commands. Reverse stopped there. Near continued
and found a disadvantage of 0.000880 after four commands. Choosing
thrust reduced the actual trip cost from 0.025153 to 0.024139.

## Which rule should I use?

For a limited network input budget across this mix of controllers,
reverse met our criterion. It retained at least 50.49% of the deep
saving after leaving out each controller in turn. The same conclusion
need not hold for a particular controller. Reverse beat near on
only 8 of 24 fits. Relative to short, reverse hurt three fits and
near hurt none. Check the intended controller separately.

An [exploratory check](sensitivity.py) after the main comparison
found a mean advantage for reverse of 7.85 millionths but a median
disadvantage of 5.49 millionths. The mean stayed positive with any
one fit removed. Six of the 276 ways of removing two fits reversed
it. Omitting 308 and 311 together gave the largest shift, to a
disadvantage of 3.11 millionths. These omissions measure sensitivity
to these specific fits. They give no probability for a new fit.

## Repeat

Use two trusted recoveries of Steering cohort at b9cc2e3e with
the model family CPU environment connected. Keep separate output
directories. From Tuldok run

```bash
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
d=examples/model-families/gate
git -C "$root" switch -c study/steering-gate
python "$d/add.py" "$root"
git -C "$root" add code/gate_eval.py project/benchmarks/gate.json
git -C "$root" commit -m 'Choose extra forecasts independently from the signed two-step saving'
```

Use the same Git commit in the second recovery. For each copy
review the plan before building. Require 24 existing fits and 24
pending CPU evaluations with no training.

```bash
tu plan "$root/project" benchmarks/gate --save-review "$base/review.json"
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
tu select-products "$base/outputs" --benchmark gate --with-inputs --save-to "$base/scores"
pin=$(sha256sum "$base/scores/products.json" | cut -d' ' -f1)
python "$d/verify.py" "$base/scores" "$pin" > "$base/report.json"
python "$d/sensitivity.py" "$base/report.json"
```

Save both pins. With the second output directory in base2, run

```bash
python "$d/verify.py" --repeat "$base/report.json" "$base2/report.json"
```

The verifier reconstructs both paths with the saved weights and
checks the commands, allocations, costs, work and all readings.
The second copy must have new evaluation IDs and identical fits.
See the [protocol](../../../docs/plans/single-computer-ai-research/f25-steering-gate.md)
and [results](../../../docs/plans/single-computer-ai-research/f25-results.json).
