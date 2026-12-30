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

## What changed with one manifest encoding?

[Raw observations for both implementations](b39-timing.json) include
all 144 fresh worker measurements and the additional 120 pairs in
a shared process. The following medians are from the second experiment
at d8d90098 against 99241cfb. The CPU column is the after/before ratio
of median process CPU seconds. Peak RSS covers both implementations.

| CPUs | State in bytes | Before, ms | After, ms | Wall change | CPU ratio | Peak KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 6,8 | Decoder 606,915,037 | 583.721 | 485.865 | −16.8% | 0.995 | 24,296 |
| 6,8 | Image 22,439,947 | 33.740 | 26.874 | −20.4% | 0.862 | 23,884 |
| 6,8 | Plume 54,037 | 0.873 | 1.139 | +30.5% | 1.304 | 22,024 |
| 8 | Decoder | 785.740 | 735.969 | −6.3% | 0.937 | 24,084 |
| 8 | Image | 31.900 | 27.222 | −14.7% | 0.853 | 24,036 |
| 8 | Plume | 1.172 | 0.823 | −29.8% | 0.703 | 22,028 |

The primary decoder measurement cleared all three limits. **The two
CPU plume control failed.** Its median rose by 0.266 ms. A second
procedure in one process per affinity alternated order for 60 pairs
with the two readers already imported and fresh destinations each
time. Median plume time fell from 0.440 to 0.393 ms on two CPUs and
from 0.615 to 0.563 ms on one. These measurements disagree on the
direction. Keep the worker failure and leave small-file performance
open. No speed claim extends to the trainer or whole restart.

### Repeat the worker measurements

Use trusted checkouts of the revisions above. In the later checkout
use Python 3.12.3, a scratch directory on the same disk, and the
three original run output directories. Run the following under the
two affinities separately. The pinned B16 worker reads both copies
and reopens the receipt outside the staging timer. Keep the worker
unchanged so its digest remains comparable with B16.

```python
from pathlib import Path
import json
import sys
from scripts.benchmark_staging import compare

before, scratch, decoder, image, plume = map(Path, sys.argv[1:])
for output, step in ((decoder, 24), (image, 800), (plume, 600)):
    print(json.dumps(compare(before, Path.cwd(), output, step, scratch)))
```

The retained restore-progress-2026-12-29 directory includes run.py
and small.py. The second script takes both checkout paths, the plume
output and scratch path in that order. Both scripts check distinct
files, matching identities and full payload digests. They do not
launch a trainer.
