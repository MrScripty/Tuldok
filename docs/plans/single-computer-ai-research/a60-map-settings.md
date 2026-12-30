# A60 · Find training seeds stored outside the recipe

At 38bb8a35 scanning the three B60 CPU replays under the original
169-entry library added three snapshots. All 12 fitted variants
lacked a seed even though each committed settings file declared it.
The default scanner also deduplicates by recipe bytes alone.

Keep settings from regular committed files under the project's declared
code root. Match the inline integer seed rule for JSON. Preserve other
formats without interpreting them. Keep settings content and paths out
of the map. Support shared files and look up inactive branches without
checking them out. Test missing, linked, outside, oversized, malformed,
non-JSON and edited inputs. Use bounded reads. Keep the recipe hash
unchanged, include a separate settings digest when available, and
distinguish two snapshots when only the file bytes change.

Retain saved IDs, titles, reports and links for an existing revision
on refresh. Do not attach settings to different recipe bytes. Verify
the preview, write and second preview. Reopen the three projects in
a copy of the desktop library and follow the parent links. Require
12 matching seeds and hashes, matching Git parents, all existing
entries preserved and no changes on a subsequent refresh. Keep the
new JEPA layout benchmark outside the results collection because it
did not train a model.

## Results on 30 December 2026

At 227349dd, scanning the replays added three studies, with all
12 settings digests and seeds matching the committed files. The
original 169 entries were identical after decoding. The staged and
installed collections contained 172 entries and 159 directed study
links. A repeat refresh across 95 repositories and 116 project
observations left the installed JSON and offline guide byte-identical.

The three named CPU replays of the earlier paired validation studies
are available under Settings replays. Their Git parents were present
in the original library. Each study link records the replay, and the
model links retain the declared design parents. The fits used fresh
weights. No checkpoint inheritance is implied.

| Study | Replay revision | Paired validation parent | Seeds per arm |
| --- | --- | --- | --- |
| Decoder | 83c6e23 | 08b14b3 | 17, 29 |
| Character flow | 0d976c9 | 121835f | 17, 29 |
| Plume | 4aad4f5 | c823cc0 | 17, 29 |

## Checks

Four tests failed at the original revision. A fifth caught a mismatch
between a curated seed and the new digest during development. The
corrected implementation stops before replacing that map. All 119
Python tests passed on the final branch. The browser fixture and
library startup test passed. To repeat with a disposable database and
Chromium, run these commands from the checkout with the checkout and
tests directories on PYTHONPATH.

```sh
python -m unittest test_tuldok_refresh_map test_research_map \
  test_tuldok_project_snapshot test_tuldok_project_cli
node tests/test_research_library_startup.cjs
node tests/browser_project_workspace_generations.cjs
```

On the private library, software Chromium at 390 and 1440 pixels
checked the complete branch overview and every study link from
Small research experiments. Search for Settings replay, select
Study family and verify both the study and Git parent. Under Models,
search for each seed, choose each matching recipe and compare both
displayed hashes with the files at that commit. All 12 worked at both
widths. Reload and sign-out passed. The first staged runtime launch
paired an existing test catalog with an empty database and correctly
refused to open. Repeating in a separate empty home passed. The
installed check also used an isolated home. The local desktop copy
received the scanner and both views. No project database was migrated.

The private map-settings-2026-12-30 archive holds the previous and
new library files, the scripts, browser receipts and regression logs.
The historical-settings-2026-12-30 archive holds the original products
and the comparison timings. These automated checks establish retrieval
and integrity of these links. Human discoverability remains open.
