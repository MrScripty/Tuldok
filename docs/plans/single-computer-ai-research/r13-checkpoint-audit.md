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

## Result on 29 December 2026

Run `tu run PROJECT RUN --verify-checkpoints` on the interrupted
attempt. See the [return values, limits and continuation commands](../../contracts/project-folder.md#continuing-training-from-a-checkpoint).
On the reference decoder, each published state was 606,915,037 bytes.
I flipped one bit halfway through step 32 in a disposable run. I then
temporarily replaced its manifest and repeated the check. The earlier
step 16 file remained untouched.

| State at step 32 | Ordinary discovery at 97a16740 | Explicit check at step 32 | Step 16 | Python seconds | CLI seconds |
| --- | --- | --- | --- | ---: | ---: |
| Intact | Listed both | Verified | Verified | 3.15 | 2.42 |
| Same size, one bit changed | Listed both | Invalid | Verified | 1.47 | 2.81 |
| Broken manifest too | Invalid, zero listed | Invalid | Verified | 0.71 | 1.95 |

The original planner accepted the damaged identity for review. Staging
would still reject a bad digest. The explicit check returned incomplete
and exit 1 for both damaged conditions. It offered a review pinned to
step 16. The run inventory stayed unchanged. CLI and Python agreed in
every condition. Times cover one call per cell on a shared host with
an uninterrupted control running concurrently. CLI includes process
startup and run details. The first two checks each hashed 1,213,830,074
state bytes. The last skipped the bad manifest's payload.

### End-to-end recovery

I restored the original manifest, left the payload damage in place
and explicitly approved the verified step 16. The interrupted process
had finished update 34. The trainer confirmed restoration, repeated
18 updates, then made new progress at step 35. From staging, the first
repeated update appeared after 19.77 seconds and the first new update
after 75.87 seconds. Staging took 2.45 seconds and trainer restoration
took 1.70 seconds. The next plan scheduled zero work.

The direct control used the identical packed training input, settings
and trainer with `--bare`. All sample offsets, losses, gradient norms
and learning rates matched it exactly for updates 1–34 of the failed
attempt and 17–48 of the continuation. All 132 final tensors were
finite and exactly equal across 50,563,072 parameters. Rechecking the
relocated archives identified the original damaged step 32, the intact
step 16 and the new intact step 32 under its own producer.

### Reproduction and boundaries

The private checkpoint-audit-2026-12-29 collection retains the Git
bundle at 1eabd2ed, records, traces, final weights and `compare.py`.
Run `python compare.py` there to check the evidence independently of
PostgreSQL. The separate full archive includes the corrupt fixture,
packed data and both source revisions. Keep the state files private.

Python 3.12.3, CPU PyTorch 2.14.0, NumPy 2.3.5 and SafeTensors 0.8.0
ran under Linux with PostgreSQL 16. The decoder kept the reference
architecture and schedule. I changed the checkpoint interval, retention,
disk budget and deliberate exit for this test. It used CPU only.
No GPU, human timing or throughput advantage was tested.

The regression suites ran 100 tests. Two needed the private 8 MiB
filesystem described in [R8](plan.md#r8-recovery-from-operating-system-resource-failures).
Both passed separately there. After exposing the feature in Python
capabilities, 27 focused tests passed at 129b02ca including the saved
review, earlier-attempt guidance and Python contract. The disclosure
of unchecked slots matters. Larger states, absent history or changed
training inputs can still prevent continuation.
