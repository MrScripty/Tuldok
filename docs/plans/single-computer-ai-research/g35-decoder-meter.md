# G35 · Decoder memory sampling on integrated main

## Before hardware admission

Test d890c694 with the [G34 protocol](g34-decoder-sampling.md#protocol-before-admission)
and the same packed corpus. Keep the earlier refusal separate. The
decoder trainer and checkpoint helper changed since that rehearsal.
Use the current main sources throughout. Verify the G34 archive, run
the CPU decoder, memory, CUDA trial and guard suites, simulate delayed
exit and require the managed CPU rehearsal to reproduce the G34
memory report exactly.

On the RTX 5090 Laptop GPU, require the workstation lock, 20 seconds
free of compute clients within two minutes, then a five-second managed
observation for each trial. Use an 8,192 MiB desktop reserve, 6,144 MiB
compute cap and 128 MiB background allowance. Inspect kernel messages
before and after each trial. Stop on a refusal, missing telemetry,
failed checks, driver trouble or desktop instability. No retries.

Use four separate 30-second limits in fifth, every, every, fifth order.
For each session require exact state agreement, all four measured
phases and a verified published result. After six warmup pairs take
50 alternating pairs, bare first on odd rows. Report per-order results.
Flag either fifth-step session above 5% extra total time. Flag either
continuous session above 2 ms median paired cost or 1.15 times the bare
median. Record which supervisor exit path was exercised.

## Results on 30 December 2026

**The series stopped early.** Every-fifth sampling met the cost target
in one session. Continuous sampling exceeded both flags. The monitor
stopped session three after detecting 169,648,128 bytes of unattributed
compute. No result was published. The fourth trial did not run. The
guard recorded the allocation size without identifying its owner.
Kernel checks found no NVIDIA display, Xid or fallen-device errors.

[Recorded sessions](g35-sessions.json) include raw pairs in nanoseconds,
admission, GPU guard reports and all available memory snapshots. These
are repeated updates on two fits within a session. Only one usable
session exists per schedule. The difference in bare times alone argues
against comparing absolute speeds across sessions.

| Timed measurement | Every fifth | Every update |
| --- | ---: | ---: |
| Median bare update, ms | 56.684 | 89.810 |
| Median monitored update, ms | 57.423 | 110.812 |
| Ratio of medians | 1.013 | 1.234 |
| Extra total time | 1.30% | 15.92% |
| Median within-pair difference, ms | 0.233 | 12.682 |
| Bare first, median difference, ms | 0.565 | 14.698 |
| Monitored first, median difference, ms | −0.357 | 10.666 |
| Sampled updates only, median difference, ms | 7.728 | 12.682 |
| Supervisor elapsed time, seconds | 13.916 | 30.147 |

Ten of the 50 timed pairs included snapshots in the first session.
Among those ten the median difference was 8.506 ms with bare first
and 7.283 ms in the other order. For the remaining 40 it was −0.738 ms.
The supervisor includes command startup and cleanup in elapsed time.
The second recorded success alone cannot establish when the leader
exited relative to the limit. No session invoked the delayed exit wait
or a descriptor handoff. The NVIDIA handoff path remains unverified.

### Correctness and recovery

The 92 CPU tests passed. The late-exit simulation waited 262 ms and
completed without a handoff. The managed CPU report matched G34 byte
for byte. Both completed CUDA trials passed the paired trace, state
and RNG checks in [probe_cost.py](../../../examples/byte-decoder/probe_cost.py).
The two final four-phase memory reports agreed. For 50,759,680
parameters, weights occupied 203,038,720 bytes and the two AdamW
moments 406,077,440 bytes. CPU step counters occupied 528 bytes.
Gradients occupied 203,038,720 bytes after backward and update.
The selected BF16 expansion held 16,777,216 bytes and the logits
2,113,536 bytes. Two packed input arrays held 65,536 bytes.

The allocator peaked at 3,027,289,088 bytes across both fits. Peak
observed process compute was 3,308 MiB and the lowest sampled free
memory across all three attempts was 19,810 MiB. Sampling can miss
short peaks. Restore into a separate PostgreSQL database recovered
the CPU report, both GPU reports and products, and the refusal with
no output. Private inputs, logs, database dumps and verified product
copies are in the decoder-meter-2026-12-30 archive.

### Repeat

Use [the decoder pilot instructions](../../../examples/byte-decoder/README.md#how-much-time-does-a-memory-snapshot-add)
at d890c694 with PyTorch 2.10.0+cu128 on Linux, Python 3.12 and
PostgreSQL 16. The study used the G31 packed corpus, seed 17, width
512, 16 blocks, eight heads, batch eight and context 512. Apply the
admission checks above for each trial. Read the two columns of
`cost.paired_ns` as bare and monitored regardless of order. Compute
the relative total change as the sum of the second column divided
by the sum of the first, minus one. Split odd and even one-based rows
before taking the medians of paired differences. Keep failed sessions
out of these ratios. Investigate snapshot cost before trying continuous
monitoring in a longer run.
