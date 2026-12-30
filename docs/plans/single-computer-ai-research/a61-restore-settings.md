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
