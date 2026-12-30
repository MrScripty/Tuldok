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
