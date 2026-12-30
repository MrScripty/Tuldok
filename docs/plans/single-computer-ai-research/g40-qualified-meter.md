# G40 · Measure the decoder memory logger after source qualification

## Protocol before training

The [previous observation](https://github.com/MrScripty/Tuldok/pull/593)
found active compute clients and launched no CUDA workload. Keep it
separate. The combined logger now has [eight CPU verification fits](https://github.com/MrScripty/Tuldok/pull/587).
Test a5f68985 with only the logger from 20cb7572 and the phase probe
from 0590cc98 overlaid, alongside their corresponding tests. Compare
all trainer and logger files with the previous phase experiment. Use
its checksum-verified packed data and configurations. Neither branch
is required to merge this measurement record.

Before hardware use, require the pilot, GPU guard, CUDA trial and
memory tests and fresh CPU rehearsals of both schedules. Require
identical memory reports and complete timed steps. Use PostgreSQL
16 in a private socket directory and new storage. Retain the dump
and verify the saved products in a second database.

On the 24 GB RTX 5090 Laptop GPU allow two managed BF16 trials with
the 50.76M decoder, measuring every fifth update first and every
update second. Limit each trainer to 30 seconds. Before each trial
require 20 seconds free of compute clients within two minutes, then
a five-second managed observation under the workstation lock. Require
8,192 MiB desktop reserve, 6,144 MiB compute cap and 128 MiB background
allowance. Inspect kernel events before and after. Stop the series
on any refusal, unaccounted compute client, missing telemetry, failed
check, driver warning or desktop instability. Never retry a stopped
trial. Hide CUDA for CPU runs. Use 5 GiB RAM with no swap per client.

Require exact state, traces and RNG after six warmups and 50 timed
pairs. Verify the four phase reports and GPU limits. Report paired
differences by order, host wall and calling thread CPU time, and
the ratio of medians. Flag periodic sampling above 5% extra total
time and continuous above 2 ms median paired overhead or 1.15 times
the bare median. Call a phase dominant only above 50% median host
wall share in each order. Keep each session separate. Do not attribute
a difference between sessions to one implementation change.

## Results on 30 December 2026

**Use periodic snapshots for this decoder.** Measuring every fifth
update passed the cost limit. Continuous measurement passed the ratio
test but exceeded the paired time limit on both devices.

| Device and schedule | Extra total time | Ratio of medians | Median paired ms | Sampled bare first, ms | Sampled monitored first, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reduced CPU, fifth | 1.295% | 1.0017 | 0.252 | 4.869 | 4.518 |
| Reduced CPU, every | 11.165% | 1.1180 | 4.575 | 4.939 | 3.780 |
| CUDA, fifth | 1.068% | 1.0034 | 0.626 | 2.059 | 2.027 |
| CUDA, every | 6.955% | 1.0581 | 3.172 | 2.663 | 4.109 |

The middle difference column includes all 50 timed pairs. Each
fifth-step run sampled ten pairs. The median difference over those
ten alone was 2.043 ms on CUDA. Each row represents one session
with repeated updates. The order difference in the continuous run
warrants further sessions on an integrated candidate.

| CUDA schedule | MLP ms | Logits ms | Backward ms | Update ms | Summary ms | Wall total ms | Thread CPU total ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fifth | 1.226 | 1.043 | 1.284 | 1.255 | 0.080 | 4.961 | 4.940 |
| Every | 1.348 | 1.150 | 1.614 | 1.485 | 0.097 | 5.395 | 5.386 |

These are medians over sampled steps. The totals use per-step sums.
No phase dominated. The largest median share across both orders and
schedules was 31.1%. Summary construction took under 2% by the same
measure. Profile work repeated across the four tensor inspections next.
Host and device execution can overlap. Subtracting the wall total
from the paired difference cannot isolate kernel time.

### Integrity and limits

All 96 CPU tests passed and both reduced 1,803,648-parameter CPU
reports matched G38 byte for byte. All four sessions passed the
trainer checks. Both CUDA reports used 50,759,680 parameters, with
no skipped tensors. We checked weights, gradients, AdamW, activations,
inputs and allocation bounds by phase. Both fits together reached
3,027,289,088 bytes of peak PyTorch allocations and 3,308 MiB of
sampled process memory. The monitor took 24 and 23 samples. Minimum
free memory was 19,998 MiB in both sessions. Neither recorded outside
compute or a guard stop. Kernel checks found no display, timeout,
Xid or fallen-device event. Neither run reached the late-exit wait or
descriptor handoff. That hardware path remains open.

PostgreSQL restore to a second database reproduced the four run
states and reports. Reading the original product store through the
restored projects matched all four cost files. The dump and private
inputs remain in the local decoder-qualified-2026-12-30 archive.
This exercise reused local files and paths.

### Repeat

[Raw pairs, phase times, guards and hashes](g40-sessions.json) are
readable offline with Python 3.12. Run the [checker](g40_check.py)
from the repository root.

```sh
python docs/plans/single-computer-ai-research/g40_check.py
```

For a new measurement, assemble the files specified at the top,
including examples/byte-decoder/probe_cost.py from 0590cc98 and
tuldok_log/memory.py from 20cb7572. Use the
[decoder procedure](../../../examples/byte-decoder/README.md#how-much-time-does-a-memory-snapshot-add)
with matching trainer hashes, CPU PyTorch 2.14.0 or CUDA PyTorch
2.10.0+cu128, BF16, seed 17, 16 layers and full causal attention.
The CPU rehearsal uses width 96, three heads, context 32, batch two
and one thread. CUDA uses width 512, eight heads, context 512,
batch eight and CPU affinity 16 and 18. Follow the admission and
stop rules above. No deployment speed guarantee follows from
these short timings.
