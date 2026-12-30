# A62 · Find a project's training backups from the research Map

## Protocol before implementation

At a5f68985 the desktop Map shows the recorded project and revision,
but a researcher must consult a separate inventory to find a backup.
Use the same 172 entries and 58 trusted private archives as the
30 December library recovery audit. Require 43 distinct receipts
matching 31 entries, seven with one or more checkpoints. Confirm 15
unmatched receipts. Check every matched count against the independent
database restores. A receipt describes the project at backup time.
The runs in it can span multiple commits. A snapshot cannot certify
a particular fit, continuation or present availability.

Require explicit selection of each backup and its independently
recorded digest. Verify every payload offline, even for duplicate
and unmatched receipts. Never run project code, follow paths from
the Map, attach a record by title or add counts across snapshots.
Record only the matching identities, digest and counts. Preserve
curated relationships, report links and settings. Refuse conflicting
records, damaged content, wrong digests, invalid fields and stale
publication without partially changing the Map. Check preview and
idempotence. Retain historical observations across refresh.

Use an isolated copy, CPU only, 5 GiB client scopes without swap.
Check search, selection and the distinction between unknown coverage
and zero checkpoints in the native workspace at 390 and 1440 pixels.
Verify the retained desktop reader separately. Human task time and
new hardware claims remain open.

## Results on 30 December 2026

At f10bd644 all 58 private backups passed the offline verifier.
[Map indexing](../../research-projects.md#find-training-backups-in-the-research-map)
matched the expected 43 receipts, 31 entries and seven entries
with interrupted training checkpoints. All counts agreed with the
prior database recovery records. The remaining 15 receipts were
reported separately. No backup was listed for 141 entries, including
reports and templates. The command preserved every pre-existing
field. The preview, first write and second write reported 31, 31 and
zero changed entries. The repeated write preserved the file exactly.

The first browser check found that choosing a row cleared the filter.
The revised selection keeps matching studies visible while following
relationships can leave the filter. In both the repository checkout
and a separate retained desktop installation, headless Chromium at
1440 and 390 pixels found all 31 studies by digest, checked their
individual counts and fit the controls and details without sideways
overflow. The teacher mismatch study appeared under Backup recorded
and disappeared under With checkpoints. The browser received the
expected pre-login session refusal. Authenticated library reads
succeeded and logout cleared the view. The retained installation
also includes the settings reader from 56c383af. Refreshing 95
repositories left the 172-entry library unchanged.

Run from the repository root with a disposable PostgreSQL 16 database
in TULDOK_DATABASE_URL, Python 3.12, Node 24 and a local Chromium
headless shell. The [command tests](../../../tests/test_tuldok_map_backups.py)
exercise publication on private test directories without a database.
All 66 Python tests and both browser checks passed.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
python -m unittest test_tuldok_map_backups test_tuldok_refresh_map \
  test_tuldok_project_backup test_tuldok_recover_project test_tuldok_restore_study \
  test_research_map test_tuldok_project_cli.EntryGuide
node tests/test_research_library_startup.cjs
node tests/browser_project_workspace_generations.cjs
```

The independent archive audit used the same entries, receipt digests
and counts as [the recovery study](https://github.com/MrScripty/Tuldok/pull/598).
The files and desktop screenshots remain private. A separate run with
those inputs requires the trusted archives and original Map.
