# A67 · Follow saved run IDs in the native Map

## Protocol

At bbc3caf9 the desktop library can find an inventory by digest and
count its outputs. Selecting a model cannot identify the run that made
it or the dataset it used. Test an opt-in addition to map-results with
complete v2 copies. Keep the counts-only default. Require all checks
before publication, a dry run, repeatability and refusal of inconsistent
records. No local paths, arguments or extra run metadata belong in the
index.

In the native research library, search by run ID. Follow a recorded
input and return through a consumer. Distinguish studies from models,
and Git ancestry from product use. Do not infer checkpoint continuation.
Test the 41 recoverable JEPA exports in a private copy of the 326-study
library, including the two with more than one producer revision. Verify
the graph against the archived logs and actual output trees. Check
search, navigation, reload, narrow screens and invalid input handling.
Keep the original desktop files until the installed combination passes.

## Results on 30 December 2026

At 30be3090 we used the 41 recovered inventories from the
[older archive audit](https://github.com/MrScripty/Tuldok/pull/644)
as private v2 fixtures. The reader takes any complete v2 export.
Each of the 2,481 products matched a revision in the library. The
preview and update both selected 28 entries. The next preview selected
zero. We compared all 4,864 input links with the original logs and
each product identity with the original inventory. All original fields
and entries survived. The JSON library grew from 2,224,615 to 4,588,636
bytes. Refreshing 121 repositories left all 326 entries unchanged.
These are overlapping snapshots including pilots and replays.

The private copy of Small research experiments opened the same 28
entries at 1440 and 390 pixels. For each of the two twelve-pair JEPA
evaluations at seed 203, search selected the matching recipe. The
subject model and dataset buttons reached the exact recorded IDs,
then consumer buttons returned to the original score. A physical
validity evaluation opened its earlier recipe at the producing
revision. Reload and logout passed.

The retained installation also had preparation records. One search
returned the producer and two analyses. We corrected the one-result
assumption and labelled the producing entry. The staged and installed
browser checks then passed at both widths. The desktop now contains
the new library, browser reader, refreshed offline page and instructions.
We retained private backups and removed the disposable output copies.
The ten incomplete archives remain outside this recovery. The Map does
not restore the database or prove continuation.

### Recheck

Use the [workflow](../../research-projects.md) with a fresh private
library, separately recorded digests and complete copies. Supply all
copies in one call. Compare the new graph for each matching revision
with the original inventory and independently retained run log.

With CPython 3.12, a disposable PostgreSQL 16 cluster, Xvfb, Node 24
and headless Chromium, the following modules passed. The first run
covered 93 Python tests. The three desktop tests skipped there passed
separately under Xvfb. The browser suite passed all 22 checks. Its
original Git branch fixture inherited a graph for a different revision
and failed validation. The run fixture now has its own copy.

```sh
PYTHONPATH="$PWD:$PWD/tests" TULDOK_TEST_DESKTOP=1 xvfb-run -a python3.12 -m unittest \
  test_tuldok_map_results test_tuldok_map_inputs test_tuldok_map_backups \
  test_tuldok_refresh_map test_research_map test_tuldok_project_desktop \
  test_tuldok_project_backup test_tuldok_project_cli.EntryGuide
node tests/test_research_library_startup.cjs
node tests/browser_project_workspace_generations.cjs
```
