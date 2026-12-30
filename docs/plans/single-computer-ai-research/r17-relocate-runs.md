# R17 · Recover a copied run store on a new path

## Checks fixed before changing the store

The R16 experiment required manual database repair. At ee3cb785,
use a fresh PostgreSQL 16 database and Git clones from the same
interruption archive. Select the restored products directory as
TULDOK_PROJECT_HOME and mask the source location. Use CPU only.
Require a public CLI and Python review with matching identities and
no database changes, then an explicit application of that review.
Keep the binding of the checkout separate. Do not copy or delete files.

Check all run paths, complete product digests and interrupted training
checkpoints. Reject missing or damaged data, links, changed reviews,
active work and the wrong store. Check rollback halfway through a
multi-run update. The report must distinguish original product evidence
from self-described interrupted state. Keep the database and files
stationary during each pass. No restoration can infer missing logs or
an omitted save without an independent inventory.

Recheck both study archives from the public interfaces. Require the
original 16 run IDs, states, recorded arguments and product selections.
Require all four checkpoint identities, 83 matching repeated updates,
full quick verifier JSON and no remaining builds for both quick panels.
Verify another continuation with an isolated CPU trainer. Recheck the
archive checksum. Record elapsed time and scope without claiming a
speed advantage.

## Evidence on December 29, 2026

At 12ae59ab on Linux, Python 3.12 and PostgreSQL 16, cloned both
project bundles and restored each schema dump. The original archive
had SHA-256
`e29aa1fbf26727b53a8a29693ad9f84adf7444561fce05642628a66e5f942e54`
before and after the checks. A private mount namespace hid the
original storage directory. Each project had a new home. No GPU was
used. Follow the [recovery steps](../../research-projects.md#recover-recorded-runs-under-a-different-home).

| Project | Runs | Products | Run files | CLI preview | Apply |
| --- | ---: | ---: | ---: | ---: | ---: |
| Interrupted plume study | 3 | 1 | 33 | 0.777 s | 0.750 s via CLI |
| Complete quick rehearsal | 13 | 13 | 507 | 0.769 s | 0.023 s via Python |

These are single elapsed times. Each CLI command started an interpreter.
The Python process had just previewed the same files and could reuse
cached digests. The harness independently hashed every copied run file
before and after application and again after verification. All matched.

For both projects CLI and Python previews were identical. The run,
product and project state rows stayed unchanged after preview. Application
changed only the directory columns across the recorded runs and products.
The project binding stayed unchanged. Reusing the interrupted study's
review on a second database restored from the same dump failed and all
three run paths stayed at the original locations.

Rebound the cloned checkouts separately. The two full checkpoint reports
agreed with their saved versions. All four original identities matched.
The overlap from updates 2,501 through 2,583 matched byte for byte.
The quick verifier returned the entire original JSON. Both panel plans
showed zero builds, zero blocked steps and zero setup. This demonstrates
same-host relocation of archived runs. It does not complete the
interrupted GPU training or measure recovery on another computer.

### Repeat the check

Use a fresh disposable database and home. The unit tests include an
actual CPU continuation after detaching the old home, stale reviews,
pending approval, linked and damaged files, a missing selected parent
checkpoint, and rollback after the first run path change.

```sh
PYTHONPATH=.:tests python -m unittest -v test_tuldok_relocate_runs
```

For each retained copy, compare the preview with Python before applying.
After checkout rebind, compare run IDs and states with the original
inventory. For the interrupted study, repeat both checkpoint checks.
For the complete rehearsal, repeat the verifier and plans.

```sh
tu run "$STUDY/project" 84830634 --verify-checkpoints --json
tu run "$STUDY/project" 9dbf8d65 --verify-checkpoints --json
python examples/plume-world/verify.py "$QUICK"
tu plan "$QUICK/project" benchmarks/plume-validation --json
tu plan "$QUICK/project" benchmarks/plume-final --json
```

All nine relocation tests passed. A separate run passed all 130 tests
from the following modules on the same isolated PostgreSQL service.

```sh
PYTHONPATH=.:tests python -m unittest -v test_tuldok_project_v1 test_tuldok_project_cli \
  test_tuldok_project_adoption test_tuldok_project_saved_products test_tuldok_project_store
```

A temporary integration checkout also included the pending changes at
461ad1ba, 13fa0a69, d8a0d711, ed4a55f4, 4af53702, 5b5124f2 and fb0bc061.
All 16 relocation, path and preview cases passed there. On the second
restored database, the location check flagged all four paths before the
move and none after applying that database's own review. The verified
checkpoints showed gaps of 170 and 670 steps. The private plume archive
retains the test harness, original reports, commands and logs under
relocate-runs. The original project databases and homes remain in place.
