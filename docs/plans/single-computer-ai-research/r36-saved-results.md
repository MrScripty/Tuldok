# R36 · Find saved results for studies without full recovery archives

## Before inspection

At 2a10bdf3 and the local library after R35, 100 of 153 entries
with Git coordinates lack a project backup for that exact revision.
This does not tell a researcher whether any training or evaluation
outputs survive. Verify saved product directories under the private
research archive against separately recorded inventory hashes and
their complete trees. Keep a private index of paths and digests.
Never promote a project-only match, a scratch or adopted run, or a
nearby revision to evidence of an exact committed fit. Count product
copies separately from distinct runs. Test overlap and damaged files.
Distinguish the original producer from a later consumer. Match the
recorded project ID and the full producer commit. Do not infer a full
study restoration, successful reproduction or resumable training.

Use a frozen library and read-only inputs on this workstation with
two logical CPUs, 4 GiB client memory and no network, database or
GPU. Record coverage, refusals, conflicts and unverified cases. Check
the results with a separate count. Preserve existing histories.

## Results on December 30

**42 of the 100 entries without an exact backup had verified products.**
The matched outputs covered 2,352 distinct project and run ID pairs.
Twenty-seven entries had recipe outputs and 37 had benchmark outputs.
Five entries had other products only. The JEPA pattern replay source,
for example, had two distinct step outputs in overlapping inventories.

| Evidence for this project and commit | Map entries |
| --- | ---: |
| Project backup and saved products | 33 |
| Project backup alone | 20 |
| Saved products alone | 42 |
| Neither in this collection | 58 |
| No recorded revision | 39 |

The project backup match uses the checkout revision at capture.
Its run history can include other revisions. The saved product match
uses each producer's own commit. The table cannot establish which
studies can resume training. Source access and full recovery were
checked separately in the [archived source exercise](https://github.com/MrScripty/Tuldok/pull/610).

### Procedure

The initial search under the private archive found 280 products.json
files. Ten directories lacked the expected complete layout, five files
were lists rather than inventory objects, and two complete directories
had no entry in their top-level checksum list. Those two passed
internal verification and were excluded from the matched counts.
This search covers extracted directories with the standard filename.
Compressed and renamed copies may contain additional evidence.

The remaining 263 copies passed separate inventory digest checks and
full tree verification on CPU. They contained 26,690 files in run
trees, 30,861,867,425 bytes and 7,788 output records including repeated
copies. Collapsing duplicate inventory hashes gave 236 inventories
and 6,856 output records. Of these, 4,651 matched an exact Map entry,
2,102 had no matching entry and 103 were scratch or adopted records.
There were 4,472 distinct project and run pairs among the matches.
No conflicting descriptions for the same run were detected.

We previewed [map-results](../../contracts/script-v1.md#locate-saved-outputs-in-a-research-map)
on a frozen library with one --products pair per eligible copy. Applying
the change updated 75 entries. A repeat updated zero. Removing only
the new records reproduced the earlier parsed JSON. A separate SQLite
join of the original inventories with the frozen Map agreed in both
directions on all 128 count records from 124 distinct matched inventories.
The added records contain no local paths.

### Validation

The installed desktop at widths 1440 and 390 found all 75 studies by
searching for Saved results. The checks compared each displayed digest
and count with the indexed metadata, located both branches of the JEPA
replay, checked all 66 backup records and followed a shared inventory
to multiple study entries. The launcher refreshed from 113 repositories
without changing the Map. The private Saved results.txt lists locations
and distinct run counts. Counts in the UI describe each inventory
separately. They can overlap.

At 259a3f5e, 44 focused tests passed with a disposable PostgreSQL 16
profile for the existing backup regressions. Run

```sh
PYTHONPATH=.:tests python -m unittest test_tuldok_map_results \
  test_tuldok_refresh_map test_tuldok_restore_study test_tuldok_project_backup
node tests/test_research_library_startup.cjs
```

The local integration tree 78c67c1e combined these changes with the
settings, backup, inventory and source recovery branches. Adding
test_tuldok_backup_source, test_tuldok_recover_project,
test_tuldok_backup_guidance, test_tuldok_map_backups and
test_tuldok_project_saved_products brought the passing total to 111.
The next recovery question concerns unmapped producer commits.
Check the retained Git objects before attributing them to a branch.
