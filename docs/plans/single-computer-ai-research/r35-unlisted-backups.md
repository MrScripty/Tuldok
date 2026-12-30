# R35 · Find archived research absent from the Map

## Protocol

At 2a10bdf3, 15 of 66 verified archives have no library entry for
their exact project and Git revision. Four belong to projects already
represented at other revisions. Eleven have different project IDs.
The earlier full recovery exercise established that all 15 could be
restored into fresh databases. A researcher looking at the desktop
Map still cannot find them.

Use the frozen 176-entry desktop library and separately kept receipt
digests on the same workstation. Verify each archive. Use temporary
storage and two CPU threads with a 4 GiB client limit. Require no
database, network, GPU or execution of archived research code. Check
committed definitions and local Git branch tips against a separate
source recovery. Keep unknown branch selection explicit. Count newly
observed branch tips separately from verified run histories. Confirm
that earlier entries, manual links, names and reports survive, and
check for ambiguous parentage and overlapping histories.

Exercise preview, application, repeated application, corruption, absent
definitions and concurrent edits. Validate the native desktop library
at wide and narrow widths. Recheck refresh and source recovery before
publication. Preserve the originals and record exceptions. A link to
a project snapshot does not imply that every fit ran on that revision.

## What changed on December 30?

Source recovery at 1b0aafc7 worked for all 66 trusted archives
with the network disabled. This checks the full payload digest,
copies only the Git bundle and checks that copy before Git opens it.
The selected revision and project ID matched every receipt. All
checkouts were clean and had no remotes. Twelve older receipts lacked
an active branch record and returned warnings.

For the 15 previously unmatched archives we also compared 735
checked-out files and 33 branch or tag refs across the copies.
The file comparison used separately recovered sources. The ref
comparison used Git bundle listings. Three of these archives lacked
the active branch name. A separate restore-study exercise with the
retained reader at 168fc00a reproduced all 16 new source revisions,
including an earlier JEPA branch with no run backup of its own.

| Desktop library measure | Before | After |
| --- | ---: | ---: |
| Entries | 176 | 192 |
| Entries with exact revisions | 137 | 153 |
| Entries with linked backups | 38 | 53 |
| Verified archives linked | 51 | 66 |
| Entries with published saves in outputs | 18 | 23 |
| Entries with interrupted saves | 8 | 10 |

The 15 additional archives contain 286 run records and 284 products.
These are the previously unmatched snapshots from the
[restore audit](https://github.com/MrScripty/Tuldok/pull/598).
Overlapping snapshots and replays do not constitute independent fits.
The 16 additions include eight analyses. Eleven inventory links
matched exact revisions. Five matched only a project ID. No
cross-project weight transfer was inferred. The 51 other archives
contributed five additional branch or history updates to existing
entries. All new branch names matched bundle refs.

### Repeat the checks

Use [source-only recovery](../../research-projects.md#recover-a-private-project-in-one-command)
with a fresh checkout per backup. Preview refresh-map with --branches,
then apply it. An empty project manifest without definitions left the
Map intact. The independent Map tool at fe1988ad attached receipts to
exact project and revision pairs. Repeating both operations found no
further changes. A launcher refresh across 113 repositories preserved
the final JSON and HTML byte for byte. The original checkouts were
left in place. The 15 new checkouts live in Recovered research.

In the installed desktop library, clear the backup filter and find
**JEPA · Calibration curves replay**. Under Earlier Git revisions,
follow Front strength replay back to Pattern or strength replay source.
Its two later revisions include Steering replay. An isolated Chromium
session followed this fork at 1440 and 390 pixels, inspected all 66
receipt digests and counts, reloaded the workspace and signed out.

With a disposable PostgreSQL 16 database for full-recovery regressions,
63 tests passed. Run from the repository root with

```sh
PYTHONPATH=.:tests python -m unittest test_tuldok_backup_source \
  test_tuldok_restore_study test_tuldok_refresh_map \
  test_tuldok_project_backup test_tuldok_recover_project \
  test_tuldok_backup_guidance
```

Combining 1b0aafc7, fe1988ad and 4266b027 locally and adding
test_tuldok_map_backups passed 71 tests. This exercise establishes
source access and navigation. One hundred versioned entries still
have no exact run archive in this collection. The other 39 records
lack revision coordinates. External dependencies, re-execution and
proof of model ancestry require separate evidence.
