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

## Observation and follow-up before changing admission diagnostics

On December 30 the CPU rehearsal passed all 68 tests. The CPU
fifth-step trial's final memory report matched G31 byte for byte.
One gated Linux child exited successfully. With one simulated GPU
row the supervisor waited 387 ms and did not retain a descriptor.

The read-only hardware check saw no compute clients for 20 seconds.
After four successful admission checks the fifth reading stopped the
observation at 2.005 seconds. The status was external with 169,648,128
aggregate client bytes, 24,250,023,936 free bytes and 3% utilization.
The version under test did not store which check failed within
external. No trainer launched. Stop the GPU series here. Both the GPU
cost and actual exercise of delayed exit remain open.

The monitor already records the triggering allocation and reason for
a supervised run. Admission discards both. Keep those two fields on
an external refusal for one-shot checks and observations. Preserve
aggregate samples, status codes, deadlines, privacy and the admission
decision. Explain why a new client cannot join a running observation
even below the background allowance. Verify through the stand-in
probe, text and JSON CLI and local Python. Recreate the five-reading
pattern with a simulated arrival and the same final byte total, then
distinguish a replacement, an unreadable process and disabled sharing.
Do not infer an identity or specific cause for the historical refusal.
