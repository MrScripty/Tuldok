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
