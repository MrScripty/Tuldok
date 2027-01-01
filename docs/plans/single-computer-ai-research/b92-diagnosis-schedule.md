# B92 · How quickly can a researcher identify damaged fits and affected scores?

## Protocol before implementation

Repeat [B71](b71-diagnose-exports.md) at b2ddf2f0. A batch shares
a read-ahead over up to 16 trees. The verification walk waits until
all speculative reads complete. Measure letting the caller verify
other runs while workers read large files. Keep the final walk,
identity checks, detection of changed membership and metadata, and
the distinction between a damaged fit and a result with missing
inputs. Do not change the report format or make any repair. Cap
queued work and avoid nested pools. Check unavailable workers,
single CPU, different file sizes, a late mutation, missing files,
malformed and cyclic history, exact answers and cleanup on failure.

Use the three B42 archives and the retained 896-run Steering lookahead
export. Work on disposable copies. In each remove the second fit and
change one byte of the first. Include the original B71 separate
and shared direct controls, the prior API and the candidate. Time
from discovery through encoding the same sorted report. Check all
four methods including a warmup in each project and all 24 orders,
then repeat reversing projects and orders. Compare the first and
last six permutations on steering if a full pass exceeds 15 minutes.
Use warm filesystem caches, clear process file digests each call,
and exclude setup and interpreter startup. Keep the shared-host
timings and report misses. Check each reference dataset separately
for downstream damage and require exact recovery after repair.
Compare one CPU separately, with one warmup and six alternating
pairs against main. Use CPUs 4, 6, 8, 10 on Linux, Python 3.12,
hidden CUDA, 4 GiB RAM and no swap.

A speed win requires at least 10% less median time in both passes.
Apply this independently against main and the fastest direct control
per project. Require complete agreement, a win over main on at least
one project and no slowdown above 10% on any for shipping. If the
change misses, keep the prototype and evidence separately. These are
small reference exports and a larger real archive. Do not infer
human time or final reference-scale acceptance.
