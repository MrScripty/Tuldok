# R26 · Can I tell whether to change readers or replace my copy?

While recovering the W58 parent for the W59 JEPA study, the reader at
1f1da191 refused a backup that carried its active Git branch. The reader
at dc6c9c31 recovered the same bytes and reused the original prediction.
The first reader's generic error left the researcher guessing whether
to replace the copy, change the reader or recheck the expected identity.

## Checks before implementation

Use the W58 branch receipt, the private W58 library backup and the
plain W59 study backup. Reproduce the old refusal at 2da94634. Keep
originals read-only. With a matching independent digest, distinguish
an unsupported receipt from a changed receipt, a different expected
identity, a damaged payload and an incomplete folder. Never print
untrusted fields, file names or digests. Do not infer the writer version
from a field or assume a matching receipt makes an archive safe.

Keep the accepted schema unchanged. Retain error code stale and the
CLI exit status. Compare Python verification, CLI verification and
recovery. Check that refusals precede database access, Git and target
creation. Use disposable copies for mixed and damaged cases. Exercise
both the main reader and an integration with branch and library support.
Recover the original projects in isolated storage with matching readers.
Check branch, revision, run and product IDs, selected plans and library
bytes. Rerun project backup and recovery regression tests.

## Results on 30 December 2026

The old reader at 2da94634 gave one identical error for all twelve
CLI refusals below. At 492728dc, verification and recovery agreed with
the Python reader on every refusal. The command line returned exit 1,
empty stdout and the corresponding [action](../../research-projects.md#make-a-private-project-backup)
on stderr. The expected SHA-256 came from the original independent
receipt in each case except the deliberately wrong value.

| Archive or change | What the reader reported |
| --- | --- |
| W59 with another digest supplied | Check backup selection and the separately recorded identity |
| W58 with active branch | Try the writer version |
| W58 with active branch and curated library | Try the writer version |
| Unsealed extra field on W59 | The receipt digest differs |
| One bit changed in W59 history.dump | Check the payload |
| Missing W59 backup.json | Select the complete backup directory |

The original W59 copy verified unchanged. Each altered W59 case
used a separate copy. PostgreSQL was unreachable during these checks.
No checkout was created. The tests also check that a newly sealed
unknown field still fails the independent digest check first, that
an unsupported receipt fails before hashing the payload or starting
Git or database recovery, and that diagnostics omit private fields.

### Recovery with compatible readers

For an isolated compatibility test, combined the diagnostic change
with branch support at dc6c9c31 and library support at b8914788.
All three originals verified. All four remaining refusals produced
the same guidance as before. Recovered each original into a new
database, profile, storage root and checkout. Re-exporting each pair
of products reproduced its recorded run IDs and output digests.
Every plan had two completed steps and zero builds.

| Original | Restored branch | Revision | Plan target |
| --- | --- | --- | --- |
| W59 without a branch field | curves, with a warning | 735c9dd479 | steps/curves |
| W58 with active branch | signals | d73b2468dd | steps/signals |
| W58 with active branch and library | signals | d73b2468dd | steps/signals |

The optional map in the library archive matched all 753,724 bytes
of its separate 130-entry reference. The live collection was left
alone. These tests used trusted local backups on the same machine.
An internally consistent receipt alone cannot prove authorship.

### Repeat the checks

Use a disposable PostgreSQL 16 profile, private socket and fresh
project home. The first four suites passed 31 tests at 492728dc.
All eight together passed 104 tests in the local integration at
4651eda2. The private receipt-errors-2026-12-30 archive holds the
comparison and recovery scripts, exact diagnostics, receipts, plans,
re-export records and test logs. Python was 3.12.3 with CUDA hidden,
one CPU core per suite, 4 GiB and no swap. Ruff passed on both files.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
python -m unittest -v test_tuldok_backup_guidance test_tuldok_project_backup \
  test_tuldok_recover_project test_tuldok_relocate_runs test_tuldok_refresh_map \
  test_tuldok_restore_study test_tuldok_project_v1 test_tuldok_project_cli
```
