# R31 · How much training history can we recover?

## Protocol before opening the backups

At 2a0321bd the retained research library has 172 entries. A scan
found 58 private project backups in the local research archive,
covering 31 distinct pairs of project ID and revision in the library.
Other backups may cover different revisions or replays. Library
membership does not prove a backup includes a given run.

Verify and recover all 58 independently. Require an original receipt
digest from a separate record or a receipt checked against the original
checksum list. Match the library by both project ID and commit. Keep
the runs and checkpoints of separate snapshots distinct. Never count
overlapping backups as additional fits.

Use a new private PostgreSQL 16 cluster listening only on a local
socket. Give each copy a fresh database, empty product store and new
checkout. Use CPU only, two logical CPUs, one test at a time and a
5 GiB client limit with no swap. Execute no project code. Use only
trusted local archives. Require matching revision, manifest, branch
where declared, counts, complete original run IDs and contents. Check
every relocated database path, including failed runs. Compare all
restored files with the originals independently of Tuldok's verifier.
Record refusals and warnings. Recheck originals after recovery. Report
coverage by entry, separately from reports, source-only recoveries and
verified scientific reproduction.

## Results on 30 December 2026

All 58 archives restored at 2a0321bd. Of these, 43 matched 31 of
the 133 versioned entries in the 172-entry library. **Seven entries**
had at least one checkpoint in a matching archive. The remaining
15 archives cover other project and revision pairs. Keep them for
their own histories. An exact revision match alone cannot establish
which experiments a snapshot contains.

| Snapshot group | Run rows | Products | Checkpoints | Continuations | Files |
| --- | ---: | ---: | ---: | ---: | ---: |
| Matched | 1,492 | 1,484 | 14 | 7 | 11,905 |
| Others | 286 | 284 | 2 | 2 | 2,517 |
| All | 1,778 | 1,768 | 16 | 9 | 14,422 |

The [snapshot counts](r31-recovery.csv) include repeated contents.
Library entry numbers are one-based positions in the frozen private
Map. A blank denotes an unmatched pair. Across all snapshots 1,739
distinct project and run ID pairs appeared. One failed and nine
cancelled run rows also survived recovery. Twelve backups lacked the
original branch name. Each restore warned the recipient to check it.
No other warnings or refusals occurred. All original files remained
unchanged.

### Repeat on trusted local backups

1. Freeze the Map and match each backup.json by both project ID and
   full revision. Obtain the expected backup digest independently.
   We checked 56 receipts against their original archive checksum lists
   and two against separate saved receipt copies.
2. Record the relative directory names and SHA-256 of each file under
   the backup. Reject symbolic links. Use the
   [private recovery procedure](../../research-projects.md#recover-a-private-project-in-one-command)
   with Python 3.12, PostgreSQL 16 and the resource limits above.
   For each backup select its own empty database and home and run

   ```sh
   python -m tuldok_project verify-backup "$archive" --expect "$digest" --json
   python -m tuldok_project recover-project "$archive" "$checkout" --expect "$digest" --json
   ```

3. Compare the JSON counts and identity, manifest, Git HEAD and any
   declared branch. Require a clean checkout without remotes. Join
   runs to products on run ID in the restored project schema, retaining
   every run. Match the run IDs to the directories under the new
   project home. Check the stored paths for each run and its output.
4. Compare the complete runs directory tree with the original payload,
   including empty directories and every file digest. Repeat the
   inventory of the original backup. Retain the logs privately.

The local **Training histories.txt** index lists the archive paths,
expected digests, coverage and warnings. These checks establish file
and database recovery. They did not resume a trainer, verify external
data or reproduce a scientific result. Checkpoint counts here exclude
standalone model exports. A missing match describes the archives
examined and leaves other locations unverified.
