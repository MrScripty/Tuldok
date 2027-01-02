# Can unrelated vehicles change a steering decision?

**Yes.** Changing which vehicles shared a batch changed commands on
224 of 49,152 controller and start combinations. The same 24 controllers
and 2,048 initial conditions were used throughout. The vehicles do not
interact in the simulation. The planner couples them through its
decision to spend extra computation.

Each vehicle gets ten commands and can veto thrust once. At the first
extra opportunity to coast, short compares the next two commands.
Deep considers up to four. Group extends the forecast only if at least
four vehicles face that choice at the same tick. The previous study
suggested that processing tiny groups costs more than it saves.
This study used four fresh validation panels.

## How the choice flipped

Take controller 301 and start 360 in panel 720301. At tick 3, counting
from zero, the two-command forecast favored coasting by 0.001897.
The longer forecast favored thrust by 0.000056.

| How we assigned batches of 128 | Vehicles deciding together | Command | Final cost |
| --- | ---: | --- | ---: |
| Consecutive starts | 2 | Coast | 0.017250 |
| Round robin | 5 | Thrust | 0.017144 |

The short and deep controls kept the same commands and costs under
every layout. Regrouping switched the forecast length on 475 starts
across the controllers. On 224 the short and deep forecasts disagreed
on the command. Each change followed a threshold crossing, including
the example above. The initial changes propagated to 765 command
differences. Dealing round robin helped 118 and hurt 106. Twelve of
the 24 controllers experienced at least one change.

## Why the average looked good

| Whole batches of 512 | Cost saved per start × 1,000,000 | Network calls | Network input rows |
| --- | ---: | ---: | ---: |
| Short | 0 | 4,383 | 2,140,254 |
| Deep | 210.45 | 5,389 | 2,482,386 |
| Group | 209.14 | 5,220 | 2,480,574 |

Group kept 99.38% of the mean cost reduction of deep. It kept at
least 99.29% when omitting any one controller. It avoided 169 of
the 1,006 additional calls (16.80%) but only 1,812 input rows.
The aggregate check passed. The independent behavior check failed.
These counts do not establish a speedup. A caller requiring a
vehicle's behavior to be independent of its neighbors should keep
a fixed forecast horizon. Record batch membership and order when
reproducing a decision that uses group.

Even averaging each starting condition across controllers can hide
harm. Round robin raised mean cost for 86 starts. It raised cost on
at least one controller for 90. On start 503 in panel 720303, cost
rose by 0.000359 for seed 301 and fell by 0.001281 for seed 314.
The other 22 tied. The mean suggests improvement.

## How two controllers cancelled each other out

The largest such loss occurred on start 482 in panel 720304.
Controller 303 had four requests for a longer forecast at tick six
in contiguous batches and three with round robin. Controller 311
had three and six respectively. The cutoff was four. In each layout
the controller getting the extra forecast coasted, then braked one
tick later. Its cost was 0.0133684. The other braked immediately
and paid 0.0153540. Changing layouts exchanged the two trajectories.
The remaining 22 controllers tied, giving exactly zero average change.

[We replayed the decision](../../../docs/plans/single-computer-ai-research/b103-hidden-loss.md)
with the original trained weights. Changing only this vehicle's forecast
allocation reproduced all ten commands and the cost of the other
layout. The 127 other vehicles retained their commands and costs.
This isolates the cause of the cancellation for this start.

## Repeat

Use two separate trusted recoveries of Steering latency at f6c1a0cb
with the model family CPU environment connected. Each recovery
contains the Steering margin planner and the 24 original Steering
depth fits. Keep separate output directories. From Tuldok run

```bash
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
d=examples/model-families/cohort
git -C "$root" switch -c study/steering-cohort
python "$d/add.py" "$root"
git -C "$root" add code/cohort_eval.py project/benchmarks/cohort.json
git -C "$root" commit -m 'Compare the same starts under three batch layouts'
```

Use the same Git commit in the second recovery. For each copy
review the plan before building. Require 24 existing fits and 24
pending CPU evaluations with no training.

```bash
tu plan "$root/project" benchmarks/cohort --save-review "$base/review.json"
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
tu select-products "$base/outputs" --benchmark cohort --with-inputs --save-to "$base/scores"
pin=$(sha256sum "$base/scores/products.json" | cut -d' ' -f1)
python "$d/verify.py" "$base/scores" "$pin" > "$base/report.json"
```

Save both pins. With the second output directory in base2, run

```bash
python "$d/verify.py" --repeat "$base/report.json" "$base2/report.json"
```

The verifier replays both complete paths with the saved weights and
uses the coasting, lottery and lookahead checks. It checks all commands,
costs, workload counts and readings. A repeated evaluation must have a
new producer and retain the original fit. See the [protocol](../../../docs/plans/single-computer-ai-research/f24-steering-cohort.md)
and [per-fit results](../../../docs/plans/single-computer-ai-research/f24-results.json).
