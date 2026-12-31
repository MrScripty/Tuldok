# R38 · Can the archived Git objects recover more producer identities?

The last scan found 96 unmatched project and revision pairs from
1,030 distinct runs. Check all unpacked Git bundles in the private
archive against separately recorded file digests. Include commits
before the branch tips and revisions retained only in an archive.
Verify the full project ID and revision, examine the committed
definitions and test source recovery from the selected bundles.
Separate orphaned, incomplete and unverified histories. Do not
infer continuity from related project names or equivalent recipes.

Use isolated CPU clients on two logical CPUs with 4 GiB memory.
Trust only recorded local archives. Never fetch Git objects, launch
a saved training program or change a source repository. Record
each refusal and count repeated copies separately. Require the
recovered project to match both its Map record and the original
inventory. Recheck library refresh, browser navigation and the
counts before publishing additions.

## Results on December 30

Recovered **95 of 96** previously unmatched source revisions,
accounting for 1,018 of 1,030 distinct runs. The native Map now
connects 6,415 of the 6,427 distinct runs with committed source
identities to the corresponding project and revision. The remaining
12 belong to a replay of an evaluator change. Its output inventory
survives. No verified source for that commit turned up. Keep the
91 other run IDs marked scratch or adopted separate.

| Check | Result |
| --- | --- |
| Bundle files examined | 512, including six excluded without a matching digest list entry |
| Distinct verified files | 350, including one incremental bundle missing prerequisites |
| Revisions recovered from 54 complete bundles | 94 |
| Additional revision from a preserved JEPA workspace | 1, with 24 runs |
| Source restores in empty directories | 95 passed |
| Newly mapped revisions with models / analysis only | 53 / 42 |
| All Map entries / recorded Git revisions | 308 / 269 |
| Entries with verified outputs / project backups / both | 191 / 53 / 33 |

These counts include replays and earlier versions. Some studies
have multiple saved inventories and some inventories span several
revisions. The 58 versioned entries with neither a verified output
inventory nor a recorded project backup still have source recovery
commands. A source restore alone cannot resume a training session.

### Reproduction and independent checks

Use a private library copy, the [historical revision reader](https://github.com/MrScripty/Tuldok/pull/612),
the [saved results reader](https://github.com/MrScripty/Tuldok/pull/611)
and the source restorer at `168fc00a`. The browser process used a separate 5 GiB scope and an
isolated local database.
The private archive retains the file lists, scripts, before and
after libraries, restore commands, 55 bundles and browser evidence.

1. Check each bundle against the parent archive's SHA-256 list.
   Import unique verified bundles into empty repositories without
   network access. Inspect all requested object IDs with Git
   `cat-file --batch-check`. Require a commit and exactly one matching
   project manifest. For the separate workspace, verify the copied
   objects, refs and HEAD before running Git's strict integrity check
   and creating a new bundle.
2. Run `tu refresh-map` with explicit full revisions. Check the
   preview against publication and repeat it to verify idempotence.
   Compare recipe digests and Git parents against committed objects.
   The original 213 entries remained identical. Restore every new
   entry with `tu restore-study --keep-branches`. Compare HEAD, project
   ID and the recursive Git tree, require a clean checkout and check
   that no remote was configured.
3. Verify 263 output copies with their recorded digests. Separately
   join inventories to studies in SQLite on project and commit.
   Compare the per-inventory recipe, benchmark and other counts in
   both directions. All 297 associations agreed. Refreshing the 113
   editable repositories left all 308 entries unchanged.
4. At 1440 and 390 pixels, find each of the 191 output entries by
   revision and check the counts and digests. Follow **Physical
   validity replay** through Git history to **Independent families
   replay** and back. Find **Spatial frequency ties** and check that
   both the six-pair and twelve-pair sources appear. The six-pair
   source now has eleven follow-ups. Verify reload and sign-out.

The [spatial band exchange](../../research/jepa-spatial-bands.md)
uses both cohorts. The Map links identify the recorded inventories.
The exchange itself tests which parts of the predicted fields carried
the reversal. Neither the links nor the exchange establish why training
learned those differences.

## Follow-up · Exact recovery of the final evaluator revision

The original object search ended at 95 revisions. A separate replay
of the evaluator edit preserved its script, parent, changed file,
run records and timing. The script committed one file between
exporting the first results and queuing the first changed evaluation.
Both events fell in the same second, at 19:13:29 UTC−07:00 on
28 December. We could therefore repeat the recorded commit in a
disposable clone without inferring ancestry from equivalent code.

1. Verify the original bundle and replay script against their archive
   digests. Start the repeat branch at `8cc05d6e`. Copy only
   `code/evaluate.py` from `e77ce44`. Use the same author and committer,
   the recorded second for both dates and the script's original message.
2. Require the full commit ID from all twelve benchmark rows in both
   the run history and export. The reconstructed ID was
   `7028729fe0a824db736c378ae4afadde32375ee9`. Its tree agreed with
   the original evaluator edit. Retain a complete bundle containing
   only HEAD and the repeat branch. Run Git's strict integrity check.
3. Verify the complete 26-output export. In a library copy, check
   `map-results` before and after indexing the single branch.
   Matches rose from 14 to 26. Only the twelve benchmarks belonged to
   the recovered revision. All 318 existing entries stayed unchanged.
   The source reader at `168fc00a` restored a clean local checkout
   with the same commit, branch and project ID and no remote.
4. Check **Absolute error evaluator replay** in the installed workspace
   at 1440 and 390 pixels. Verify the inventory digest and twelve
   benchmark outputs, then follow **Earlier Git revisions** to
   **Eight calibration readouts**. Reload and sign out.

The recount against the original inventory list found 298 matching
project, revision and inventory combinations. All **6,427 distinct
runs with recorded Git revisions** now match source entries, including
all 1,030 previously unmatched runs. Keep the 91 scratch or adopted
runs separate. This count covers that fixed audit panel. The current
desktop library holds 319 entries, 280 with revisions. Source recovery
does not establish that every training state can be resumed.

The private evaluator-source-2026-12-30 archive contains the reconstructed
bundle, verification records, before and after libraries, browser checks
and screenshots. Study sources.txt contains the restore command.
