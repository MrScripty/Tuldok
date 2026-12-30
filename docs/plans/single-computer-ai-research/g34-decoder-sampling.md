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
