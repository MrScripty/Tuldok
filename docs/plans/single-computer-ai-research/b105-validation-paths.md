# B105 · Reading another case from the same historical experiment

## Decision before implementation

On db77199b a second saved matrix question still launches Git five
times on each [B42](b42-saved-inputs.md) validation panel. A project
using a separate settings file can require seven calls. The reader
has to find the repository, confirm the exact commit, read the
design and then learn which templates supply the experiment.

Test remembering a bounded set of template and settings paths for
subsequent reads in the same process. Scope them to the repository,
project prefix, revision and design path. Keep the first read
unchanged. On a repeat, read the committed design, manifest and
definitions in one batch if possible. Check regular file modes,
path identities, sizes, blob contents, project ID, historical
expansion, recipe assignments and every requested input and result
tree again. Never retain scores, settings values, document bodies,
trust decisions or a live Git process. No reads of current edits,
new dependencies, public options or durable cache.

Require exact results and no increase in Git calls for the first
read. Aim for three calls on repeats for each B42 panel. Cover
inline and external settings, damaged and missing objects, redirected
paths, different designs at one commit, eviction, simultaneous reads
and changed inputs. Test the historical recipe format and current
Map format. Cap remembered entries at 64 and keep existing Git
request limits. Keep the optimization only with fewer Git calls
on all three and exact results in both orders.

## Timing

Use the same question and controls as [B95](b95-design-lookup.md)
and measure an additional first read with no remembered paths.
Keep the filesystem warm. Clear both file digest caches for each
timed answer. Compare previous Tuldok, first and repeated candidate
reads, and direct Python with discovery and with supplied settings.
All methods verify saved tree contents. The direct readers assume
the archive layout and omit the full design reconstruction.
Include the encoded answer. Run a warm-up and 20 balanced orders
in both directions on CPUs 2, 4, 6 and 10, Python 3.12, 4 GiB
without swap, one math thread, CUDA hidden and no database.
Require identical full Tuldok results, run and fit IDs, per-seed
changes, direction, mean change, number of losses and top five
cases against direct reading. Report a competitive speed win only
for median elapsed time 10% below both Python controls and the
earlier reader on both passes per project. Report slowdowns over
10%. This measures scripted calls on small retained studies.

## Results on 1 January 2027

All six passes matched the full prior Tuldok reports. The 600 timed
answers and 30 warmups matched the common answer including its B95
digest. On every study the first call still launched Git five times
and the repeat launched it three times. A separate settings file
in the regression project took seven calls then three.

Median milliseconds per answer, with the second pass in reverse order

| Study | Pass | db77199b | First | Repeat | Python | Prepared Python |
|---|---|---:|---:|---:|---:|---:|
| Byte decoder | 1 | 21.750 | 20.483 | 18.281 | 11.991 | 10.303 |
| Byte decoder | 2 | 20.651 | 20.371 | 17.781 | 11.821 | 10.168 |
| Character flow | 1 | 36.559 | 37.213 | 34.288 | 27.777 | 26.345 |
| Character flow | 2 | 37.382 | 38.735 | 35.438 | 28.177 | 26.827 |
| Plume | 1 | 55.958 | 56.642 | 55.484 | 47.815 | 44.878 |
| Plume | 2 | 61.148 | 61.353 | 57.230 | 52.740 | 48.364 |

Keep the change for fewer Git launches with identical reports.
The decoder gained 13.9–15.9% on repeat reads against Tuldok.
The other improvements ranged from 0.8% to 6.4%. First reads
ranged from 5.8% faster to 3.6% slower. Both direct readers
remained faster throughout. Against the prepared reader repeats
took 18.3–77.4% longer. No study cleared the competitive target.
These timings exclude process startup and do not establish an
advantage for separate CLI invocations or end-to-end research.

## Verification and replay

All 455 tests across the matrix, snapshot, saved evidence, Map and
comparison modules passed in four isolated processes on PostgreSQL 16.

Four threads returned 48 identical reports against serial references
across the three projects. On private copies, changing one byte
in an evaluation, fit or dataset after a successful read caused
all nine requests to fail. Restoring the original files restored
each answer. All 865 entries in the original archive verified.
The tests cover 65 paths at one commit, reuse after eviction,
symlink modes, changed Git contents and newer working files.

A local merge with the proposed changes in PRs 767 and 768 passed
three focused tests and repeated the three B42 comparisons including
the individual decoder loss hidden by the mean. Those changes are
excluded from the timings.

Prepare the trusted archive and clones as in [B93](b93-comparison-guide.md#recheck).
Set prior to a second checkout at db77199b, archive to the B42 directory
and clones to the folder of cloned studies. Run the [driver](b105_replay.py)
from this checkout with Python 3.12 on Linux.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 2,4,6,10 python3 "$plan/b105_replay.py" \
  "$prior" "$archive" "$clones" > new-times.jsonl
```

For each method in the [raw observations](b105-times.jsonl) skip
the first nanosecond value in each array and take the median of
the following 20. The driver clears path hints before each first
read. The initial untimed comparison primes repeats in either order.
