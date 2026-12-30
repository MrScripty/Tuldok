# G31 · How often can the decoder inspect GPU memory?

## Protocol before implementation

[G19](plan.md#g19-results) measured throughput after a sampled warmup.
It cannot tell a researcher what the four snapshots cost inside training.
Use its byte decoder, corpus, full attention, BF16 and AdamW. Keep the
study trainer untouched. At a2433966, compare two copies of Fit in one
process using the same initial seed, packed offsets, learning rates and
dropout RNG states. Restore the common RNG before each update and compare
the resulting states. Alternate first position. Synchronize before timing
and through completion. Include hooks, snapshots and summary construction.
Exclude RNG restoration, report I/O and the final state comparison.

Require exact traces including loss and gradient norm, equal scheduler,
parameters, gradients and optimizer tensors. Check all four phases,
allocator availability, input, activation, weight, gradient and moment
bytes independently. Record raw times and allocator peaks. The two fits
share one allocator. Its peaks describe this paired test, not one fit.
Check CPU-only first, including rejected device mismatches, report
publication and the existing guard and meter suites.

Run up to three separate managed trials on the reference GPU. Use six
warmup pairs followed by 50 timed pairs per trial. Use a 30 second
wall limit per launch, 8,192 MiB reserve, 6,144 MiB job cap and 128 MiB
background allowance. Observe admission for five seconds before each,
hold the workstation slot, check telemetry and kernel errors after each
and stop on refusal, missing readings, driver trouble or instability.

Report median paired extra time and ratio of median times per trial.
Investigate any trial over the G5 threshold of 2 ms added or a ratio
over 1.15. Report both orders separately. Treat launches as sessions
and steps as repeated observations. If over budget, profile the phase
reader on CPU and test a lower cost path against the same checks.
A cadence forecast may divide positive incremental cost by the interval.
Require actual timing before recommending a cadence.

## CPU cost follow-up before changing the reader

The CPU rehearsal took 10.38 ms extra per sampled update at 16 layers,
width 96, three heads, context 32 and batch two on one thread. A separate
cProfile run attributed 1.237 of the 1.378 seconds in sample to the
storage traversal. Across 224 samples it visited 132,036 tensors. Check
whether a single pass for parameters and gradients plus keeping device
objects through collection reduces this cost. Preserve overlap priority,
node limits and live state changes. Never reuse tensor identities across
snapshots.

Alternate the old and new readers over 100 pairs after ten warmups in
each of three processes. Take a four-phase report on one frozen post-step
model, including its gradients and AdamW state, at the rehearsal shape.
Require identical reports and target at least 10% lower median elapsed
time per process. Report misses. This isolates traversal, without timing
training or callbacks. Repeat the matched updates with the new reader.

## Hardware follow-up after the first launch

The original reader (93a1df9c) took 14.58 ms extra with a 1.257 ratio.
The trial recorded 47 device readings with at least 19,990 MiB free.
Use the remaining two launches to measure the revised reader, first
every update and then every fifth timed update. In both cases sample
every warmup. The fifth-update schedule samples five times per order.
For that trial also compare total synchronized elapsed time with the
control over all 50 steps. Target at most 5% total overhead. Keep
the sampled comparisons separate. This is a pilot with one launch
per condition. Host variation can mask changes across launches.
