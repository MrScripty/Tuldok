# D15 · Verify the decoder's training schedule and evaluation inputs

## Reproduction and protocol

At 75b5fcd4 two synthetic one-step traces with the same negative
offsets passed paired training verification. The replay reader checked
scores and the packed training digest but ignored an altered panel
digest in a synthetic report. In the longer study a missing panel
fingerprint prevented an independent check of all reconstructed
validation bytes.

Keep the trainer, data definitions and evaluator unchanged. Verify
a decoder matrix against its recorded data dependency and identify
both held-out panels. Check every effective offset against the seed,
batch, context and packed size, including after continuation. Retain
the existing per-arm comparison and check every complete repeated
row. Changing both arms the same way must fail too. Expose enough
information to reproduce the offset sequence offline. Reject replay
claims that lack the new evidence.

Use CPython 3.12.3, PyTorch 2.14.0+cpu, NumPy 2.3.5, hidden CUDA,
CPUs 4, 6, 8, 10 and a 4 GiB limit without swap. Run the quick study
from a new project and a fresh clone with private PostgreSQL 16
databases and separate storage. Require identical original fields
on the first study, byte digests checked independently, disjoint
run IDs on replay and zero pending builds. Verify the original
and resumed quick controls and the recomputation variant. Test
shared offset errors, damaged products and altered ancestry. Require
exact offsets on the four archived L3 schedules by reconstructing
the saved hashes for both arms, without launching a GPU fit.
This verifies software and recorded observations. A dishonest
trainer can log offsets it never used.
