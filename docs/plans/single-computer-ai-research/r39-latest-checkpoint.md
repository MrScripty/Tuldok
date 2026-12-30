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
