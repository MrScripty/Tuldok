# B55 · Compare producer commits against one checkout revision

## Decision before implementation

At d890c694 a shared WorkTree records the commit at its first read,
but later producer comparisons still ask Git to resolve HEAD again.
Exercise a commit between two comparisons. Require both comparisons
to use the recorded revision and any previously observed tracked edits.
Require a new inspection to notice the new commit. Keep separate errors
for missing producers. Check a code subdirectory, identical trees,
deletions and renames, nonstandard filenames, changed working files,
missing or malformed Git output and mixed revision sets.

Compare the original and changed readers on disposable copies of all
three [B38 studies](b38-evaluator-cost.md). Check the first five cases
of each validation metric, exact producer IDs, overlaps and prediction
traces as in [B52](b52-session.md). Require identical full Tuldok responses
and answers matching the two direct Python controls. Use the prepared
and rebuilt indexes with the same file checks. Report results with
checkout edits separately.

Use CPython 3.12, private PostgreSQL 16, CUDA hidden, one client CPU,
5 GiB client memory and no swap. Exclude worker launch and transport.
After one warmup use all 24 method orders. Repeat with study order
reversed. Require one Git comparison process for all older producers
in a healthy checkout. Target 10% less median time for repeated
multi-revision comparisons. Flag API slowdowns above 10%. A competitive
speed win requires 10% less time on the full API task than the faster
direct control. No human timing claims.

## Results on 30 December 2026

A commit that restored train.py between comparisons hid a change from
the second comparison at d890c694. The new reader compares all producers
against the commit first observed. A fresh read sees the restoration.
Tracked edits are read separately. The reader holds no lock on the files.

For 11 revisions, each read went from 22 Git calls to three. One locates
the checkout, one checks edits and one compares the older revisions.
All 144 timed pairs favored batching. An ordinary case request compared
just one older producer and went from four calls to three.

Median milliseconds after warmup on B38, with study order reversed
in the second series. Each arrow compares the original and updated
Tuldok. The Python columns refer to the case request only.

| Study | Order | 11 revisions | Case request | Prepared Python | Rebuilt Python |
| --- | --- | ---: | ---: | ---: | ---: |
| Decoder | Forward | 58.70 → 8.48 | 47.66 → 39.96 | 0.81 | 10.55 |
| Image | Forward | 56.20 → 8.18 | 52.93 → 46.75 | 0.89 | 11.10 |
| Plume | Forward | 54.25 → 7.96 | 47.93 → 46.56 | 1.14 | 10.35 |
| Decoder | Reverse | 49.73 → 7.17 | 19.38 → 16.98 | 0.52 | 5.57 |
| Image | Reverse | 52.69 → 7.65 | 24.23 → 21.17 | 0.63 | 5.50 |
| Plume | Reverse | 53.96 → 7.75 | 23.96 → 21.64 | 0.80 | 5.74 |

The history target passed. Case medians improved 2.9–16.2% within
series. Both direct controls were faster throughout on medians.
Other tests shared the host and absolute times varied widely across
series. These repeated reads do not measure independent studies or
the time a researcher needs to locate the right result.

Including warmups, all 600 case answers and 300 history reads agreed
within each task and project. A separate audit compared the complete
Tuldok responses for each project in both series. Editing the evaluator,
trainer or data source separately caused Tuldok to withhold the affected
results in all nine checks. Both direct controls returned the old answers.
Changing a byte in each results file while preserving length and mtime
was detected by all three readers. Each repair restored the answer.

## Repeat

Follow [B52](b52-session.md#repeat) for the three B38 copies. Use OLD
at d890c694 and NEW at this change. Run b52_replay.py for the case
request and [b55_replay.py](b55_replay.py) with the same arguments
and a separate new output directory for history. Allow 120 seconds
per invocation. Run each script in decoder, image, plume order and
then in reverse. Capture standard output as CSV. In the
[combined readings](b55-timing.csv), round zero is warmup. The order
letters o, n, p and r mean original, new, prepared and rebuilt. The
two history methods alternate which runs first.

The snapshot, build and assessment suite with the missing revision
check passed 158 tests. The case, reporting, seed, continuation and
planning suites passed 130 with two skips, including the repeated
missing revision check. A combined preview with PRs #577 and #578
passed 109 case, snapshot and build checks. Independently, all 288
comparisons with individual Git diffs agreed across repository roots
and subdirectories in SHA-1 and SHA-256 fixtures including merges,
empty commits, executable bits, symlinks and non-UTF-8 paths.
