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
