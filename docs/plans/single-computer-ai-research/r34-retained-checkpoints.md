# R34 · Which checkpoints travel with a saved project?

## Before capture

At 2a10bdf3 backup receipts count checkpoints on interrupted recipe
runs. A successful fit may also publish checkpoints inside its product.
The count cannot answer whether such files survived. The desktop Map
has 176 entries. Of 137 with revisions, 34 have a linked backup.
Seven of these show checkpoints under the original receipt definition.

Preserve four retained local projects without training or changing
their source, live database, outputs, environments or branches. Use
the five small model families and the retained decoder, character
flow and plume projects. These are specific desktop revisions.
Do not infer coverage of the other GPU studies. Use a read-only dump
of the one running profile and private copies of the three cleanly
stopped database clusters. Never start a stopped desktop profile.
Use PostgreSQL 16 on private sockets, CPU only, bounded clients,
one project at a time. Require the expected project and revision,
a trusted receipt for each copy, full restore into an empty profile,
matching Git branch and commit, all run IDs and states and identical
relative paths and file hashes. Compare product digests. Check that
the source trees and stores are unchanged. Keep warnings and failures.

Distinguish published checkpoint files in any output from interrupted
recipe checkpoints and from a trainer's ability to continue. Verify
file bytes against the checkpoint manifest, including its run identity,
without loading tensor data. Test same-size damage, inconsistent
metadata and missing evidence. Compare with the existing archives
on this machine and count overlapping copies separately from unique
saves. Preserve receipt and Map compatibility. Link only verified
project and revision pairs. Recheck the original entries and links.

## Results on December 30

The four backups from the protocol at 7de00292 restored without
warnings in separate local PostgreSQL 16 databases and empty stores.
The CPU checks used Python 3.12, two logical CPUs and a 4 GiB client
limit. Each row matched the original branch, commit, run identities,
states, product digests, file paths and SHA-256 values.

| Local checkout | Revision | Runs | Products | Files | Published saves | Interrupted saves |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Small research experiments | 3ac9d28621 | 20 | 20 | 180 | 10 | 0 |
| Character flow | 54df8912ec | 13 | 13 | 128 | 4 | 0 |
| Plume world | ca4608e7b2 | 13 | 13 | 507 | 4 | 0 |
| Decoder recovery | 3423bc6941 | 4 | 3 | 34 | 1 | 1 |

The first row preserves the December 28 reproduction of the smaller
experiments. The decoder includes one cancelled attempt. These are
local CPU projects. Their recovery leaves the full GPU studies and
original scratch histories to verify separately.

At e26611b2, the offline reader verified 66 private archives against
separately retained records. A second pass compared each published
manifest name, parent run directory, step, file size and state digest
to the inventory. All agreed. There were 58 published saves, 55 distinct
by project, run and manifest, and 17 interrupted saves counting overlaps.
No trainer deserialized these files during verification.

For a trusted archive and separately recorded digest, use

```sh
tu verify-backup "$BACKUP" --expect "$SAVED_SHA256" --checkpoints --json
```

The independent Map tool at fe1988ad attached exactly four receipts.
The other entries, links and earlier receipts were unchanged. Refreshing
from 98 repositories preserved the JSON and HTML byte for byte.
The installed desktop application in an isolated browser at 1440 and
390 pixels displayed the expected counts and digests and found the
JEPA timeline from the small experiments. Of 176 entries, 137 had
recorded revisions. Matching both project and revision linked 51
archives to 38 entries. They held 53 published saves across 18 entries.
The existing interrupted filter found eight entries with 15 saves.
The local Checkpoint inventory.txt includes the other 15 archives
separately. A missing match leaves recovery unknown.

All 34 tests passed with a disposable project database and product home.

```sh
PYTHONPATH=.:tests python -m unittest test_tuldok_project_backup \
  test_tuldok_backup_guidance test_tuldok_recover_project
```

Checks included completed and interrupted runs, private staging,
foreign manifests, missing files, size changes, same-size damage,
post-backup tampering and unchanged default receipts. Further work
includes verifying the remaining histories and showing published
saves separately from continuation candidates in Map.
