# R25 · Preserve curated research ancestry during private recovery

## Reproduction and protocol

Using a disposable integration tree (ce0f6f1f), restored the W58
analysis to an empty database and fresh storage. The two products
were current, with zero builds. A native Map check passed on a copy
of the retained 130 studies, including 37 without model nodes.

Removed just W58 from that copy and scanned only the restored
repository with local branches. The same study ID, project, commit,
inventory links, analysis digest, branch and Git parent returned.
All 129 other studies were unchanged and the second scan was a no-op.
The desktop check then failed on **Branched from pattern study**.
The human-readable link, edited title and report pointer live only
in the library. The separate Git parent route still worked both
ways at 390 and 1440 pixels. A Git edge cannot establish the nature
of a scientific relationship.

At 08f0a26a add an explicit option to preserve a private library with
the project. Keep original bytes, reject the wrong project or missing
revision before starting a dump, use the same checks and size limit
as the Map reader and never follow report links. Verify offline and
reject changed, missing or undeclared map content. Preserve ordinary
backups and let older readers reject unfamiliar payloads. Exercise the
CLI and Python API. In an isolated checkout incorporating the recovery
command repeat the W58 backup and recovery with CUDA hidden. Reopen
the actual saved map on the signed desktop and require all original
study relationships, exact contents and a current plan. No repairs
to the live library or retraining.

## Verification

Before the change the CLI rejected the option and Python rejected
the keyword. After adding both, a text formatting error interrupted
the receipt display. Fixed the formatter and checked its exit status.
At d229c960 all 67 tests passed across project backup, library
refresh, Python v1 and CLI. The tests cover the default omission,
changed and missing map bytes, wrong project or commit, a linked
source, invalid JSON structure and the 8 MiB bound.

The preceding integration at ce0f6f1f included the eight PR heads
from 524 through 531 plus the R20 and R23 changes on 08f0a26a.
All 304 ordinary tests passed. Two further disk exhaustion cases
passed on the private R8 volume after specifying the local database
user inside the temporary user namespace. The initial attempt used
a nonexistent database role and stopped before the checks.

At bd7c7fcb added d229c960 to that integration, retaining both the
R20 branch and new library fields. All 56 backup, recovery, map
and relocation tests passed. Saved a fresh W58 backup with the map.
Verified it with an invalid database URL, then used a second empty
database, checkout and project home. Both recorded runs and products
returned on the original signals branch at d73b2468dd. Planning
steps/signals reported zero builds, setup actions and blockers.
A scan of both restored branches found no additions or metadata
changes. The library copy matched all 753,724 original bytes.

Opening the saved copy with a clone of Small research experiments
passed the previously failing Chromium check at 1440 and 390 pixels.
The original title, report pointer and custom relationship survived.
The study view navigated to Pattern or strength and back, separately
from the Git parent route. We checked all 37 analyses without models
and the ten live recipes. No file referenced by a report link is
copied by the option. The original collection was unchanged. This
rehearsal used separate storage on the same workstation.

Use a disposable test database, CPU Python and PYTHONPATH=.:tests.
Run the last command on a checkout with the recovery command.

```sh
python -m unittest -v test_tuldok_project_backup test_tuldok_refresh_map \
    test_tuldok_project_v1 test_tuldok_project_cli
python -m unittest -v test_tuldok_recover_project test_tuldok_project_backup \
    test_tuldok_refresh_map test_tuldok_relocate_runs
```

The private integrated-recovery-2026-12-29 and library-backup-2026-12-29
directories hold the revisions, input and regenerated maps, failed
browser assertion, original and restored receipts, plan, test logs and
both sets of screenshots. Follow the [library backup instructions](../../research-projects.md#keep-edited-titles-and-study-relationships)
when repeating the check. Keep the private library and receipts local.
