# G46 · How much variation is visible with two unmonitored fits?

## Protocol before changing the probe

In the [storage study](https://github.com/MrScripty/Tuldok/pull/722),
one decoder session spent 867 additional milliseconds on updates where
neither path took a snapshot. Researchers need to distinguish a total
time difference from a measurement of the snapshot itself.

Keep the existing paired decoder experiment and ordinary report shape.
Offer one explicit control that runs both fits without any snapshots,
including during warmup. Preserve step order, RNG, synchronization,
state checks and workload. Require a distinct marker, empty sample
and timing lists and no published memory report. The cadence in a
control selects only the positions to compare. Never launch extra
training implicitly. Maintain support for historical monitored data.
Reject inconsistent or incomplete records. Report the contribution
of each group of steps and show both execution orders. No automatic
subtraction across sessions.

Test both cadences, failure cases, signed arithmetic and exact count
and timing identities on the CPU. Recompute the breakdown independently
for all four archived G40 records and eight G45 sessions. Include
malformed controls and records with no actual samples.

On the G40 CPU decoder inputs run monitored, bare, bare, monitored
at every fifth step and then repeat at every step. Pin one thread
to CPU 6 at reduced priority, 5 GiB RAM, no swap, CUDA hidden, no
concurrent trial from this study. Allow 120 seconds per process.
Use the logger at 9b3439de and identical inputs for all eight. Require
exact training checks, the G40 memory report on monitored runs and
no memory report for either control. For each bare pair flag absolute
total variation above 5% at fifth cadence, or absolute median paired
variation above 2 ms or a ratio outside [1/1.15, 1.15] at every step.
These are diagnostics of the experiment's resolution. They cannot
establish a speedup, estimate a population variance from two sessions
or qualify GPU performance. Keep all measurements and failures.
