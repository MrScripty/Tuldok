# R16 · Does a successful check use the restored files?

At ee3cb785 an isolated copy of the interrupted plume project reported
two verified checkpoints on attempt 9dbf8d65 after changing the project
home and opening the new checkout with --rebind. The run directory in
the response still pointed to the original. Hiding the original from
the same process made the request fail. Rebinding the checkout leaves
absolute product and run locations intact.

## Test before attempting a repair

Use the frozen interruption archive and its recorded SHA-256. Restore
the completed quick rehearsal and interrupted GPU study into a separate
PostgreSQL 16 database and two new Git checkouts at new paths. Mask the
original study directories in a private mount namespace. Keep CUDA
hidden. Run no training. Retain the original environments separately.

Test whether changing only the stored run and product directories in
the disposable database suffices. Reject a changed product before
writing. Require all successful product digests to agree, all four
checkpoints to verify with their original identities and 83 repeated
updates to match exactly. Check run IDs, states and original arguments.
Repeat the quick study verifier, compare its whole result and require
zero builds for validation and final evaluation. Check the copied
checkpoint reader with a deliberately damaged duplicate. Keep the
archive and original database untouched. Record limits before proposing
a general migration interface.

## Product check to add

Expose a read-only storage location check in tu doctor, by explicit
request for one valid project. Count run and product directories.
Fail if history is absent, unreadable, stored elsewhere, missing or
linked below the configured home. Keep ordinary installation checks
independent. Check a genuine mixed-home history, a missing product
and an external symlink, both private restores before and after the
database experiment, and a copy with no run rows. Do not print paths
or credentials, bind a project, migrate the schema or hash payloads.

## Results on December 29, 2026

The S6 archive matched its saved SHA-256
`e29aa1fbf26727b53a8a29693ad9f84adf7444561fce05642628a66e5f942e54`.
Cloned the Git bundles at 2fd2dcdc for quick and d5d9077f for study.
Restored quick/history.dump and study/after-contention.dump into
private databases. The process could access the extracted files and
CPU environment. An empty filesystem covered the original archive
directory inside the test namespace.

| Archive | Recorded runs | Products | Outside before | Outside after |
| --- | ---: | ---: | ---: | ---: |
| Completed CPU rehearsal | 13 | 13 | 26 | 0 |
| Interrupted GPU study | 3 | 1 | 4 | 0 |

With each copy's products directory selected, the new check exited 1
on both unmodified database restores and 0 on both experimental
repairs. The earlier misleading success with the original mounted was
a separate check of the interrupted training record. The new check
also rejects a split home when all files are online.

In the disposable copy only, matched every recorded directory to its
old project ID and run ID, checked each new product tree against the
saved digest and compared both checkpoint audits with the archived
reports. A changed byte in scenes.json and a changed byte in the
3,500-step payload each prevented the corresponding update. After
restoring the bytes, changed only the run directory and product
directory columns in one transaction per project. The project store
handled the checkout rebind separately. The first harness held a read
transaction while reopening the project. It timed out. Closed the
transaction and repeated both restores in a fresh database.

All 16 IDs, states and original command arguments survived. Both
checkpoint reports matched, including all four checkpoint identities.
The two traces matched byte for byte over updates 2,501 through 2,583.
The completed rehearsal reproduced the entire saved verifier response.
The validation and final plans each required zero builds, zero setup
and zero blocked steps. The private plume archive retains the checks
under relocation-evidence.

### Repeat the read-only checks

Use the isolated database for the relevant copy. Use the completed
rehearsal for the verifier and plans. Use the interrupted project
for the two run checks. In each case set PROJECT to the project
folder inside the cloned repository.

```sh
tu doctor "$PROJECT" --check-run-paths --json
python examples/plume-world/verify.py "$(dirname "$PROJECT")"
tu plan "$PROJECT" benchmarks/plume-validation --json
tu plan "$PROJECT" benchmarks/plume-final --json
tu run "$PROJECT" 84830634 --verify-checkpoints --json
tu run "$PROJECT" 9dbf8d65 --verify-checkpoints --json
```

The location check reads the project schema in a read-only transaction.
It does not prove that a directory contains all its original files,
that a disk is independent or that Python environments were preserved.
The study had no live workers. Its trusted, known-layout database
experiment leaves a general migration tool, other storage layouts
and recovery on another machine open.

### Software checks

On Python 3.12 with local application and CPU wheels in
TULDOK_TEST_WHEELS and a disposable PostgreSQL 16 cluster, all 13 tests
passed. The offline installation checked all eight runs through the
installed command. CUDA was hidden.

```sh
PYTHONPATH=.:tests python -m unittest -v test_tuldok_run_paths test_tuldok_research_profile
```
