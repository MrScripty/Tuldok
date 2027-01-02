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
