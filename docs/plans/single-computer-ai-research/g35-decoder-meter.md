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
