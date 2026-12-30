# A61 · Can a recipient recover what the Map describes?

## Protocol before recovery

The Map now records the digest of each eligible settings file.
At f2aac7bb restore-study compares only the recipe and analysis
digests. On private copies of the three settings replays, change one
seed or one settings digest at a time. Require both the offline CLI
and Python reader to refuse all six mismatches, identify the affected
recipe, and leave the destination absent. Keep earlier maps readable
when optional information is absent. Also test an inline seed, boolean
versus integer, an omitted file identity, a non-JSON file and a checkout
whose settings bytes differ from those in Git.

Exercise the corrected reader on the complete retained library.
The 172 entries include 133 recorded revisions. A preliminary count
found 106 in visible checkout histories and another 22 at archived
bundle tips. Locate the remaining revisions in private archived Git
repositories where possible. Use a new destination per attempt and
record failures. Require the expected project and revision, a clean
checkout with no remote, matching recorded definitions, and retained
branches with --keep-branches. Count entries with no Git coordinates
separately. Never infer a project from title, recipe similarity or a
shared model name.

Use CPU only, a new location outside the library, a 5 GiB scope with
no swap, and an unavailable database. Inspect project declarations
without executing their code. Verify the library bytes before and after.
This exercise checks source recovery only. Recovering a training
history and reproducing a scientific result require additional evidence.

## Results on 30 December 2026

The old reader accepted all 12 altered claims. At 168fc00a all 12
attempts failed before publishing a destination. The errors identified
the recipe. All 43 Map, refresh and source tests and 27 project backup
and recovery tests passed. To repeat with private copies, change one
recipe's integer seed by one or replace its settingsSha256 with 64
zeros. Run both [restore interfaces](../../research-projects.md#restore-the-project-behind-a-saved-study)
with new destinations and the unmodified bundle.

All 133 versioned entries restored from 101 private bundles. The
remaining five revisions came from three archived repositories covering
decoder loading, staging and audio. Compare the manifest ID and
`git rev-parse HEAD` to the Map, check recipe and indexed settings
bytes, require empty `git status --porcelain` and `git remote`, then
check that every advertised branch and tag is in `git for-each-ref`
with its original object ID. 54 entries used bundles with multiple
branches or tags. The library was byte-identical afterwards.

A second pass exercised all 133 saved commands with the retained
desktop Python runtime and a fresh directory per command. All returned
the expected study, manifest location and revision. The local guide
**Study sources.txt** lists each command. The private archive retains
the reader, bundles, Map, logs and checksums.

Of 39 entries without a revision, 29 had reports alone, one had a
report and 60 SafeTensors files, and nine had a recipe each. We
copied and checked all 30 report entry points and 69 linked files.
A report can link to additional assets outside this set. These copies
cannot establish source ancestry or reproduce training by themselves.
