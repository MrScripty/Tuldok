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

## Results

On b6b40407 the opt-in command indexed one revision instead of 29.
Each of the 12 publications matched the original full scan's
6,071,894 bytes. The requested branch was study/steering-cross at
2ec8dd60. All 354 previous entries were unchanged. This comparison
starts before adding the curated title, backup and follow-up link.
The [six paired rounds](a79-times.jsonl) favored the selected route
every time. The median fell from 2.149 to 1.031 seconds, a 52.0%
reduction. A further preview of that output had zero changes.

Reproduce on a trusted checkout with one known new branch and an
existing Map. Use Python 3.12 with the code on the import path. The
second input is a saved full refresh of the first, before curation.

```sh
python docs/plans/single-computer-ai-research/a79_refresh.py \
  "$ORIGINAL_MAP" "$FULL_REFRESH" "$CHECKOUT" "$COMMIT"
```

The original CLI refused the flag. The new CLI and library passed
63 Map tests, including branch movement during refresh, alias
retention, ignoring tags and remotes, rejecting excess heads and
checking a revision despite a broken unrelated tip. The new option
still enumerates local branch names. It avoids opening unrelated
definitions and does not change desktop startup. The next question
is how to open an existing library promptly while keeping discovery
of newly committed studies reliable.

On the CLI output before curation, searching for the branch name
found the new revision. At 390 and 1440 pixels the browser reached
the original study and back, then followed its 24 evaluation links
to their fits. Two initial checks looked for a curated follow-up
or a button inside the family tree. The return link was in **Later
Git revisions** in the parent's detail pane. The corrected check
also covered reload and sign-out. Chromium used loopback with browser
sandbox and GPU disabled. No human task was measured.
