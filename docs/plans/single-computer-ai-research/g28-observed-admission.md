# G28 · Check for intermittent GPU contention before committing to a fit

The interrupted plume continuation could start but stopped after
25 seconds when GPU compute could no longer be attributed. A separate
90-second trace found other compute in 11 of 180 readings. A later
trace found it in 19 of 180. Neither trace tells us which process
interrupted training.

## Before implementation

Keep the existing one-shot CLI and Python response. Add an optional
bounded period after the first successful admission. Recheck the same
policy against the same initially observed desktop clients. Never enroll
an arrival as an existing client. Stop at the first refusal, unavailable
lock or monitor error. Do not occupy the GPU slot between checks. Keep
the JSON size bounded and exclude client names and IDs. A successful
observation cannot authorize a launch.

Test the CLI, Python and the real isolated probe protocol with scripted
readings on CPU. Require the original check to pass on a quiet first
sample and the extended check to detect a brief later arrival. Verify
terminal evidence, changes in client identity, slot contention, invalid
durations and monitor loss. Rehearse the timing of both stored traces
with a same-user stand-in at the measured allocation sizes and a quiet
synthetic utilization, since the original trace has no process identity.
Compare outcomes on the first 90 seconds. Retain the original time
spacing for at least one replay. Separately use a short read-only
hardware observation with the desktop policy. No CUDA workload.
