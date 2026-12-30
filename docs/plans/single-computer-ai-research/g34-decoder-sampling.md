# G34 · Check decoder sampling and supervised exit on the workstation

## Protocol before admission

Keep the G31 ownership stop and G33 admission refusal as separate
observations. Use the same [paired trainer](https://github.com/MrScripty/Tuldok/pull/552),
[exit confirmation](https://github.com/MrScripty/Tuldok/pull/553)
and [G33 protocol](https://github.com/MrScripty/Tuldok/pull/554).
Combine the main revision 14103ab8 with 8fb0c03e using git merge-tree.
Export that tree and apply the diffs from their merge bases with main
to f2b64d54 then 15393511. Check all G31 and G33 archive checksums
and compare all Python trainer and logger sources with this tree.

Run the CPU suites, repeat the late-exit simulation and compare a
fresh managed CPU trial's memory report with G33. Use one private
PostgreSQL 16 cluster and one workstation slot. Before each hardware
attempt require 20 seconds without compute clients within two minutes
and a five-second managed observation. Keep 8,192 MiB free for the
desktop, cap the job at 6,144 MiB and keep the existing 128 MiB
background allowance. Stop the series on a refusal, lost reading,
failed checks, driver trouble or desktop instability. Require clear
kernel checks before and after each trial. No retries.

On the RTX 5090 Laptop GPU allow up to four sequential supervised
30-second trials in fifth, every, every, fifth order. Within each
trial use two identical BF16 decoder fits, six warmup pairs then
50 timed pairs with the bare fit first on odd rows. Require identical
updates, gradients, optimizer, scheduler and random streams and check
byte counts at all four phases. Verify the published outputs. Flag
over 5% extra total time on either fifth-step session. For continuous
sampling flag median paired extra cost above 2 ms or a ratio of
medians above 1.15. Report both orders and each session separately.
Record late-exit waits and handoffs. Do not infer a shutdown race
was exercised from a successful launch alone.

## Admission information to check

An initial read-only inventory reported 875 MiB free of 24,463 MiB.
Two clients accounted for 22,413 MiB in a separate reading. With
8,192 MiB reserved and 6,144 MiB as the job limit, at least 14,336 MiB
must be free. A client refusal can occur before the reserve check.
A researcher has to calculate the simultaneous shortfall by hand.

Use CPU fixtures to return the memory calculation alongside the actual
decision. Require a 13,461 MiB shortfall for the free-memory example.
Show the largest whole-MiB job budget covered by the minimum free memory
after reserve, independent of client admission. Distinguish a policy
larger than the entire device from a temporary shortage. Cover an exact
fit, one byte short, no job limit, a busy slot and failed telemetry.
Use the full observation minimum including a failed admission. No
extra probe, threshold change, automatic retries or alternate device.
Check that the additional fields agree in Python and CLI JSON.

## Results on December 30, 2026

The CPU preparation verified all 180 G31 and 139 G33 checksums and
all Python source comparisons. The 89 integrated CPU checks passed.
The managed rehearsal reproduced the archived final memory report
byte for byte. The simulated late exit took 272 ms in the wait call.
It needed no descriptor handoff.

The first two-minute quiet check expired. Each of 79 readings
reported at least one active compute client, with 2,733–20,869 MiB
combined across clients. No managed hardware observation or CUDA
trial began. The timing thresholds, real device memory breakdown
and exit confirmation on GPU remain untested in this series. Do not
merge this result with the earlier ownership or admission failures.

### Admission calculation

Before the change three status tests failed on the absent
`memory_check`. The revised CLI and Python report the 13,461 MiB
shortfall and preserve the synthetic background refusal. A separate
comparison against 14103ab8 covered 156 synthetic boundary cases
and 79 client totals from the quiet check. The latter used one
simulated client and the original 875 MiB free as a fixed input.
The quiet check did not measure free VRAM over time.

Each of 235 checks used a single simulated reading. Excluding the
added object, responses matched the original exactly. There were
127 background, 45 capacity and 36 reserve refusals and 27 passes.
All independent calculations agreed. A lost probe or a busy slot
omits the budget even after an earlier successful reading. The
71 guard and CUDA trial tests passed without CUDA. Use a disposable
PostgreSQL 16 database and Python 3.12 with CPU PyTorch.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
unset TULDOK_GPU_RESERVE_MIB TULDOK_GPU_LIMIT_MIB TULDOK_GPU_BACKGROUND_MIB
python -m unittest -v test_tuldok_project_gpu_guard test_tuldok_project_cuda_trial
```

The private decoder-sampling-2026-12-30 archive retains the study
inputs, CPU run, simulated checks, aggregate readings and logs.
