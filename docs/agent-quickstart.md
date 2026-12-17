# Start from an ordinary script

Use an [installed profile](research-projects.md). Here `tu` runs
`python -m tuldok_project`. CPU is the absolute path to your trusted
Python interpreter. Only an authorized local operator should run the
build commands. [Delegated agents request work](#ask-a-running-workspace).
Use an interactive terminal for confirmation. Closed standard input
declines work. A declined trial leaves a saved step. See [how to retry](agent-workflows.md#get-a-validation-result).

**Received a project?** From its Git root, find the manifest with
`git ls-files '*tuldok.json'`. Replace `project` with its folder.
Run `tu saved-case project --summary` before connecting a database.
For a separate study add `--note NAME.md`. Read the claim and limits,
then run the printed preview. Keep `--view` to see the saved comparison.
If the summary is empty, follow the delivery's replay instructions.
A plain JSON receipt uses `tu resume project replay.json` without `--view`.

## Get a validation result

Copy [fit.py](../examples/first-trial/fit.py) into a new empty directory
and work there. This example fits two class centers to four invented
points. Predict whether scaling distances by the training ranges will
help. Review each command, inputs and limits before confirming.

```bash
tu trial --cpu "$CPU" --stdlib --seconds 60 --output cases=cases.csv project baseline -- python fit.py '{output}'
tu vary project baseline scaled --append=--scale
```

Use `--stdlib` only for scripts with no third-party requirements.
Older clients that require package pins cannot read this environment.
For NumPy use `--use numpy` instead. Read the validation counts and
inspect the logs. The second trial keeps
the original settings and adds one flag. Both use working files. For
your own script, see [packages, private data and imported code](agent-workflows.md#get-a-validation-result).
Keep final data reserved.

## Hand off a deterministic comparison

In the example directory initialize Git if needed. Review the staged
changes before committing. Leave private paths and generated products
out of Git. Rebuild from the commit and compare both CSVs to the trials.

```bash
git init
git add fit.py project
git diff --cached
git commit -m "Compare raw and scaled validation distances"
tu check-trials project steps/scaled --control steps/baseline --build --receipt replay.json
```

Stop on a difference. On a match, inspect where scaling lost a case
the baseline got right. The last two columns select the scaled and
baseline predictions in that order.

```bash
tu resume project replay.json --table scaled cases --compare baseline cases case truth prediction prediction --outcome regressed
```

This checks the files without launching jobs. Explain both gains and
losses. These five constructed cases cannot establish general accuracy.

## Pass the comparison to another researcher

Keep the reviewed receipt and a short finding in Git. Include the
question, prediction, evidence, limitations, next test and replay command.
A recipient can preview with `tu resume project replay.json`. For missing
work review the plan before adding `--build --connect cpu="$CPU"`.
For [a study on Overview](agent-workflows.md#pass-the-comparison-to-another-researcher)
carry a committed CSV view and controls from `table --save-review` to
`handoff --review`. [More replay options](agent-workflows.md#hand-off-a-deterministic-comparison).

## Review and run locally as owner

For existing steps use `tu build project steps/baseline`. To
[preview separately](agent-workflows.md#review-and-run-locally-as-owner)
use `plan --save-review` and `build --review` with a new private file.
A saved selection still requires approval.

## Ask a running workspace

Use `project.plan`, review the steps, then submit the selected targets
and review with a retry key through `project.request_build`. The owner
decides. [Python, status and recovery](agent-workflows.md#ask-a-running-workspace).

## Save a command without running it

[Declare a script](agent-workflows.md#save-a-command-without-running-it)
and commit the reviewed inputs before a build.

## Report from training without a database client

[Optional training events](agent-workflows.md#report-from-training-without-a-database-client)
can report metrics and files while your model runs.

### Inspect a paired prediction

[Compare CSVs and inspect one case](agent-workflows.md#inspect-a-paired-prediction).
