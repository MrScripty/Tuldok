# R15 · How far behind is each recovery option?

## Before changing the reader

At ee3cb785, the restored plume continuation 9dbf8d65 reports the 83
logged steps between its parent and the checkpoint it used. Its own
verified saves at 3,500 and 3,000 show no distance from the last log.
Require a distinct preview before approval. Show each option in Train,
the latest in ordinary terminal output, and each intact save in the
explicit CLI and Python checks. Include the selected gap in plan notes.
Preserve the selection, approval scope and post-approval checks.

Read at most one bounded log tail per list of interrupted saves. Leave
live and completed runs alone. Cover incomplete lines, missing and
unusable evidence, a log earlier than the save, equality, a damaged
newer save and a changed log between review and staging. Verify the
workspace on a narrow screen. No gap can establish the time lost or
the number of optimizer updates when trainer logging is sparse.

On a private restoration of the S6 study database with CUDA hidden,
compare both attempts against a separate read of their full metric
files. Check all four steps and compare the predicted gap for the
originally chosen checkpoint to the actual overlapping trace. Require
unchanged run IDs, states and checkpoint bytes. Do not launch a trainer
in that study.

## Plume evidence on December 29, 2026

Restored after-contention.dump to an isolated PostgreSQL 16 database.
Ran the following with Python 3.12 and CUDA hidden for each run prefix
below. Both CLI reports agreed with the Python check on the gap for
each save. The CLI check and v1.verify_checkpoints returned identical
objects.

```sh
tu run "$project" "$run" --json
tu run "$project" "$run" --verify-checkpoints --json
tu run "$project" "$run"
tu run "$project" "$run" --verify-checkpoints
```

| Attempt | Last complete metric | Checkpoint | Preview | Later trace rows |
| --- | ---: | ---: | ---: | ---: |
| 84830634 | 2583 | 2000 | 583 | 583 |
| 84830634 | 2583 | 2500 | 83 | 83 |
| 9dbf8d65 | 3670 | 3000 | 670 | 670 |
| 9dbf8d65 | 3670 | 3500 | 170 | 170 |

Read every line of training/metrics.jsonl and trace.jsonl independently.
Both had the same contiguous steps within each attempt. The continuation
from 2,500 repeated exactly the predicted 83 steps. The overlapping
trace rows matched byte for byte. The other three gaps describe past
logs only. No additional training ran here. The three study run IDs
and states and SHA-256 digests of all eight checkpoint files were
unchanged. The original attempts remain cancelled and failed.

## Reader and approval checks

With the checkout and tests on PYTHONPATH, use disposable PostgreSQL
and repeat the two private volume tests under the R8 procedure.

```sh
python -m unittest -v test_tuldok_project_continuation test_checkpoint_audit \
  test_tuldok_project_training test_tuldok_restarts
node tests/browser_project_workspace_training.cjs
```

At de1bf13a the 84 Python cases included two skips for private volumes
and one old response expectation. The service fixture saves at step
5 and logs through 9. At 56b7f85d the expectation includes that gap
of four. The 37 cases from training, checkpoint audit and restarts
passed on rerun. Both private tests passed on an isolated 8 MiB tmpfs.
Chromium showed the two-step gap at 390 pixels before approval and
after reloading the original-code plan. The continued job confirmed
restoration. The wider browser checks passed at 390 and 1440 pixels.

A temporary integration tree included the five pending changes at
461ad1ba, 13fa0a69, d8a0d711, ed4a55f4 and 4af53702. All 73 GPU guard,
training, preview and damaged-save checks passed with CUDA hidden.
The private plume archive retains the checker, listings, test logs
and browser evidence under checkpoint-preview.
