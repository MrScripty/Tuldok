# R20 · Which experiment receives the next commit after recovery?

## Checks fixed before implementation

A new experimental branch often has the same tip as the control. Check
the symbolic branch before and after recovery. Preserving every object
and branch name can still put the next edit on the wrong line of work.
Use the backup, relocation, map restore and recovery changes together.
Keep mapped studies without an active branch record compatible. Test
old receipts, detached HEAD, an inconsistent branch selection and a
branch change during backup without a commit change.

Use private copies of the three B37 CPU projects. Recover their current
eleven runs each into independent storage, then start an experiment
branch sharing its tip with two controls including study. Save and
recover again with the original storage, source checkouts and database
files hidden. Compare every local branch and tag, active branch,
run IDs, commits, file locations, weights, data, scores and samples.
Before the next edit require an empty build plan. Commit a change
ranking three validation cases. Require only the experiment branch to
advance, exactly one new evaluation and no data or fit changes. Compare
against a direct call on the same recovered inputs. Repeat the backup
and recovery after the edit. Keep original projects untouched.

Use an isolated PostgreSQL 16 service, Linux, one math thread, hidden
CUDA and a 4 GiB ceiling. These checks concern correctness only.

## December 29 result

Local integration e937cfb1 combined abe4c5a3, 1fc4122d, 05fa1d04,
a83ddd66 and a5c1a5fa. On the unmodified integration, recovering
plume-world preserved all 11 runs and every branch and tag tip, but
opened `study` instead of `trial/ランキング-3`. Four tests failed,
including a same-tip switch during backup.

The receipt now covers the branch name or an explicit detached HEAD.
Backup checks its tip in the saved bundle and checks the active name
again before publication. Recovery checks the selection before SQL
import. A legacy receipt leaves the active branch unknown. Use the
previous fallback and warn the user before editing. New receipts
require the updated verifier.

### Experiment

Used Python 3.12.3, torch 2.14.0+cpu, PostgreSQL 16.15 and Git with
a 4 GiB cgroup, swap disabled, CPU affinity 6 and 8, hidden CUDA,
one math thread and a socket-only database. Imported the private
B37 history into a temporary database. Backed up each original project
with the old client. In a new database recovered each, created a second
control branch called study, tagged the original result and switched to
the trial branch. All three tips were equal. Backed up again.

Recovered those copies in a separate database under Linux mount and
network namespaces. Hid the B37 folder, previous checkouts, previous
product stores, database files and original archives. Matched the 33
run IDs, states, commit IDs and references. Read the recovered data,
weights, checkpoints, training traces and nine validation panels per
study. Every recorded result matched. All initial plans needed zero
builds. Changed only the ranking count from eight to three and ran
`tu build PROJECT benchmarks/validation --targets-only --yes`.
Compared each panel with a direct Python evaluation of the same files.

| Study | Both controls | Active branch after edit | Observations checked in new ranking |
| --- | --- | --- | ---: |
| Byte decoder | a864c414bc | 6c148bb561 | 32 |
| Character flow | 0678b05786 | 7dfbd77717 | 70 |
| Plume world | e233278942 | 71bff38dba | 72 |

Only the intended branch advanced. Each study ran one new evaluator.
The source and fit IDs, file identities, tag and both controls stayed
fixed. All scores, samples and rankings matched. Saved the projects
again. Recovered all 36 runs under new paths with both earlier sets
of checkouts and products hidden. Verified the same content and found
zero pending steps. One additional isolated profile repeated recovery,
branch selection and planning using the retained client with both
development checkouts hidden.

The first namespace had no writable system temporary directory and
the decoder evaluator failed. Gave the namespace a private /tmp and
repeated from fresh storage. The first standalone client recovered
the decoder, then failed to open a Python project session without
gateway_discovery. Included the top-level Python modules and extension
support before repeating all three. This same-disk test uses installed
dependencies and an existing local database service. It does not
measure install time or recovery after physical disk failure.

### Verification

The combined suite passed 79 tests. After covering a detached commit
with no matching branch and adding the legacy receipt warning, the
recovery suite passed all 16 tests. Ruff passed on changed Python files.

```sh
PYTHONPATH=.:tests python -m unittest -v test_tuldok_recover_project \
  test_tuldok_project_backup test_tuldok_relocate_runs test_tuldok_restore_study \
  test_tuldok_project_v1 test_tuldok_project_cli
```

The private branch-recovery-2026-12-29 archive holds the receipts,
branch and tag inventories, comparison scripts, original control
identities, direct outputs, verified backups, client and test logs.
