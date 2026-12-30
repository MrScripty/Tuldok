# B52 · How fast can a notebook revisit a difficult case?

## Before implementation

Use 53311038, three B38 studies and the separate S3 plume pilot.
A CPU profile of eight warmed calls to `v1.case_readings` decoded the
same 214,471-byte report six times per request, taking about 10 ms per
request to read the traces. Share decoding within one inspection.
Do not share decoded data between requests, trust file paths, pool
groups, suppress malformed traces or reuse a previous metric's verdict.
Test two producers, invalid JSON, changed products and checkout edits.

Measure the first five cases of every metric with their shared positions,
producer IDs and any first-row traces. Require exact matching against
the former API and Python using the B43 index and tree checks. Compare
both a prepared index and an index refreshed on each call. Reuse the
interpreter and the same file digest implementation on all paths.
Include connection setup where required and full answer extraction.
Report cold start separately. Require a median reduction of 10% on S3
against the previous version and 10% against the fastest control for a
competitive win. Report any slowdown on projects without traces.

Use one CPU, 5 GiB RAM, no swap, hidden CUDA and private PostgreSQL 16.
Use both API versions in independent persistent workers. One warmup
per method and 24 measured rounds per project covering all four-method
orders. Report times inside workers without IPC. Check all original
producer records at the end. Use identical checkout copies for all
methods including a refresh of Git stat metadata on the disposable image
copy. Earlier timings on unrefreshed copies need separate interpretation.

## Results on 30 December 2026

Each verified prediction file is decoded once on demand. Its rows live
inside one inspection. Each metric still checks its selected group,
step sequence and final score. Two metrics and a baseline previously
required four decodes. They now need two. The next request decodes both
files again. A malformed file gives the same error on every page.

| Median ms | Old API | New API | Python, prepared | Python, refreshed | New API change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Byte decoder | 18.448 | 18.814 | 0.499 | 4.809 | +2.0% |
| Character flow | 22.751 | 23.813 | 0.568 | 4.776 | +4.7% |
| Plume world | 23.835 | 23.667 | 0.716 | 13.672 | −0.7% |
| Plume with traces | 33.223 | 26.237 | 2.735 | 6.955 | −21.0% |

The S3 change cleared the internal target. It was faster in 21 of
24 rounds. Python still won all four comparisons. The first three
projects have no prediction files. Small differences there need a
repeat before attributing them to the change. CPU regression tests
ran concurrently on different cores. S3 is a second copy of the plume
project with a changed evaluator.

[All times in ms](b52-session.csv) include a separate first call
(round zero) in each new interpreter. The first calls include remaining
imports and the first full digest scan. They exclude interpreter launch
and preparing the input index. Their order was fixed. In particular the
original decoder's first call took 3.67 s versus 558 ms for the new one.
That single observation cannot establish a startup improvement.

All 400 answers matched. B38 rankings, producer IDs and overlaps agreed
with the [B49](b49-new-study.md) archive. Every S3 ranking and trace
agreed with the original [forecast inspection](https://github.com/MrScripty/Tuldok/pull/569).
In the same interpreter after warmup, each project refused an evaluator
edit and a same-length byte change in its results or prediction file
with the original modification time restored. Each repair restored
the original answer. Direct readers also refused product changes but
continued returning old results after source edits. They assume that
the current flags reflect the checkout.

There is a memory tradeoff. In one synthetic check with two 4,038,890
byte reports, 30,000 rows each and eight metrics, peak process RSS
increased from 68,240 to 84,220 KiB. Both series remained distinct.
The file limit bounds input bytes. Decoded Python objects can be much
larger, and both producers can be live at once. The probe includes
report generation and is not an upper bound.

### Why the image profile changed

The copied Git index carried stat metadata from another directory.
After one warmup the median time for Git to check tracked edits across
nine calls fell from 47.65 to 2.20 ms after `git update-index --refresh`
on the disposable copy. HEAD and the digest of all staged entries were
unchanged. Tuldok continues to use read-only Git checks. Record whether
a benchmark uses a newly copied index before interpreting its timings.

### Repeat

Restore [B38 and S3](https://github.com/MrScripty/Tuldok/pull/570)
separately. Use OLD at 53311038 and NEW at the revision containing this
note. For each project supply the absolute path to the project folder,
the appropriate home and database URL, and a new private output directory
name. Use CPython 3.12 and PostgreSQL 16 on Linux. Refresh only the
disposable image copy as described above.

```sh
export PYTHONPATH="$NEW" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 4 \
  timeout 100 python "$NEW/docs/plans/single-computer-ai-research/b52_replay.py" \
  "$OLD" "$NEW" "$PROJECT" "$OUT" > "$OUT.csv"
```

The runner emits one CSV line per request. Group by study and round
in emitted order to reproduce the table's source file. The private
diagnosis-session-2026-12-30 directory contains the answer audit, raw
measurements, profile, memory and fault checks. The case inspection,
reporting, recurring case and seed pair suites passed all 48 tests.
