# A58 · Find the failed first attempt in Train

On 30 December the training fixture showed five models to build in
the status strip, a failed first attempt in Planned, and zero of 15
models to build below it. The empty message said no model had failed.
The section counted only rebuilds. The model also lacked the ID of
the failed run, so finding its checkpoints required searching Runs.

Use the latest attempt for that recipe from the existing status read.
Keep the published product ID separate. Include first builds in the
total and say how many are in Planned. Keep draft, running and rebuild
rows in their original sections.

## Verification

On the branch from 85bc5418 the Python and adapter checks first failed
on the missing ID. With the change, 132 Python and 19 Node tests passed.
The training browser check at 390 and 1440 pixels showed five of 15
with five in Planned. Inspect failure opened the exact parent run and
its checkpoint selector. The run list was unchanged until an explicit
request. The actions check covered permissions, cancellation and
branching. This was an automated CPU exercise. The fixture had ten
runs and did not exercise a project with hundreds of attempts.

Use disposable PostgreSQL 16 databases, a CPU Python environment on
PATH and the repository's browser test dependencies.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
python -m unittest test_tuldok_project_workspace test_tuldok_project_builds
node --test tests/test_workspace_reads.cjs tests/test_workspace_approval_summary.cjs
node tests/browser_project_workspace_training.cjs
node tests/browser_project_workspace_actions.cjs
```
