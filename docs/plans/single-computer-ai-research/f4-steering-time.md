# F4 · Does a clock improve steering?

## Protocol before training

The two policies in the previous [control pilot](../../../examples/model-families/)
differed in avoidable late cost. Test whether observing the finite
horizon helps new policies make the final ten choices. These new
fits cannot establish why those two particular seeds diverged.

Fork model-families revision `487aeef5`. Use 16 consecutive fresh
training seeds 101–116. Within each seed initialize two 3–24–3
tanh networks identically. Keep signed momentum, learning rate 0.008,
entropy term, 360 updates, batch 64 and 20 actions from the pilot.
The third input is either zero or a linear clock from +1 on decision
one to −1 on decision twenty. Match initial states and random streams
for action sampling. Sampled actions and subsequent states can differ.
Check every update's generator digest. Use one CPU math thread,
CPython 3.12, PyTorch CPU 2.14, no CUDA, private PostgreSQL 16 and
a 4 GiB client limit without swap. Allow 300 seconds per run.
Use all final fits without selection.

Draw 512 fresh starts once with the pilot generator and seed 81629.
Advance all of them through ten steps with the same fixed controller
taking the negative sign of position plus three times velocity.
Measure the greedy policy's **remaining ten-step cost** from those
identical states. Any optimal remaining cost would cancel in a paired
difference. This isolates late decisions under one handover rule.
Also report total greedy cost from the original starts and the effect
of setting the clock to zero at evaluation on the same handovers.
This last intervention checks reliance on time and may cause input
distribution shift. Use the pilot's float32 simulator.

For each seed average each cost over the fixed panel. Report clock
minus constant. Require both a lower mean late cost across seeds and
a two-sided exact paired sign test below 0.05 to declare improvement.
Omit exact ties for that test. Treat training seeds as the independent
units conditional on these starts. Report all paired differences,
including losses. Other outcomes are descriptive. Recompute the
scores from saved actions within 1e-5 absolute cost and check the
paired results against Tuldok. Rebuild in fresh storage and compare
all actions, weights and measurements exactly. Preserve the new
study as a Git child with its actual evaluation-to-fit links.

## December 30 results

The [example](../../../examples/model-families/time/) includes commands,
costs and interpretation. See [all 16 paired changes and 64 run IDs per
build](f4-results.json) in seed order 101–116. Protocol `f260e06b`
preceded training on Tuldok `bb875a8c`. The retained study is
`f7b8552d` on branch `study/steering-time`.

The improvement criterion failed. Mean late cost fell 0.003455 with
eight wins, eight losses and no ties (two-sided exact sign p = 1).
The largest gain was 0.031997 at seed 102 and the largest loss
0.026043 at seed 105. Total cost increased 0.000585 on average.
Masking the trained clock raised late cost 0.003480 on average.
These are paired training outcomes conditional on one fixed panel
and one handover controller. The sign test concerns the probability
of a win among non-ties. It does not test equality of means.

* The 16 distinct initial weight fingerprints matched within pairs.
  Generator states matched at every update within each pair.
  All fits used 171 parameters and 23,040 training episodes.
* For both exports, verified every input tree, recomputed greedy
  choices from saved tensors and replayed costs in NumPy. Paired
  means matched `v1.compare_saved_seed_metrics` within 1e-12.
  Each follow-up plan requested zero builds.
* A fresh Git bundle clone in separate storage and PostgreSQL database
  reproduced all weights, state and action arrays and 49,152 observed
  values exactly. Each `tu verify-backup --checkpoints` verified 32
  step-180 output checkpoints. Neither build resumed a fit.
* Ten local tests passed, including exhaustive small sign panels and
  the absolute time at handover. The installed Map on an isolated
  project opened all 32 evaluations, fits and recipes at widths 390
  and 1440 and passed reload and sign-out. Publishing used the run
  graph exporter from `536a4477`. All 327 older entries were preserved.

For follow-up, automate the join between verified recipe inputs and
seed comparisons. The current multi-metric report is descriptive and
does not verify fit ancestry itself.
