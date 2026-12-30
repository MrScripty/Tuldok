# R19 · Restore a private research project in one operation

## Checks fixed before implementation

Require an independently supplied receipt digest and a trusted private
backup. Use the configured local PostgreSQL profile and product home.
Recover only into a new checkout, an absent project store and an absent
project schema. No server installation, profile change, code execution
from the study, training, removal of old data or automatic overwrite.

Test against the two R18 archives on Linux with CPU only, source paths
masked, a fresh PostgreSQL cluster, fresh checkout and new storage. Use
one command per project. Require the recorded commits, every local
branch, all 16 run IDs and states, four checkpoint identities and 83
overlapping rows. Check the full quick verification and both evaluation
plans for zero builds. Record time through publication, then verify the
results independently. Test recovery of a failed fit from an alternate
branch through continuation and a second backup.

Check refusal of a missing or changed receipt, substitution of a
same-size file, an existing checkout, schema or project home, interrupted
database import, invalid data after import and missing tools. Verify
that failed restores do not bind the project to the original paths.
Check that a failure cannot replace an unrelated project or disclose
a database password. Keep failures and exclusions visible.

## Results on December 29, 2026

At ee3cb785 a new recovery test with the private backup, relocation
and branch changes applied failed on the missing Python entry point.
The manual procedure required separate verification, cloning, database
import, file copying, location review and checkout binding. The new
[command](../../research-projects.md#recover-a-private-project-in-one-command)
performs recovery in one invocation after profile setup.

Tested an integration checkout at a12d6981 with 13fa0a69, d8a0d711,
ed4a55f4, 4af53702, 5b5124f2, fb0bc061, 1fc4122d, a83ddd66 and 05fa1d04.
The last three provide relocation, backup verification and Git branch
preservation. The recovery branch needs those three changes before its
direct review against main.

Copied the [two R18 backups](r18-project-backup.md) and kept independent
original receipts and reports. Started a new socket-only PostgreSQL 16
cluster. In a Linux mount namespace, hid the source collection and
database files, disabled the network and selected an empty home and
database per project. Used Python 3.12, two CPU cores, one math thread,
a 4 GiB memory ceiling and hidden CUDA. Started the clock just before
the fresh command and stopped it after reading the JSON response.
Verification after reopening is separate.

| Backup | Runs | Products | Interrupted checkpoints | Seconds |
| --- | ---: | ---: | ---: | ---: |
| Study, d5d9077f | 3 | 1 | 4 | 3.273 |
| Rehearsal, 2fd2dcdc | 13 | 13 | 0 | 3.846 |

These single observations shared the workstation with regression tests.
They establish feasibility. They cannot establish a speed advantage.
A preliminary run without the location and progress checks took 3.539
and 4.500 seconds, respectively.

The active commit and every local branch tip matched. Compared the 16
run IDs and states with the original lists. The reported paths all led
to new storage and both location audits passed. Compared the two
checkpoint reports after excluding the later progress fields. All
four saved checkpoint identities matched. Independently compared
the trace bytes at all 83 common steps, 2,501 through 2,583. The
complete rehearsal verifier returned the same JSON as before recovery.
Both final and validation plans had zero setup, blocked or build steps.
Reverified both input backups against their original digests.

A separate side-branch fixture restored its failed training attempt,
made a second backup and continued from the original step 4 on that
branch. The completed trainer emitted the restored value. No new plume
GPU training occurred. The two real attempts remain cancelled and failed.

### Independent client check

A private recovery client and its pinned backup IDs are stored alongside
the two archives in the plume collection. With the source checkout and
original project folders hidden, recovered both projects into the same
fresh profile with an ordinary login granted CREATE on that database.
It had no superuser, database or role creation privileges. The client
used Git, PostgreSQL 16 tools and an installed Python environment with
Psycopg 3.3.6. This check does not cover installing those dependencies,
whole-machine failure, independent researchers or a second physical disk.
The database and filesystem have separate publication boundaries.
An interrupted import can leave temporary data for inspection.

### Larger recovery with a changed trainer

After the plume checks, took a private backup of the retained
[B36 decoder](b36-decoder-audit.md) using a disposable database
restored from its schema dump and a read-only source checkout.
The original run used 50,563,072 parameters on CPU. The cancellation
record and continued fit cite 8014bdb4. The trainer was changed at
805596f1 and restored for evaluation at 2615a7a4.

Hid the source folders and reopened the project in 3.971 seconds
before running checks. Compared all four run IDs, inputs, states
and revisions. Verified the 606,915,037-byte checkpoint at step 24
against the original report and the child's parent selection.
The interrupted trace stopped at 26. Both repeated updates agreed.
Combining steps 1–24 with the 24 resumed updates reproduced the
original trace digest. Recomputed the B36 dataset, checkpoint, tensor,
score, case and artifact fingerprints from the new files. All matched,
including all 32 validation observations, worst-case ranking and
generated sample. The evaluation plan required zero builds and setup.
This checks recovered evidence, without adding an independent fit.

The private decoder-recovery-2026-12-29 archive holds the backup,
verifier, reports and a recovery client. A second client recovery
under the same ordinary account succeeded alongside both plume projects.
The decoder backup receipt is
`64e748f0a07749beed36015c2a05bc820475f9fbcfb5e2bffe5fff0c3e1f0fc0`.

### Regression tests

Tested a real PostgreSQL failure by appending a division by zero
after decoding a valid dump. The transaction rolled back, no project
appeared and retry succeeded. A directory claimed during import kept
its contents. Tested an empty project, missing tools, damaged bytes,
wrong receipts, conflicting destinations, original paths after loss,
failure during validation and a second backup of an interrupted fit.

The first combined run exposed help output of 10,281 bytes at 80
columns, above the 10,240-byte limit. Shorter summaries reduced the
page to 10,029 bytes. Kept all entry routes and the existing test limit.
Checked the CI client scripts with a local stand-in for the container
command and the actual PostgreSQL 16 clients. Hosted service behavior
remains subject to CI.

With the combined changes and a fresh local profile all 74 tests
passed, including the ten new recovery tests.

```sh
PYTHONPATH=.:tests python -m unittest -v test_tuldok_recover_project \
  test_tuldok_project_backup test_tuldok_relocate_runs test_tuldok_restore_study \
  test_tuldok_project_v1 test_tuldok_project_cli
```
