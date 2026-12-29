# R13 · Which retained checkpoint still has its original bytes?

## Before changing the recovery reader

At 97a16740, run discovery checks manifests and sizes. A same-size
change can pass discovery and review until staging. One damaged
manifest can prevent listing every other step. Preserve ordinary
discovery and approval. Add an explicit local check for stopped
committed recipe runs. Verify at most the eight newest published
slots and at most 8 GiB of state per request. Account for failed
attempts in the budget. Show omitted slots and individual failures.
Do not deserialize, copy, run a trainer, select a fallback or suggest
an unchecked step. Retain exact identity and recheck during staging.

Use an isolated PostgreSQL instance on Linux. Test absent, busy,
foreign, incomplete, oversized and damaged states, retention during
writes, mixed good and bad steps and post-check tampering. Require
the local CLI and Python to agree about all checked slots and leave
the run inventory unchanged. No CLI or service default may add state
reads. Test continued attempts and preserve strict reader behavior.

Use the reference 50,563,072 parameter byte decoder with the same
48 CPU updates and one thread. Keep the last two checkpoints, save
every 16 steps, and stop the managed fit after step 34. Work only
on disposable files. Damage the step 32 payload without changing
size. Confirm that the old preview still offers it. Test a damaged
manifest separately. Require step 16 to verify in both situations.
Explicitly plan and approve that identity. Compare the full loss,
batch and update trace including all repeated work and every final
tensor against a direct uninterrupted control. Check the continuation
record and replan. Count measured state bytes and elapsed verification
time without claiming a general timing advantage. Bound each process
tree at 3 GiB, use hidden CUDA, 12 GB scratch and a 600 second limit
per training attempt. Keep the trainer changes and replay evidence.
