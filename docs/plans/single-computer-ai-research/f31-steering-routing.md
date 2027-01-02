# F31 · How much steering work pays for choosing a rule?

## Decision before measuring latency

Use the two independently trained copies of Steering demand, project
8b4bf786. Reuse all 24 controllers and the published choice, including
the tie at 24 requests. We already know trip costs. This is a timing
follow-up on validation data. The two copies are checks of repeatability
and timing order, with the same seeds and trips.

Measure one calibration over the cohort and subsequent blocks of
2,048 starts per controller. A block has four panels, each processed
in batches of 512. Charge calibration for the short policy on the
original starts at 1.5× speed on panels 720801–4, counting replacements
and choosing the top eight with lower seed first. Exclude mirrored
checks. Repeat six times after one warmup. Include the cost of choosing
the rule from the stored assignment on every outcome batch.

Replay panels 720901–4 on CPU. Use both fixed close priorities,
the assigned policy with close and arrival priority, short and deep.
Time a complete ten-command simulation, including neural calls, ranking,
state updates and final cost reductions. Warm each route once per panel.
Use six orders balancing position and preceding method within each
panel. Reverse the orders, controller sequence and panels for the
second copy. Report wall and thread time separately. Use one CPU
thread on core 6, a 4 GiB cap, no swap, no CUDA and a ten-minute
limit per copy. Exclude file reads, model setup, verification and
training. Keep interruptions from the shared host in the observations.

Use the sum over controller and panel of median time across the six
orders for a typical block. Add one median whole-cohort calibration
to the assigned routes only. Compare one, ten and one hundred blocks.
A fixed baseline can be replaced on this workload if assignment lowers
mean cost and takes at most 5% longer on wall and thread clocks on
both copies at that horizon. Also report the first integer block count
meeting the time bound, or no finite count when the steady rate
prevents it. Compare short and deep separately for the tradeoff with
different neural work. Do not infer real-world deployment latency,
statistical significance, or performance at a different batch size.

Require both pinned exports per copy to verify before and after reading.
Check the original producers, weights, calibration counts, actions,
offers, gaps, first skipped command, selections, costs and call shapes.
Check reflections outside timing. Require identical decision evidence
and distinct fit and evaluation IDs across copies. Do not schedule
training or evaluations. Preserve the raw observations, project parent,
Map links, replay instructions and refused mismatches.

## Additional calculation after seeing the costs and times

Short and deep span a larger cost range than the improvement from
routing. For a simpler comparison, use deep on two of four panels
and short on the other two. Try every pair, keeping the same panel
choice for every controller. Count network calls and rows. Use the
recorded costs and median times of complete batches, charge no
calibration to either side, and give the assigned policy its original
choice for free. Report whether all six mixtures cost less and use
less wall and thread time in both passes. Check sensitivity to omitting
each controller. This is a retrospective calculation on recorded
batches. It excludes dispatch overhead and cannot establish how
running a mixed policy would affect timing. Do not choose a best pair.

## Direct check after reconstructing the six schedules

All six used less time in the reconstruction. Now time complete
four-batch loops, allowing the policy to change depth between batches.
Run both alternating orders (deep or short first) and assigned on
the original validation panels in order. Retain one warmup per
method. Time all six permutations per controller. Reverse controller
and permutation order on the second copy. Include the choice on each
batch, exclude calibration, and check costs and decisions against
the original traces. Use the same caps, clocks and median aggregation
as above. Require lower cost and at least 5% faster elapsed and thread
time for both alternating schedules in both copies to recommend a
fresh validation study. Report individual contrasts and retain
misses. These starts and costs are already known.
