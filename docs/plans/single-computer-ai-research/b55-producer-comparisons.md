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
