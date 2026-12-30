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

## CPU results on 30 December 2026

The [paired probe](../../../examples/byte-decoder/probe_cost.py) at
6a8b2ae2 includes host timings for each sampled step. On the 1,803,648
parameter CPU rehearsal both schedules reproduced the earlier memory
report for all four phases. All 56 updates per pair agreed, including
training state and random draws. Each schedule ran once. Host CPU
tests shared the workstation.

Median milliseconds across sampled updates. The total is the median
of within-step sums. It need not equal the sum of the columns.

| Schedule | MLP | Logits | Backward | Update | Summary | Wall total | Thread CPU total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Fifth](g38-rehearsalfifth.json) | 1.373 | 1.172 | 1.549 | 1.481 | 0.067 | 5.743 | 5.731 |
| [Continuous](g38-rehearsalevery.json) | 1.177 | 1.065 | 1.335 | 1.359 | 0.060 | 5.006 | 4.994 |

No phase dominated. Across both schedules and both orders the largest
median share was 27.7%. Summary construction was about 1.2%. Most of
the elapsed observation time was spent on the calling thread.
Optimizing only the summary would leave almost all of this cost in
place. The four calls each walk the model, gradient and optimizer
storages to account for changes between phases.

| Schedule | Extra total time | Ratio of medians | All pairs, ms | Sampled, ms | Sampled bare first, ms | Sampled monitored first, ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fifth | 1.79% | 1.010 | 0.706 | 6.011 | 6.713 | 5.306 |
| Continuous | 9.62% | 1.103 | 4.451 | 4.451 | 4.529 | 3.992 |

The last four columns are median paired differences. The periodic
schedule cleared the 5% total threshold on CPU. The continuous schedule
cleared the ratio flag and missed the 2 ms flag. The timer is inside
the monitored path. Do not apply these magnitudes to other configurations.

## Workstation observation

**Neither GPU trial launched.** The two-minute quiet-window check
observed compute activity in all 79 readings. The device reported
one to eight clients with combined allocations from 636 to 3,682 MiB.
The [observations and CPU reports](g38-sessions.json) omit client
identities. The initial inventory showed 20,592 MiB free. The
simultaneous free-memory requirement was 14,336 MiB. Free space
alone could not establish uncontended timing. The check ended before
managed admission. No later trial or retry ran. The before and after
kernel checks found no NVIDIA display, Xid or fallen-device errors.
The revised CUDA overhead remains unmeasured.

## Reproduction

Use the [decoder cost instructions](../../../examples/byte-decoder/README.md#how-much-time-does-a-memory-snapshot-add)
at 6a8b2ae2 and the combined logger. Create the logger source from
the tree printed by `git merge-tree --write-tree 1378b130 afa21301`
and copy its tuldok_log directory beside the probe. The study used
Python 3.12.3, PostgreSQL 16, torch 2.14.0+cpu on the reduced
[G31 CPU configuration](g31-decoder-probes.md#reproduce) and separate
managed trials with 5 GiB RAM, no swap and CPU affinity 16 and 18.
Use the CPU interpreter, device cpu and one thread for that check.
The full reference configuration uses torch 2.10.0+cu128, context
512, width 512, 16 layers, eight heads and batch eight.

Recalculate the two CPU tables from this checkout with

```sh
plan=docs/plans/single-computer-ai-research
python "$plan/g38_summary.py" "$plan"/g38-rehearsal*.json
```

The private decoder-phase-cost-2026-12-30 archive holds inputs,
managed outputs, the database backup, admission logs and the analysis.
The changed probe and related guard and CUDA trial suites passed 79
CPU tests. A separate integration rehearsal on eea165bc with 14
branch tips passed 251 changed-module tests and 28 agent tests.
The integrated source and browser receipts are retained separately
in integration-579-591-2026-12-30. These runs share tests.
