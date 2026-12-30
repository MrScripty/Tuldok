# B39 · Verify a private copy while the source check finishes

## Protocol before implementation

At 99241cfb, B16 overlaps the source digest with copying large
checkpoints. The staged copy gets a receipt before the independent
destination digest. The builder waits for the slower of the source
digest and copy, then waits for the full destination digest.

Test starting destination verification as soon as copying finishes.
Do not publish a receipt until both hashes match. Keep the receipts,
one pinned source, separate destination file, bounded memory, fallback
for a single CPU, validation at trainer restore and verification after
the command. Check same-size replacement during and after validation,
short copies, thread refusal, limited CPUs and read lock release.

Run the B16 warm-source comparison on the retained B36 decoder save
(step 24) and character flow (step 800), plus plume (step 600).
Use six alternating pairs per size, both implementations in fresh
workers on CPUs 6 and 8, one math thread, a 4 GiB memory ceiling and
CUDA hidden. Use fresh destinations on the same ext4 disk. Check
both full payloads, receipt and distinct files outside timing. Require
at least 10% lower median decoder staging time, at most 15% extra CPU
and less than 64 MiB worker peak RSS. Report both small controls
with the B16 5% slowdown limit. Repeat on one CPU to check fallback.
Keep all misses. These are component times on a shared workstation
with a separate decoder qualification on CPU 4. B33 starts at trainer
launch and excludes staging, so this cannot count as a win there.

## First trial and follow-up design

At c1321a89 the decoder took 0.511 s instead of 0.677 s on two
CPUs. The image change was within 2%. The small plume control missed
the limit, taking 1.366 ms instead of 1.052 ms. One-core image and
plume staging exceeded the limit by 25% and 32% respectively. The
one-core decoder took 1.7% longer. Keep these failures.

A staging call serializes the selected manifest four times even on
a 54 KB payload. Use one encoding and its digest for this call only.
Do not reuse information from one open file to validate another.
Retain independent file checks. Rerun the same paired design, reporting
all sizes and both affinities. For tiny states also measure 60 paired
copies within one process per affinity, alternating order and checking
both paths afterwards, to distinguish variability between interpreters
from small consistent differences. Do not use that check to override
a missed limit in fresh processes.
