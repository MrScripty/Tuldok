# B98 · Shorten verification after copying mixed-size outputs

## Protocol before changing the copy path

At 56d59783 an export with at least two CPUs overlaps copy and
verification of large files. Smaller files wait for the final walk
before any hashing. In the B42 plume study each evaluation has
48 small forecast or reference fields. Can checking these files
on the caller while large transfers are running shorten the wait
for a complete verified study?

Keep the one-CPU fallback and public interfaces. Read the destination
after the copy. Keep the final identity and tree check before publishing.
A late edit must fail even when size and modification time are unchanged.
Check worker cleanup, damaged inputs, missing replacements and publication
refusal. No unverified file, new background worker or source mutation.

Repeat [B87](b87-offline-handoff.md) on the three B42 pilot exports,
with the prior and proposed readers, serial Python, concurrent runs
and largest-file-first Python. Include selection, copy, verification
and publication. Use a warmup, then twenty balanced orders per study.
Reverse the methods and studies for the second pass. Also repeat
[B90](b90-transfer-recovery.md) with a changed and a missing fit on
temporary copies. Include the same inventory pin, two-run patch, prior
and proposed Tuldok, and the serial, parallel digest and concurrent
run Python controls. Use the same order design as B87. Clear process
digests before every timed copy. Verify inventories, trees and input
chains outside timing as well. Keep raw observations including warmups.

Use Python 3.12, a warm local ext4 filesystem, CPUs 4, 6, 8 and 10,
one numerical thread, 4 GiB without swap and CUDA hidden. Include
shared-host variation. Exclude interpreter start, fixture setup,
removal and the cost of writing clients. Measure current behavior
first. Require exact agreement, at least 10% less median elapsed time
on plume for one task in both orders and no regression over 10% on
either task on any study in either order to ship. Separately report
whether the candidate saves at least 10% over the fastest direct
control in both orders per task and project. Retain negative findings.
These are exported pilot studies and scripted local tasks. They cannot
establish full-scale recovery, GPU or human performance.

## Follow-up decision

Against the original B90 controls the proposed copy saved 19.56%
and 15.18% for plume recovery and 20.25% and 13.71% for images.
The decoder missed. For benchmark selection the file-level B87 control
was much closer to the candidate than the run-level control.

Before making any competitive claim, repeat recovery with stronger
Python competitors. Retain both Tuldok versions and the four-worker
per-run control. Add largest-file-first scheduling over the resolved
runs on three workers. Also give direct Python the proposed strategy
of copying and checking small files on the caller with three workers
for large files. Start shared data first for that comparison. Both
controls may assume trusted stable files and use the same Tuldok
file and tree hashes. Keep the previous inputs, damage, tasks, warmup,
twenty balanced rounds, two orders, hardware, limits and correctness
checks. Keep all times. Require 10% faster median recovery than the
fastest direct control on each pass of both experiments to describe
a competitive advantage on a pilot. The original adoption rule
still applies to the code change.
