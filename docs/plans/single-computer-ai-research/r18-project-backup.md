# R18 · Can one private backup recover an interrupted project?

## Protocol before implementation

At ee3cb785 the retained projects required separate commands to capture
a Git bundle, a project schema dump and every run. A current product
export alone omits failed attempts and superseded outputs. Use a trusted
local project, a full committed checkout and an idle database. Produce
one private backup with original Git history, one consistent schema dump,
all recorded run directories and an offline verification receipt. Avoid
putting database credentials in command arguments or diagnostic output.
Keep originals unchanged. Keep this separate from sharing exports.

Test dirty work, active training, an unrecognized project, stale outputs,
an interrupted copy, existing destinations, links and same-size changes.
Verify without an open project or live database. Exercise a training
branch outside the checked-out branch and a checkpoint that was never
a successful product.

Use the retained quick and interrupted plume archives. Keep CUDA hidden,
use disposable PostgreSQL 16 databases and original Git clones in private
temporary storage. Back up, verify, then hide the sources and restore
into another database and home. Use the reviewed relocation interface
in an integration checkout for the path changes. Require all 16 IDs
and outcomes, unchanged checkpoint reports and overlap, the full quick
verifier result and zero builds for the two completed panels. Measure
time and bytes. Report any files or dependencies outside the backup.

## December 29, 2026 results

On Linux, PostgreSQL 16, Python 3.12 and hidden CUDA, restored the
two S6 project schema dumps into one disposable cluster. Kept their
original Git checkouts and files read-only for backup. At 58db7cfa
ran [backup-project](../../research-projects.md#make-a-private-project-backup)
once per project after rehearsal.

| Project | Runs | Products | Backup bytes | Save seconds | Reopen seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Interrupted GPU study | 3 | 1 | 82,365,390 | 1.930 | 5.175 |
| Completed CPU rehearsal | 13 | 13 | 144,638,608 | 6.791 | 6.123 |

Backup bytes use du -sb, including directory entries. Save times
include a fresh CLI process, checks, copies and publication. The two
saves shared the machine with CPU tests. Each reopening includes
verification, pg_restore, git clone, copying the products, reviewing and
applying new storage paths, rebinding the checkout and checking
locations. The scientific checks ran afterward. Single runs establish
feasibility. They do not compare speeds.

Stopped the source database. Mounted empty directories over its files
and the original research folder in an isolated process. Verified both
backups against the identities saved outside them, with an invalid
database URL. Also checked the retained quick backup with Python -S.
Created a new PostgreSQL cluster on another socket port and restored
each project in its own database. The recovery checkout combined the
backup change with 461ad1ba, 13fa0a69, d8a0d711, ed4a55f4, 4af53702,
5b5124f2, fb0bc061 and 1fc4122d. It used the pending path review and
location checks. The backups themselves were created on 58db7cfa.

Both Git revisions and all 16 run IDs and states agreed. Every run
directory referred to the new storage. Both checkpoint audits agreed
with the original reports after removing the new gap previews. All
four checkpoint identities and all 83 repeated trace rows matched.
The quick verifier returned identical JSON and neither evaluation
panel scheduled work. Both backups still passed their checks after
reopening. The original S6 tar checksum stayed unchanged.

The private plume collection holds both copies and the test records in
private-backups. The receipts below identify these particular backups.
A fresh dump can include different database metadata.

* Interrupted project at d5d9077f
  `675b1c9767de3f805ff3af6ff45be5f259767abeb2f34469cc242fb8e1215375`
* Complete rehearsal at 2fd2dcdc
  `a9a0b0e5195901b70e0a1bf3c21062e242e62db93450dfa4249da431560e5eb6`

The copies remain on the same physical device. This check used
preinstalled interpreters and packages. A backup cannot establish
whether unrecorded files went missing before capture. The test does
not establish offsite durability, independent installation, recovery
from whole-machine power loss or complete GPU training.

## Regression checks

With a disposable database, matching pg_dump and one CPU math thread,
all 50 tests passed, including nine backup cases.

```sh
PYTHONPATH=.:tests python -m unittest -v test_tuldok_project_backup \
  test_tuldok_restore_study test_tuldok_project_saved_products test_tuldok_project_v1
```

These cover a retained side branch, stopped training, an omitted parent
checkpoint, unchanged and changed files, links, missing schema, partial
copy, offline verification and database errors. The CI workflow uses
the matching pg_dump from its existing PostgreSQL service. Local runs
used the installed client directly.
