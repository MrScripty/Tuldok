# G33 · Measure the revised memory reader during decoder training

## Decision before hardware

The [first probe comparison](https://github.com/MrScripty/Tuldok/pull/552)
lost the second GPU outcome after a clean trainer exit. Preserve that
failure. The [supervisor change](https://github.com/MrScripty/Tuldok/pull/553)
passed the Linux CPU reproductions. Check the two changes together
in fresh storage. Use the G31 packed corpus and the same seed, settings
and paired measurement program at f2b64d54. Export the merge tree of
f4daed12 and 8fb0c03e, then apply the diff from the merge base of
f4daed12 and f2b64d54 to f2b64d54. No changes to the trainer or driver.

Verify all archived checksums, source equality, CPU meter, guard and
pilot tests, a managed CPU run and a simulated late exit first.
Count calls to the wait and descriptor handoff in the local supervisor
without recording process IDs. A successful run with no handoff cannot
validate that path on NVIDIA hardware. Verify actual publication and
all four measured phases independently, including storage byte counts.
A missing measurement or product invalidates that run.

Use up to four sequential supervised GPU trials of 30 seconds each
on the same RTX 5090 Laptop GPU. Use the workstation slot, a private
home, 8,192 MiB desktop reserve, 6,144 MiB job limit and 128 MiB
background limit. Require 20 seconds with no other compute and then
five seconds of managed observation before launch. Check the kernel
log around each attempt. Stop on admission refusal, guard failure,
driver error, loss of telemetry or desktop instability.

Sample every fifth, every update, every update, then every fifth.
Require agreement of training and optimizer states within each launch.
Take six warmup pairs followed by 50 timed pairs. Bare goes first on
odd rows. Compare the sum of monitored times to the sum of bare times.
Require no more than 5% extra time in each fifth-step session. Flag
continuous sampling above 2 ms median paired extra time or 1.15 times
the bare median. Report each order and each session, including misses.
Check the sample steps separately within the fifth-step schedule.
These repeated steps are dependent. Do not treat the two sessions
as a precise estimate of future costs.
