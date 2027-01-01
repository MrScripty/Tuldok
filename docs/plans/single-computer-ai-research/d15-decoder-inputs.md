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

## Results on 1 January 2027

The [verifier](../../../examples/byte-decoder/verify.py) at 13211fcc
reconstructs each effective offset, checks the links to the data and
named fit, and hashes the sampled pairs in training order. Both held-out
panels are scored from the bytes captured while checking the product
digest. The [guide](../../../examples/byte-decoder/README.md#check-which-data-reached-a-fit)
explains the new fields. Older reports need another verification of
their retained outputs to establish this stronger replay claim.

The original study and a fresh clone of study commit a601c118 used
the same 4,560,914 packed pairs. Each of four fits used 32 contexts
of 128 pairs over 16 updates. The [input records](d15-inputs.json)
match on both arms per seed and differ between seeds. The first
study reproduced every old report field. The second matched every
required measurement with 26 distinct combined run IDs.

The clone harness initially requested final evaluation alone.
Verification refused because validation was missing. Requesting
validation next reused all nine existing products including all four
fits, adding only four scores. Both plans then required zero builds.
The documented order is validation then final. We used a previously
fixed design on this replay. No decisions used the reserved scores.

Both private backups passed checkpoint verification, four saves each.
Restoring the first into a third database reproduced its report byte
for byte. In that copy we changed one byte at the midpoint of each
of train.bin, validation.npz and test.npz separately. All three checks
refused without a report and all advised rebuilding validation.
That message concealed the affected data dependency. Repair restored
the exact original response.

The [cross-check](d15_check.py) repacked actual inputs and targets
returned by the trainer's CPU iterator. It reproduced the new digests
on both studies. On the longer [L3](l3-results.json) settings, each
of the four seeds delivered 32,768 contexts of 512 pairs. The eight
saved offset and learning rate hashes matched, including epoch changes.
These long sampled hashes come from reconstructing the schedules.
The old GPU reports lack separate panel and sampled-pair digests.
This cannot retroactively establish their full input identity.

## Verification

The five suites passed 76 tests, including ordinary, recomputed and
interrupted training, comparisons to direct execution, corrupt input
refusals and an epoch boundary with an unused tail. In an isolated
CPU environment with private PostgreSQL and the repository and tests
on PYTHONPATH, run

```bash
python -m unittest test_tuldok_byte_decoder test_tuldok_decoder_audit \
  test_tuldok_decoder_sensitivity test_tuldok_decoder_benchmark test_decoder_restore_overlap
```

The private decoder-inputs-2027-01-01 archive contains primaryfit
and clonefit with their trusted backup folders and new.json reports,
the first old.json, restore and fault logs. Use the original verifier
from 75b5fcd4 for the first old.json. The same checks can use new
quick studies in that layout. The quick and L3 packed data digest
must agree. Verify each backup against its separately retained SHA-256
before using it.

```bash
export PYTHONPATH=.:examples/byte-decoder:examples/byte-decoder/code
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python docs/plans/single-computer-ai-research/d15_check.py "$archive/primaryfit" "$archive/clonefit"
```
