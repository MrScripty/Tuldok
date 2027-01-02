# A84 · Refreshing a library across many projects

## Question before implementation

[A83](a83-library-start.md) lets the researcher start work before
discovery finishes. How soon can the new studies become available?
After Steering fork, a local refresh checked 125 repositories,
195 project snapshots and a 364-study Map. A profiled dry run at
db77199b took 16.9 s. Repository discovery accounted for 8.6 s and
reading project snapshots for 7.6 s, including 1,549 Git invocations.
A separate directory walk found 71 checkouts in the first 0.05 s,
then took 5.8 s to reach the 81st.

Test overlapping the walk with reading the repositories already
found. Allow one walker and at most 128 pending paths. Keep Git
reads serial, in the original order, from pinned commits. Use the
existing single Git query for locating a known commit when reading
branch tips. Preserve arbitrary nested repositories, linked worktrees,
hidden directory exclusions, branch aliases and all file and identity
checks. Stop scanning on failure and join before leaving the library
lock. Never publish partial observations. Keep the launcher, installed
library and research sources unchanged.

## Checks and measurement

Test overlap with a held walk, ordering, late walk failure, cancellation
with a full queue, a redirected checkout, a newly added branch, linked
worktrees and continued support for explicit revisions. Recheck existing
Map and Git document tests. Compare a fresh library and a library one
study behind, including the new steering branch. Use equal input
bytes and require identical output and receipts for both readers.

For time to refresh an up-to-date Map, include JSON loading and validation,
all repository discovery, branch history, definition checks and decisions
to update the file. Exclude Python startup and offline HTML generation.
Use a read-only research root and a private destination per invocation.
Require unchanged Map bytes, the same receipt and no change in the number
of projects. Include a warm-up per reader, then four pairs alternating
which reader starts each pair. Target at least 10% lower median elapsed
time against db77199b. Keep interruptions and report any slowdown. Use
Python 3.12 on Linux, CPUs 2, 4, 6 and 10, 4 GiB without swap, CUDA
hidden and no database. This is timing of local discovery on one shared
workstation. It does not measure training or a human task.

## Results on 1 January 2027

d16480d4 reduced median warm refresh time from 3.361 s to 2.830 s
(15.8%). Median CPU time, including Git, rose from 3.385 s to
3.613 s (6.7%). All 14 invocations read 125 repositories and
195 project snapshots. Within each pair the SHA-256 of the Map and
of the complete JSON receipt matched. This met the elapsed target.
After inspection the ordinary repository lookup already used one
query, so we left Git commands alone. Only directory discovery changed.

| Initial Map | First reader | Previous seconds | Candidate seconds | Final studies |
|---|---|---:|---:|---:|
| Current, warm-up | Previous | 11.361 | 3.902 | 364 |
| Current, pair 1 | Previous | 3.388 | 2.764 | 364 |
| Current, pair 2 | Candidate | 3.317 | 2.768 | 364 |
| Current, pair 3 | Previous | 3.334 | 2.891 | 364 |
| Current, pair 4 | Candidate | 3.678 | 3.190 | 364 |
| No Map | Previous | 3.685 | 3.022 | 175 |
| Before Steering fork | Candidate | 4.347 | 3.469 | 364 |

Only the four numbered pairs enter the medians. The large variation
between profiling, warm-up and repeated reads limits predictions
about first use. No cache flush was attempted. The [observations](a84-times.jsonl)
include wall nanoseconds, user plus system CPU seconds and both digests.
The empty scan discovers branch tips and combines aliases. It cannot
recreate the history of an accumulated Map. Both readers added one
study to the earlier snapshot. Neither changed the current file.

## Regression and replay

All 145 tests across refresh, saved graphs, inputs, backups, coverage,
snapshots and desktop discovery passed with private PostgreSQL 16 and
Xvfb. The library startup JavaScript test passed. The held lookup
failed on db77199b because no second checkout was found during a
Git read. The new scanner waits for its walker to exit on both
success and failure. A redirected or missing queued checkout fails
before Git reads it. A blocked operating system call can still delay
shutdown until the call returns.

The first isolated launcher copy lacked a root Python module. We then
tested the full application archive. Its HTML differed from the local
guide because the two installations used different templates. Each
matched an independent rendering of the same 364 records. Repeating
with the installed template matched both original files byte for byte.
All runs used private destinations. The installed application was
unchanged.

To repeat, use a trusted research directory, its existing JSON Map,
and two checkouts of Tuldok. Run the [driver](a84_refresh.py) from
the candidate checkout under each reader. Set READER to the absolute
path of that reader. Use a clean Python 3.12 process each time.

```sh
export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
PYTHONPATH="$READER" systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 2,4,6,10 python3 "$plan/a84_refresh.py" "$ROOT" "$MAP"
```

Omit the last argument for a new collection. For the previous library
use the archived snapshot from before Steering fork. The private
archive includes the original Map, logs and the exact run order.
