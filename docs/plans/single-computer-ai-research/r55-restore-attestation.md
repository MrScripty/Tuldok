# R55 · Can a score still show a verified restore after its confirmation disappears?

## Protocol before testing

The [score check](r44-score-checkpoints.md) validates selected state
files and uses database restoration reports. The [restart trace
reader](r52-confirmations.md) also checks the trainer's retained
confirmation. Start with a validation score and ask whether both
the selected state and the child's confirmation still agree with
the history. Keep the recorded status visible even when a file
is missing. Do not deserialize state or start training.

Recover all three [R21](r21-measured-stop.md) backups to private
storage, verifying the pinned digests. With CUDA hidden, check the
originals, remove each child's continuation.json in turn and check
again. Try a different step, a symbolic link and replacement with
an identical copy during the state check. Repair after each test.
Require the original run, child, step, identity and size, a refusal
for every intervention, successful recovery and unchanged histories.
Test two stops, unrecorded history and the CLI separately.

Use the [R44](r44_restore.py) direct reader and published answers.
Compare clean reads from d7ec7b7c, the updated reader and direct
Python with a single known topology. Start each method with only
the project and score ID. Include opening, lookup and hashing.
The older and direct methods omit live confirmation checks.
Run in a persistent Python process with one allowed CPU, 4 GiB,
no swap and warm filesystem caches. Warm each method once and
repeat every order twice. Report all 12 rounds per study. Flag
median slowdowns over 10% against the older reader. Require 10%
less elapsed time than the fastest control for a competitive win.
Retain the stricter integrity requirement regardless of timing.

## Results on 1 January 2027

The original reader returned `verified` in all 12 interventions.
The revised reader returned `incomplete` in all 12. In each study
the missing, mismatched and linked files showed `unavailable`.
Replacing the file with identical contents during verification
showed `changed`. Every repair recovered `verified`. The checkpoint
bytes remained valid, the historical reports remained confirmed and
the three run listings matched their original bytes after the checks.

The [updated contract](../../contracts/project-folder.md#verify-the-selected-checkpoints-behind-a-result)
distinguishes these observations. A match checks the child file
against the selected run, identity and step. It cannot prove that
the trainer actually resumed every part of its internal state.

Median milliseconds from [all orders](r55-times.jsonl) on an
Intel Core Ultra 9 275HX, logical CPU 4, Python 3.12 and PostgreSQL 16.

| Project | Original | With confirmation | Direct | Change vs original |
| --- | ---: | ---: | ---: | ---: |
| Byte decoder | 325.56 | 325.74 | 306.35 | +0.06% |
| Character flow | 26.86 | 27.39 | 13.61 | +1.99% |
| Plume | 17.46 | 18.02 | 5.25 | +3.22% |

All 117 answers including warmups matched the published R44 records.
No median crossed the slowdown threshold. Direct Python remained
faster in every study. The trial cannot distinguish small effects from
host variation. A separate profile attributed 212 of 306 ms across
15 warm plume reads to checking for leftover processes.

## Reproduction

Follow [R44](r44-score-checkpoints.md) for private recovery, run
listings and environment. Put a clean d7ec7b7c checkout at BEFORE.
The [runner](r55_timing.py) swaps only the restoration module for
the original path. Both use identical project and state readers.

```sh
systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
  taskset -c 4 python docs/plans/single-computer-ai-research/r55_timing.py "$ROOT" "$BEFORE"
python -m unittest test_tuldok_project_continuation test_restart_trace \
  test_checkpoint_audit test_tuldok_checkpoints test_tuldok_project_cli.EntryGuide \
  test_tuldok_project_builds_commands
```

The private restore-attestation-2027-01-01 archive retains the fault
harness, original and updated observations, three backup pins, complete
timings and logs. The first private-volume run could not connect to
PostgreSQL because the namespace changed the default database role.
Explicitly setting PGUSER to the original user before entering the
namespace let both [disk tests](plan.md#r8-linux-verification) pass.

The regular suite passed 141 checks and skipped those two private
volume cases. Ruff passed on all five changed Python files.
