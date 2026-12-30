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
