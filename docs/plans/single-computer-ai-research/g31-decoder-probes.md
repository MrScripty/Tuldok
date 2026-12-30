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
