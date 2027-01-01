# A70 · Find published checkpoints from completed fits in the Map

In [R34](r34-retained-checkpoints.md), Small research experiments
had ten published saves and no interrupted saves. Its existing Map
receipt records zero. Rechecking that private archive restored all
ten, but the With checkpoints filter looks at the interrupted count.

Let map-backups --checkpoints use the existing strict offline output
inventory and attach totals by backup digest in the study. Keep legacy
receipt fields unchanged so earlier readers can still open the Map.
Do not equate unknown coverage with zero. Reject inconsistent counts,
malformed entries, damaged saves and missing receipts. Check that
preview and repeat runs preserve prior records and unrelated fields.
Keep the total separate from the interrupted subset and never imply
that a trainer can load a save.

On a private copy of the 337-study Map, check all 95 digests against
independent restored file counts. Exercise a completed fit with no
interruption, old and new receipts, a known zero, alias entries and a
conflict. Check the filter, receipt detail, keyboard selection and
layout in the workspace. Keep original training projects unchanged.

## Results on 1 January 2027

The verified totals added **24 studies** to With checkpoints. The
interrupted count alone found 16. All 40 positive studies were
discoverable after the change. The 78 linked studies held 95 receipts.
The other 259 have no receipt in this Map. Small research experiments
showed ten published checkpoints including zero from interrupted runs.

Using `668c2e84` and the workspace at `fc106a79`, pass the 95
directory and digest pairs with `--checkpoints` to the
[Map command](../../research-projects.md#find-training-backups-in-the-research-map).
Preview returned 3, the write returned 0 and the second write returned
0 with no changes. The resulting JSON grew from 7,037,657 to 7,048,295
bytes. Removing only the new publishedCheckpoints objects gave back
the original data. Every total matched the independently restored
state and manifest counts for the corresponding digest.

The 53 Python checks passed on CPU in private PostgreSQL 16. The
completed fit fixture had two saves and zero in its receipt. A
damaged state inside a sealed product blocked the extra check without
changing the library. Both browser tests passed under Node 24 and
headless Chromium, including Enter on the filtered study, a refusal
of a total below the interrupted count and preservation of the last
valid selection. The startup fixture had a duplicate receipt binding
on main. The same rename as PR 678 unblocked the suite. The branches
combined cleanly in merge-tree at the time of testing.

```sh
PYTHONPATH=.:tests CUDA_VISIBLE_DEVICES='' python -m unittest \
  test_tuldok_map_backups test_tuldok_project_backup test_tuldok_refresh_map \
  test_research_map test_tuldok_project_cli.EntryGuide
node tests/test_research_library_startup.cjs
node tests/browser_project_workspace_generations.cjs
```

Separate native browser checks searched for each of the 78 studies
by receipt and checked all 95 displayed records, including both
counts, at widths 390 and 1440. No horizontal overflow or script
errors appeared. We repeated this on a copy of the retained desktop
app with just the library display patch. Pairing a previously used
test store with a new database initially failed. A fresh test store
and matching database passed. Refreshing 121 repositories left all
337 studies unchanged. The desktop research library now has the
verified totals and the display patch. Use the repository CLI for
new checks. No trainer was started. Private captures, test scripts,
original library files and logs are in published-map-2027-01-01.
