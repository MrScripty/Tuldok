# R39 · Check and review the newest checkpoint in one request

## Before implementation

At 48b9a5f0 an interrupted committed training run has two paths.
Selecting a step with --continue-at reads metadata only. Checking
payloads first uses a separate --verify-checkpoints request which
can hash up to eight slots. For someone who wants the highest
published step of a specific run, check just that file and bind its
full verified identity to a normal review. Never fall back to a lower
step or fresh training. Preserve explicit approval, selection of an
older step, the optional original commit and checks during staging.

Exercise a stopped multi-save trainer, corruption including same-size
replacement, missing or unfinished writes, wrong run, ambiguous or
conflicting choices, byte limits, later publication and changed
state after review. A failed check must leave no review and no new
attempt. Check that the project is closed during payload reads.

Recover a private copy of the trusted B48 decoder handoff and connect
its CPU interpreter in isolated storage. Starting from the interrupted
run ID and its recorded commit, compare a checked, saved review using
the old two commands and the new one. Require identical saved reviews,
no changes to run history and the original identity in every pair.
Use one warmup pair then twelve pairs, alternating first method,
beginning with the two-command route after warmup. Time CLI launch
through parsing the review file. Keep every observation. Report
medians and ranges, with 10% lower median elapsed time as the target.
This compares Tuldok workflows. It cannot establish an advantage
over external tools or measure time to resume training.

Use private PostgreSQL 16 on a Unix socket, hidden CUDA, one math
thread, two logical CPUs and a 4 GiB client memory limit. No real
training or network access required for the decoder comparison.

## Review results on December 30

The [launch record](r39-times.jsonl) contains a warmup at pair zero
and twelve measured pairs. Each method hashed one 606,915,037-byte
payload. From the B48 handoff, select the cancelled decoder run,
commit da453d7a and checkpoint at step 24. Run Python 3.12.3 on
logical CPUs 10 and 12 with PostgreSQL 16. Use --json throughout.

* At 48b9a5f0 use run with --verify-checkpoints. Pass its reference
  and full run, verified step and identity to plan with --continue-from.
* At d25e0754 use plan with --check-latest and the same run.
* In both cases pass --parent-commit with the full ID and --save-review
  with a fresh private file. Parse the responses and review as JSON.

All 26 files matched byte for byte. The four original run records
stayed unchanged. The single request took 1.281 s by median
(0.925–6.233) against 2.025 s (1.756–8.250). Median elapsed time fell
36.7%, or 34.5% when the older route ran first and 38.8% in the
opposite order. The single request won 11 of 12 pairs. Median paired
time saved was 0.671 s. The machine was shared with other processes,
including tests on separate CPUs. These are repeated launches with
one checkpoint, without a cold filesystem requirement.

## Additional acceptance check before running the saved review

Execute the last single-request review in the recovered copy only.
Use the archived trainer at the parent commit, the same CPU environment,
one training thread, the recipe's 1.6 GB disk and 0.1666 hour limits
and a 4 GiB memory scope. Require confirmation of the exact selection,
all 22 updates from 25 through 46 equal to the uninterrupted B48
control, identical final model tensors, unchanged original checkpoint
and unchanged current product selection. Keep this separate from
the review timings. Preserve the new run in a private backup.

## Full decoder continuation

At 747cd949 the review from pair 12 initially failed before a new
attempt could start. So did a previously saved review made with the
older command. Both commands gave a generic runtime mismatch. The
new process inherited USER, LOGNAME and LC_ALL and a different HOME.
Matching the trusted original process in a private mount namespace
allowed the same review to run. An empty private directory at the
original HOME path protected the original archive. The comparison
and approval checks remained active.

The recipe specifies 46 timed updates. My initial acceptance count
omitted its two warmup updates. The uninterrupted control has 48.
All **24** resumed records from 25 through 48 matched the control
exactly, including offsets, loss, gradient norm and learning rate.
All 132 tensors with 50,563,072 values matched byte for byte.
The trainer confirmed step 24. The first observed step beyond the
parent's last log at 26 was 27, at 8.729 seconds from staging start.
The current products were unchanged, the parent payload still verified
and a new private backup verified with five runs and one checkpoint.
This CPU check uses the short-context B48 configuration.

The private latest-checkpoint-2026-12-30 archive contains the original
and revised command records, clocks, saved reviews, comparison script,
verification programs, receipt and recovery backup. For trusted local
data only. Use the original and current checkouts with separate
PYTHONPATH values. Recover the B48 handoff into fresh storage with
its independently held digest. Restore the same trusted environment
and connect the recorded interpreter before using a saved review.

## Regression checks

A first version changed a helper copied into training projects.
Decoder source checks caught that change. The final implementation
uses the existing inventory lock and payload check from the project
reader and preserves the exact trainer files. The original 80-column
help on 48b9a5f0 also exceeded the existing byte limit. Shorter
descriptions brought it from 10,283 to 10,077 bytes.

With CPU PyTorch, hidden CUDA and a disposable PostgreSQL 16 database,
131 checks passed. The two deferred tests also passed separately on the
[private disk volume](plan.md#r8-linux-verification). A temporary combined tree with
13 other branches passed 80 focused tests, including review and the
unchanged decoder source checks.

```sh
PYTHONPATH="$PWD:$PWD/tests" python -m unittest test_tuldok_project_continuation \
  test_tuldok_checkpoints test_checkpoint_audit test_tuldok_project_builds_commands.Prefixes \
  test_tuldok_project_cli.EntryGuide test_tuldok_decoder_benchmark test_checkpoint_intervals
```
