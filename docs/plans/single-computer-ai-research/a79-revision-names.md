# A79 · Keep branch names on a selected Map refresh

## Observed task

After the steering analysis we had a verified commit and one new
branch in a repository with 29 local heads. Opening the installed
launcher refreshed the entire collection on a copy. Its first scan
took about 100 seconds. A subsequent instrumented preview on
56a88a66 took 17.70 seconds, including 9.12 to discover repositories
and 8.12 to inspect the projects. The software, cache state and
output tasks differed. These times do not measure a speedup.

Starting with the same 354 entries, all nine command-line refreshes
found exactly one new revision and the correct Git parent. Median
elapsed times in three rotating orders were 7.07 seconds for all
122 repositories with branches, 3.38 for one checkout with branches,
and 1.07 for the known revision. The third route omitted its branch
name. Discovering that name required checking unrelated definitions.

## Checks fixed before implementation

Compare the existing checkout scan with an explicit request for the
same full revision and local names. Use exactly the same input Map
and checkout in both methods. Run six paired rounds in alternating
order on the retained CPU environment with four logical CPUs, single
math threads, 4 GiB and no swap. Time the CLI through publishing to
a private copy, excluding setup of the starting file. Require all
files to match the earlier full scan byte for byte. Seek a median
time reduction of at least 10% against the checkout scan. Record
all times. This is an incremental Map task for a known revision.
It cannot establish the cost of discovering new projects.

Keep branch metadata opt-in. Retain existing refusal of --branches
with --revision, the local head limit, privacy of unrequested names,
saved aliases, parent links, dirty edits and preview semantics.
Test that a concurrent move after reading refs cannot redirect the
selected definitions. A missing revision must leave the Map intact.
