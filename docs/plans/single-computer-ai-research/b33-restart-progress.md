# B33 · When does a restarted trainer make new progress?

## Comparison fixed before changing the harness

At 172f13af the [B12 comparison](b12-restarts.json) stopped its launch
clock after the first resumed update. All three trainers still had
another repeated update to do then. Use the same CPU checkpoint layers,
profiles, seeds and order rotation. Keep the original launch endpoint.
Measure launch through the last repeated update and through completion
of the first update beyond the interrupted trainer's last observed step.
Determine the boundary from its recorded trace before launching the child.

The primary endpoint is elapsed seconds from fresh process launch to
the first new completed update. For each project take the median of
three restarts per engine and compare Tuldok with the faster median
of direct PyTorch and Accelerate. Require at least 10% less time to
claim a win on that project. Show all timings including misses. Keep
the two checkpoints of progress after restore distinct from restore
latency. Comparisons cover trainer startup and training, excluding
project staging, user decisions, failure detection and cancellation.

Run the nine quick rehearsals first. Use the B12 settings of 48,
1,600 and 1,200 updates for the decoder, image generator and world
model. Checkpoint halfway and complete two more updates before exiting.
Require exact traces including both repeats and the first new update,
equal final training state including RNG, and rejection of same-size
corruption on every restart. Compare settings, dataset, trace and
final state with B12 and identify any drift. Retain raw step traces
privately. Keep historical timing reports readable.

Use the same CPU and Python environment for all engines, CPU 4,
one training thread, CUDA hidden, offline data and a 3 GiB memory
limit for the group. Require 3 GiB free before each launch and use
the existing 600-second process deadline. Stop the comparison after
55 minutes. The three within-machine timings measure variability
of repeated launches. They do not represent independent model fits.
