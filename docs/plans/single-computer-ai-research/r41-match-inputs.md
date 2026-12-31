# R41 · Which frozen weights did the analysis receive?

## Protocol before implementation

At cd32c14e a JEPA analysis can link to two exports even when every
weight in the analysis has been replaced. The project and revision
in an inventory identify potential sources. Check content equality
between committed analysis files and verified saved output files.

Add an explicit option to map-results and v1.map_results. Require
an exact analysis revision already in the Map. Check the complete
set of committed inventories, their separately supplied digests
and every output tree in each copy. Consider all declared source
files, excluding the inventories. Count matches by content, including
renames. Preserve multiple possible producers, flag missing matches
and keep file paths out of the Map. Group duplicate files from one
run together. Never equate equal bytes with proof of copying,
execution or scientific validity. Keep ordinary mapping unchanged.

Require preview and repeatable publication, refusal on stale or
unrelated inputs, failure without side effects on changed or unsafe
files and a clear statement of scope in the browser. Check a renamed
file, two possible runs, a modified input with the same inventory,
a moved checkout, a dirty tree, bad digests, missing copies and a
damaged sibling. No project code or database for matching.

Check both W74 projects and the stopped revision against the W19
and W72 exports. Independently hash the committed and saved files
and compare complete sets of producing runs and counts. Expect
the 24 probes, scenes and the width scores to match. Inspect any
additional matches. Check the study in the native desktop Map,
including returning to the earlier study. Use CPU only. This is a
provenance check and carries no speed or human usability claim.

## Extension before checking the other projects

The private library now has 322 entries, 73 with analysis metadata.
31 declare at least one inventory, including the three W74 entries
above. Use the exact archived commits to check all 31. Verify source
bundle digests and inventory digests separately, compare the complete
run sets with an independent scan and retain unmatched files in the
denominator. Count files separately for each revision. Test the full
library with the installed viewer and its refresh command. A stopped
or excluded revision stays stopped or excluded. Do not use matching
files to add model ancestry or to infer that a script ran.

## Results on 30 December 2026

At 0d077d62 all 31 analysis revisions with committed inventories
were checked against 25 source bundles and 25 distinct inventories.
Each bundle and inventory digest matched the private archive record.
An independent reader used Git ls-tree and cat-file, read each declared
file and separately hashed the regular files under every saved run.
The file counts, digests and complete run sets agreed for all 31.
This counts a file once per revision, including copies in replays.

| Scope | Analysis revisions | Declared files | Files matching outputs | Multiple possible runs |
| --- | ---: | ---: | ---: | ---: |
| All with inventories | 31 | 1,366 | 1,224 | 12 |
| Empty plume study, stop and replay | 3 | 93 | 78 | 0 |
| Two adapter analyses | 2 | 202 | 200 | 12 |

27 revisions contained at least one matching file. In each W74 revision
the 24 probes, the scenes and the renamed width scores matched. Five
scripts did not. The stopped revision had the same matches without
producing scores. The adapter studies each had six ambiguous copies,
including equal bytes from the LoRA and four-bit runs at seed 17.

The four zero-match revisions contain scripts and packaged arrays.
[Spatial bands](../../../examples/plume-jepa/prepare_bands.py) writes a
compressed file per cohort. [Six-pair subsets](../../../examples/plume-jepa/prepare_subsets.py)
packs both cohorts into one file. The next gap is recording transformations
at preparation time and verifying them on replay. No byte match can
recover that history by itself. The other 42 analyses had no recognized
inventory and received no file match report.

The scanner originally omitted benchmarks whenever a project also
had steps. A test found three matches instead of four. Refresh now
considers both and preserves a curated title and ID on exact migration.
The CLI preview, publication, repeated preview and second publication
were checked for all three W74 commits. Only the selected record changed.
The retained check command also agreed from a separate project copy.

The installed desktop library was tested in software Chromium at
1440 and 390 pixels with a private PostgreSQL instance. Searching
for matched inputs returned 31 entries. One file digest returned 20
entries and linked to the correct seed 211 replication recipe. The
adapter digest returned two entries with both possible runs visible.
The six-pair study displayed zero of two files. The checks followed
both W74 sources and returned, visited the stopped revision and
verified reload and sign-out. Refreshing all 322 studies left the
JSON and offline page byte-identical. No training was run.

## Repeat the public checks

Use a disposable PostgreSQL database in TULDOK_DATABASE_URL for the
saved product tests. The matching command itself needs no database.

```sh
PYTHONPATH="$PWD:$PWD/tests" python -m unittest test_tuldok_project_saved_products \
  test_tuldok_select_products test_tuldok_map_inputs test_tuldok_map_results \
  test_tuldok_refresh_map test_tuldok_project_cli.EntryGuide
node tests/test_research_library_startup.cjs
```

75 Python checks passed on the feature branch. A combined tree with
the concurrent changes also passed 96 checks including study review,
backup and layout tests, plus the browser startup test. The private
map-file-matches archive holds both independent readers, exact input
locations, the tested reader, before and after copies, full logs,
integration revisions and screenshots. The [workflow guide](../../research-projects.md#which-saved-runs-match-files-in-an-analysis)
describes how to repeat the check on other saved projects.
