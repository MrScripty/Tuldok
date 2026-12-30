# G38 · Where does the time go during a decoder snapshot?

## Protocol before changing the trainer probe

The prior [cost trial](https://github.com/MrScripty/Tuldok/pull/585)
measured synchronized updates. It did not time individual calls.
Keep both paired paths and all training checks. On the sampled path
time the four calls to MemoryMeter.sample and the summary separately.
Measure host wall time and calling thread CPU time without inserting
device barriers. Preserve step IDs, warmup exclusion and execution
order. Check complete coverage and that summed intervals fit inside
the measured path. Do not subtract the sum from the paired difference
to estimate GPU costs. Host work can overlap kernels. Other effects
include synchronization, launch scheduling and interference.

Keep the original 50 timed pairs after six warmups. Alternate which
fit goes first and require exact state, gradient, moments, schedule,
trace and RNG agreement. Report median host time per phase, median
total observed host wall and thread CPU time, and both orders of
paired differences. Call one phase dominant only if its median share
of host snapshot wall time exceeds 50% in both orders. Report median
paired extra time and the ratio of medians against the unchanged 2 ms
and 1.15 flags for continuous sampling. For every fifth use 5% extra
total time. Report per session. These are repeated updates in one fit
pair. Do not treat them as independent runs.

First exercise both schedules with hidden CUDA, then run the
reduced CPU decoder against a temporary combination of the storage
reader at afa21301 and allocator reader at 1378b130 on 0a3c9c48.
Require the original CPU memory report and all relevant tests.
On the RTX 5090 Laptop GPU allow two separate managed trials with this
combination, every fifth then continuous, each limited to 30 seconds.
Use the original packed data, BF16 decoder and settings. Check kernel
messages before and after. Require 20 seconds free of compute clients
within two minutes before each, then a five-second managed observation,
the workstation lock, 8,192 MiB desktop reserve, 6,144 MiB compute cap
and 128 MiB background allowance. Stop on any refusal, missing data,
unexpected client, failure, driver warning or desktop instability.
No retries. Check the verified published result, allocator and tensor
counts for each phase. Keep failures visible. This test characterizes
the combined probe. It cannot isolate the effects of the two changes.
