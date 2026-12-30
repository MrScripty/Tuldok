# G30 · How much work could I have to repeat?

## Protocol before implementation

At 603e9ac8 the measured decoder [recovery](b39-recovery.json)
spent about half a second staging the checkpoint. Repeating two
updates accounted for about four seconds between the first resumed
and first new observations. A [planned stop](r21-measured-stop.md)
can preserve all updates, but a crash can still lose work.

Use one successful, uninterrupted counted pilot with a measured
periodic checkpoint. Compare the recorded interval and explicitly
requested alternatives at a fixed work target in the CLI and Python.
Do not change the job. Report projected runtime, save cost, retained
output, rotation allowance and the maximum number of completed
updates since the preceding successful save. Count warmup from
step zero, publication failure at a due update and failure before
publishing the final model. Assume previous saves are readable and
publication blocks the next update. Do not extrapolate the duration
of warmup or treat this as the time to restart.

Check small schedules by enumerating failures at each step. Include
a final partial interval, exact multiples, no saves, missing sizes,
growth, rotation, resumed attempts and unsupported schedules.
Require the original interval to reproduce the existing forecast.
Refuse changes that move a save into the unmeasured warmup.

Run fresh seed-17 CPU pilots using the B1 profiles, CUDA hidden,
one training thread, CPU 4 and a 3 GiB limit. Use the same targets
and change only save_every from 24 to 8 for 48 decoder updates,
800 to 250 for 1,600 image updates and 600 to 200 for 1,200 plume
updates. Save each forecast before its new fit. Require exact save
counts and retained steps and identical traces, tensors and held-out
validation. Report timing and output errors against 15% and 5%,
respectively, without discarding misses. These are single observations
on a shared computer. No speed or GPU claim follows.

Repeat the changed recipes with cancellation requested after observing
at least steps 35, 1,300 and 1,050 respectively. Select the newest
valid checkpoint, continue it and compare the joined and repeated
trace, final weights and validation to uninterrupted training. Report
actual observed steps at termination and any missed cancellation.
Use isolated projects and retain the logs and products.
