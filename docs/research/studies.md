# What has Tuldok helped us learn?

These studies test ideas that fit on one workstation. A run can
reproduce exactly and still give an inconclusive or negative answer.
Start with the linked examples to repeat a study. The
[experiment log](../plans/single-computer-ai-research/plan.md)
records the designs, software, operating conditions and failures.

## Three questions tested on one 24 GiB GPU

Each study trained two alternatives at four paired seeds. We interrupted
training, continued from a checkpoint and repeated the study in fresh
local storage. Replays check reproducibility. They add no new seeds.

### How much context does the decoder need?

The [50.76M parameter byte decoder](../../examples/byte-decoder/)
predicts Python source. At context 512 we let each layer read either
all earlier bytes or the last 128. Both paths used dense computation.
Full attention won on three of four seeds. Average test loss fell
from 1.12201 to 1.08909 nats per byte. The 95% paired bootstrap
interval for local minus full was −0.02581 to +0.06939. The handful
of seeds leaves the choice open. Inspect the
[fit and replay records](../plans/single-computer-ai-research/l3-results.json)
and the [checkpoint comparison](../plans/single-computer-ai-research/m4-reference.html).

A separate short CPU experiment found five-word training matches in
two of 32 validation cases. Those two favored full attention, while
the other 30 favored local attention. Removing the matches left the
overall direction unchanged. This [sensitivity check](../plans/single-computer-ai-research/d12-sensitivity.json)
cannot certify the remaining cases as independent.

### Does a gate improve character generation?

The [24.86M parameter flow model](../../examples/character-flow/)
learned to turn noise into handwritten Japanese characters from
Kuzushiji-MNIST. Gating the conditioning signal improved the energy
score at all four validation seeds but only two test seeds. The held-out
result was inconclusive. The [seed sensitivity check](../plans/single-computer-ai-research/plan.md#w10a-results)
helps explain why. The average test difference was −0.000135.
Leaving out the pair at seed 17 reduced it to −0.000024. That one
pair accounts for much of the apparent improvement. The primary
comparison keeps all four pairs. Compare [samples from matched noise](../plans/single-computer-ai-research/i4-paired.png)
and [scores from the GPU study](../plans/single-computer-ai-research/i4-results.json).

We also asked whether sampling could cost less. On the smaller CPU
pilots, four midpoint steps used eight model calls, compared with 32
for the reference Euler solver. Sampling 640 images took 0.147 versus
0.503 seconds on the reported timing measure. Both eight-call methods
met the declared quality limits. See [paired images](../plans/single-computer-ai-research/i2-samplers.png)
and [class-level results](../plans/single-computer-ai-research/i2-pilot.csv).

### What keeps a simulated plume from disappearing?

In the [18,181 parameter world model](../../examples/plume-world/),
each destination could average nearby densities, or each source
could distribute all its mass among neighbors. The second rule
enforces conservation. At step 48, held-out relative error fell from
64.12% to 4.47%. The first rule lost or gained up to 66.93% of mass.
This is the clearest architectural result on these tasks. It concerns
the controlled transport simulator. General fluid prediction remains
untested. See the [GPU measurements](../plans/single-computer-ai-research/s2-results.json)
and [interactive CPU scene](../plans/single-computer-ai-research/s1-scene-33.html).

An [interrupted training run](../plans/single-computer-ai-research/m11-plume-recovery.md)
let us test a different explanation. If the gather model simply got
the total mass wrong, scaling the final forecast to the initial mass
should recover the density field. This helped all twelve validation
families at update 3,500, yet average error remained 56.57%. The
model also put density in the wrong places. This is a diagnostic
on one seed. The original test result above is unchanged.

Why did a later checkpoint make worse forecasts? In a
[routing experiment](../plans/single-computer-ai-research/s9-plume-routing.md),
we let the model use the previous true density to decide how to move
its own prediction. The later checkpoint's disadvantage fell from
0.788 to 0.155 percentage points. The earlier model relied more on
its own feedback. Taking it away **increased error at both checkpoints**.
The result concerns twelve validation families from one trajectory.

Does the timing matter? In [six equal windows](../plans/single-computer-ai-research/s10-plume-windows.md),
guidance during steps 17–24 narrowed the gap most because it made
the earlier model worse. Guidance during the last eight steps lowered
both models’ errors. Comparing equal periods just before and after
the command split gave opposite answers for Continue and Turn.

## Smaller experiments and negative findings

* [Why does lowering mass increase JEPA’s lead?](jepa-empty-response.md)
  The prediction on an empty field accounted for 18.17 of the 18.35
  extra points on learned magnitude. Density still favored direct training.

* [Does steering explain the JEPA reversal?](jepa-steering.md)
  Both groups kept the same winners when we removed uniform steering.
* [Does the JEPA ranking flip on the same plumes?](jepa-case-overlap.md)
  Changing spatial access while holding supervision fixed flipped
  the mean ranking on all 64 sharp families in each cohort. The
  original readout comparison was less consistent across fits.

* [Does equal steering correction help JEPA more?](jepa-equal-motion.md)
  At both distances and in both cohorts JEPA recovered more density
  error. The twelve-pair comparison still favored JEPA for learned
  gradient magnitude and direct prediction for calculated gradients.

* [Does the reversal survive six pairs?](jepa-six-subsets.md)
  All 924 ways of keeping half the replication fits preserved the
  average ranking on both panels. Only 17 of 64 sharp plume families
  showed both rankings for every subset.

* [Does the readout change which plume model wins?](jepa-readouts.md)
  On 64 new simulated families the average ranking on sharp plumes
  reversed when we supplied the gradient calculation. Across six
  paired seeds the gap moved 7.08 percentage points toward direct
  training. Each individual ranking remained uncertain.

* [Action-conditioned JEPA](../../examples/plume-jepa/) predicted hidden
  features eight steps ahead in the plume simulator. Across four paired
  CPU seeds, held-out density error averaged 29.67% with commands, 45.30%
  with commands hidden and 41.37% with a stationary forecast. Giving it
  the other branch's commands raised error to 59.37%. The error in how
  much the two futures differed was still 65.88%. This study tests the
  value of commands within JEPA. In a [follow-up with matched training
  work](../plans/single-computer-ai-research/plan.md#s5-results), direct
  prediction had lower endpoint error across six paired seeds on average
  (14.48% versus 20.56% for JEPA).
* [Why did a frozen countdown help steering?](steering.md) Giving a
  fixed late reading control over when to coast cut mean cost by
  22.93% on the countdown-trained policies. The guide follows 21
  studies and traces which controllers were reused when testing longer
  forecasts and measuring the cost of small batches.
* [Where do the steering policies lose ground?](../../examples/model-families/steering/)
  A controller with knowledge of the simulator beat both policies on
  average. On 256 fresh starts, the first ten decisions accounted for
  57% of excess cost at seed 17 and 72% at seed 29.
* [Model families](../../examples/model-families/) tested synthesizing
  held-out pitches, answering a query about a pair of objects, adapting
  frozen full-precision and packed four-bit weights with LoRA, and
  learning a control policy. Ten CPU fits reproduced 2,592 observations.
  The four-bit base was unpacked for FP32 arithmetic.
* [Wave prediction](../../examples/paired-waves/) compared two learning
  rates on 400 waves. Raising the rate from 0.001 to 0.002 reduced mean error from 0.06172
  to 0.05650 over four fit pairs. The number of independent seed pairs
  was four, even though each fit produced hundreds of predictions.
* [Support routing](../../examples/text-intents/) showed how lower
  median loss can hide worse mean loss and a severe account-access
  regression. The nine authored messages make a teaching example.
* [Reading an archived result](../../examples/agent-reading-study/project/notes/finding.md)
  compared software agents using saved comparisons with agents reading
  ordinary files. Neither route produced a passing answer in three
  attempts. The result tells us nothing about human usability.
* [Does the plume readout effect replicate?](../../examples/plume-jepa/REPLICATION.md)
  On new data and twelve new training pairs the gap moved 9.21 percentage
  points toward direct training when both models used a known gradient
  calculation. The 95% paired interval was +5.44 to +12.98 points.
  The example includes project preparation and an offline verifier.
* [JAX rotation experiment](https://github.com/MrScripty/Tuldok/pull/360)
  tested whether a six-coefficient model could learn clockwise and
  counterclockwise turns. Adding signed coordinates made the correct
  rule linear. Error after 16 turns fell from about 0.750 to 0.000209.
  We checked all intermediate steps because a stationary prediction
  would look perfect after 16 quarter turns. This exercises a small
  JAX program on CPU and CUDA. Large JAX training remains untested.

## What does the 90% threshold mean?

Divide Tuldok's median training rate by the direct PyTorch median
on the same workload. Include scheduled saves in the timed window
after warmup. At 10,000 tokens/s directly, 9,000 tokens/s meets
the floor. This allows 11.1% more elapsed training time for fixed
work. It says nothing about accuracy, startup, setup, diagnosis,
human effort or the fraction of the development goal completed.

| GPU benchmark | Direct median | Tuldok median | Ratio | Lowest paired ratio |
| --- | ---: | ---: | ---: | ---: |
| [Decoder, two pairs](../plans/single-computer-ai-research/b6-decoder.json) | 79,706 tokens/s | 79,149 | 99.3% | 96.8% |
| [Decoder, three rounds with DVC](https://github.com/MrScripty/Tuldok/pull/357) | 80,800 tokens/s | 80,494 | 99.6% | 98.8% |
| [Character flow](../plans/single-computer-ai-research/b8-images.json) | 26,558 images/s | 26,718 | 100.6% | 96.3% |
| [Plume](../plans/single-computer-ai-research/b7-transport.json) | 3,315 windows/s | 3,221 | 97.2% | 82.8% |

Each median passed. The slow plume round matters for predictability.
The small differences near 100% do not demonstrate a speed win.
The [shared CPU decoder](../plans/single-computer-ai-research/b1-cpu.json)
reached only 70.0% in one comparison. Keep the CPU failures visible.

For your own paired benchmarks with three timing sessions, use
`tu uncertainty project tokens_per_second --unit session --group-by round --pair A B --rate-floor 0.90 3`.
[Compare median and individual rates](../contracts/project-folder.md#paired-experimental-units)
with the baseline first. [Replaying the original measurements](../plans/single-computer-ai-research/b30-session-rates.md)
also shows how changing the baseline affects the plume comparison.

Even a passing training rate can hide slower iteration. On the plume
project Tuldok automatically recognized a note edit in 0.344 seconds
versus 0.857 with DVC. An evaluator change took 5.065 seconds versus
4.426 with DVC and 3.459 with a manually selected Python command.

## Does the same case get worse on every metric?

On plume validation at seed 17, scene 82 showed the smallest endpoint
improvement and scene 34 the smallest mass improvement. Response got
worse on scene 20. [Rank each metric on the same fits](../contracts/script-v1.md#rank-current-cases)
and check the outcome before calling the first case a regression.
[Checking the shared inputs once](../plans/single-computer-ai-research/b35-current-metrics.md)
cut the time to rank six outcomes on two pairs of fits by about 5× on
images and 4× on plumes. Direct Python with the right files already
selected was faster. These rankings locate cases for investigation.
They do not establish a cause.

On image validation, the gated model had worse energy scores on both
seeds for six of ten character classes. Only four of those six had consistently
worse mean squared flow prediction error. Two had mixed results. On plume validation,
none of the twelve scenes lost on both seeds on any one of the six
outcomes, including response. A loss at seed 17 can disappear at seed
29. [Check the same readings across seeds](../contracts/script-v1.md#find-readings-that-regress-across-seeds)
and [inspect the comparison protocol and timings](../plans/single-computer-ai-research/b36-repeated-losses.md).

## What happens if you undo an evaluation change?

We tried four ways to return to a one-case report after expanding
the list of worst cases. On the [three CPU studies](../plans/single-computer-ai-research/plan.md#b23-results-on-december-28-2026)
all four produced identical scores, models and samples. DVC restored
all 12 earlier reports without recomputation. The ordinary Tuldok
build and Snakemake reran the evaluator every time. Direct Python
was quickest when given the right saved folder. No tool retrained.
On a new evaluator edit, Tuldok cleared the 10% time advantage over
both automatic alternatives only on plume. These measurements exclude
the time a person needs to find the right directory or verify a
research conclusion.

You can now [restore an earlier evaluation](../research-projects.md#return-to-an-earlier-evaluator)
explicitly. After trying an additional error metric on six JEPA and six
direct fits, we recovered all 12 original evaluation IDs. The next
build ran zero steps.

In a [fresh comparison](../plans/single-computer-ai-research/plan.md#b25-results-on-december-28-2026),
all three tools activated and verified saved results. Median times
ranged from 353 to 417 ms for Tuldok and 972 to 1,024 ms for DVC.
Direct Python took 7 to 10 ms with the correct directory supplied.
These are six returns per small CPU project, with edits already committed.

## How does Tuldok compare on other research tasks?

* [Recovering after the evaluator failed](../plans/single-computer-ai-research/b47-evaluator-failure.md)
  reused every fit across Tuldok, Metaflow and direct Python. All 27
  retries reproduced the case scores. Tuldok's median retry took
  2.5–21.4% less time than the local Metaflow flow and 18.5–33.2%
  more time than direct commands with the right paths supplied.
  The failed evaluator had already written complete scores, making
  the producing run's exit status important when reusing results.
* [MLflow and a direct Python index](https://github.com/MrScripty/Tuldok/pull/358)
  returned the same ordered results as Tuldok for all 108 paired cases.
  Tuldok opened and answered faster than MLflow, then took slightly
  longer on repeated queries. The prepared Python index was fastest.
  Registration and creating lineage require separate measurements.
* [Accelerate and direct PyTorch](https://github.com/MrScripty/Tuldok/pull/361)
  matched Tuldok in 27 CPU checkpoint tests across the three studies.
  Every restart matched uninterrupted training. No project met the
  separate goal of reducing time through the first resumed update by
  10% versus the fastest control.
  That update repeated work. A [fresh comparison through the first new update](../plans/single-computer-ai-research/b33-restart-progress.md)
  found that Tuldok took 14.2% less time on images, 1.1% more on the
  decoder and 10.7% more on plume than the faster control. These are
  three CPU rounds per project with considerable startup variation.
* [Optuna and Tuldok](../plans/single-computer-ai-research/b14-halving.json)
  both chose 0.002 when adding a second learning rate to a saved CPU
  decoder search. With the stronger rate first, the median command took
  3.677 s in Tuldok and 4.219 s in Optuna. With it second, both trials
  finished and the medians were 4.483 s and 5.100 s. Each order had two
  repetitions. Timing included a fresh interpreter. Tuldok used a running
  PostgreSQL server and Optuna used SQLite.
  Tuldok logged 8 and 14 extra updates after rejection. Optuna logged
  none. A [later Linux test](../plans/single-computer-ai-research/g24-wake.json)
  of Tuldok alone recorded one extra update in each repeat after enabling
  file notifications. The original timings predate that change.

## Which tools should we compare?

Compare a working combination of tools and the strongest specialist
for each task. The [earlier survey](competitive-landscape/) examined
source and documentation. Treat its exclusivity claims as hypotheses.
These proposed tests extend the narrow comparisons above. For example,
the two-rate search leaves selection quality under a fixed budget open.

| Task | Candidate tools | What to measure |
| --- | --- | --- |
| Run a study from raw inputs to a reproducible decision | [ClearML](https://clear.ml/docs/latest/docs/pipelines/), or [Metaflow](https://docs.metaflow.org/metaflow/debugging) with [MLflow](https://mlflow.org/docs/latest/ml/tracking/) | Installation, code added, first result, invalidated steps and recovery after an evaluator failure |
| Label and audit data | [Label Studio](https://labelstud.io/guide/) and [FiftyOne](https://docs.voxel51.com/user_guide/evaluation/index.html) | Find seeded labeling errors and hidden duplicates, review false alarms, reproduce the corrected split |
| Change model code and recover training | [Lightning](https://lightning.ai/docs/pytorch/stable/reference/common/checkpointing_basic), [Accelerate](https://huggingface.co/docs/accelerate/usage_guides/checkpoint), [Flax](https://flax.readthedocs.io/en/latest/) with [Orbax](https://orbax.readthedocs.io/en/latest/guides/checkpoint/orbax_checkpoint_101.html) for JAX | Compare within each backend. Check the next batch, optimizer, random streams, lost updates and time to useful work |
| Allocate a fixed trial budget | [Optuna](https://optuna.readthedocs.io/en/stable/) and [Ray Tune](https://docs.ray.io/en/latest/tune/api/schedulers.html) | Best validation result under equal budgets, extra work after stopping and selection bias on a reserved test set |
| Diagnose a regression | [MLflow](https://mlflow.org/docs/latest/ml/tracking/), [Weights & Biases](https://docs.wandb.ai/), [lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness) for language tasks | Identify the same failed examples, model revisions and dataset versions. Time registration and repeated queries separately |
| Inspect spatial failures | [Rerun](https://docs.rerun.io/dev/index.html) with a simulator or a [PhysicsNeMo](https://docs.nvidia.com/physicsnemo/latest/overview.html) model | Locate the first conservation failure and verify the offending region, time and action in synchronized predictions |

Use local configurations where available. Disclose service requirements,
data transfers and custom glue. Keep the workload, seeds, budget and
success criteria fixed. Distinguish an automated timing from a person's
ability to diagnose a problem and make a defensible decision. The
independent walkthrough waits for a complete candidate.

Verify interface behavior directly against project files, recorded
run IDs, plans and measurements. Earlier small local language model
reading exercises are historical observations. Their answers do
not determine scientific findings or platform acceptance. Further
acceptance checks do not require language model inference.
