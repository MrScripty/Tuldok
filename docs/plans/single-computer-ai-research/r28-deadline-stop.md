# R28 · Save before the training time limit

## Protocol before implementation

At 1ba01ec0 a committed trainer can respond to a manual checkpoint
stop. An unattended run at its wall limit has no such warning. Add
a recipe option to request a checkpoint with a specified number of
seconds remaining. Keep the existing timeout, disk, GPU and cancel
paths. Require a matching registration, a verified save and an
explicit continuation review. Reject invalid margins and scratch
use. Show the setting in the plan and workspace. Leave unconfigured
recipes unchanged. Test a trainer that ignores the request.

On a private PostgreSQL 16 instance use the R21 plume CPU profile
at seed 17 with one training thread, CUDA hidden and a 5 GiB memory
ceiling. Use the same committed recipe across attempts. Request
a checkpoint through the launcher alone. Keep missed attempts and
review any further stops. Require no product on a verified stop,
the correct next update, identical combined traces, model tensors
and validation results against an uninterrupted direct control,
and no extra build after recovery. Record observed time and work.
This is a controlled interruption, with no expected speed advantage.

## Results on 30 December 2026

The [recipe setting](../../contracts/project-folder.md#reserve-time-to-save-before-timeout)
requested a stop 14 seconds after launch. Both runs used a 19-second
wall limit and five seconds for the final update, save and exit.
The launcher measured the following durations. Each row is one
interrupted fit and one reviewed continuation on the same computer.

| CPU | Parent seconds | Stop step | Next step | Child seconds | Final step |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4 | 14.614 | 673 | 674 | 10.618 | 1,200 |
| 10 | 14.629 | 611 | 612 | 12.558 | 1,200 |

In both cases the previous periodic checkpoint was step 600. The
additional saves covered another 73 and 11 updates, respectively.
Neither continuation repeated a logged update. Under varying host
load, equal time budgets did not imply equal work. The second run
also included a change to bound each scheduled wait by the remaining
wall time. These runs cannot establish a speed advantage or predict
a stop step in advance.

The parent exited with status 75 and no fit product. Each child
confirmed the reviewed identity and completed the run. Concatenated
traces were byte-identical to uninterrupted direct CPU PyTorch on
each repetition. All final tensors and 72 validation observations
agreed. The canonical trace digest (parsed records in order) was
`500657225db3add34cd0ff36bbcfca8727d50229125bf8a82dcc6085c4f26819`.
The verification used [B1](../../../scripts/benchmark_research.py)
for data, weights, trace, scores, ranking and artifact digests.
After restoring the history dump to a fresh database, all four
parent checkpoints verified and neither project needed another build.
The run directories stayed in place.

The budget reader now separates estimated work before the checkpoint
request from the hard limit. On the second child it reported the
14-second request but withheld capacity. Its 589 updates included
no periodic checkpoint from which to estimate save cost. A controlled
pilot with known costs yielded 40 units before the request and 60
by the hard limit. Disk and smaller user budgets can reduce capacity
further. No CPU result verifies GPU shutdown latency, an abrupt kill
or a trainer that cannot serialize its full state.

## Reproduction

Use the CPU interpreter and local socket from the
[R21 procedure](r21-measured-stop.md). Set a fresh destination
outside Git. Each [replay](r28_replay.py) stores two Git projects,
run directories, reviews and logs. The harness reviews the exact
step and identity before each continuation, with at most five attempts.
It fails if the trainer finishes before the first warning. Save a
private PostgreSQL dump alongside the studies. Keep project paths
and all run details out of the public repository.

```bash
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
systemd-run --user --scope --quiet -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 4 \
  python docs/plans/single-computer-ai-research/r28_replay.py "$DEST"
```

Run tests on a separate disposable PostgreSQL instance. The first
pass exposed inconsistent shared run schemas. All four now declare
the same fields. Definition checks restrict the margin to recipes.
The [private disk tests](plan.md#r8-linux-verification) ran on their
own 8 MiB temporary volume. Chromium checked the recipe editor, plan
and budget forecasts, including narrow and desktop training views.

```bash
python -m unittest -v test_tuldok_checkpoint_stop test_tuldok_project_launcher \
  test_tuldok_project_sweeps test_tuldok_project_work_budget
python -m unittest -v test_tuldok_project_check test_tuldok_project_plan \
  test_tuldok_project_builds_commands test_tuldok_project_build_requests \
  test_tuldok_project_builds test_tuldok_project_continuation
node tests/browser_project_workspace_actions.cjs
node tests/browser_project_workspace_training.cjs
```
