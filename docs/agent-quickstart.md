# Start from an ordinary script

Use a trusted Git repository and an [installed local profile](research-projects.md).
In an empty directory initialize Git, write and test your model in your
editor and choose a validation split. The examples use a script that
takes an output directory and writes cases.csv there. Keep final data
reserved. Use a new step name for each variant.

## Keep the command

Use the Tuldok interpreter with the app on PYTHONPATH. Supply the
installed scientific interpreter separately as CPU. From your Git root,
choose the CLI or Python form. Substitute your actual pinned packages.
No project code runs while adding the step.

```bash
tu() { python -m tuldok_project "$@"; }
tu script --package numpy=2.5.4 --output cases=cases.csv --seconds 60 \
    project baseline -- python fit.py '{output}' --baseline
```

```python
from tuldok_project import v1

step = v1.script("project", "baseline", ["python", "fit.py", "{output}", "--baseline"],
                 outputs={"cases": "cases.csv"}, packages={"numpy": "2.5.4"}, seconds=60)
print(step["definition"], step["notes"])
```

The first call creates a project subdirectory and CPU definition. The
Python version defaults to the app's major.minor. Set --python for a
different version. Literal entry points are inferred. List local imports
and configuration explicitly with repeated --source. Review paths,
package pins and generated definitions. Keep secrets, private paths and
data out of arguments and Git. An environment variable alone cannot
identify data for reuse. Check a fixed digest in code before consuming
local input or use a managed data step. To consume a named product use
`--input data=steps/prepare:archive` and pass `'{inputs.data}'`.
The Python equivalent is `inputs={"data": ("steps/prepare", "archive")}`.

## Review and run locally as owner

```bash
tu connect project cpu "$CPU"
git add fit.py project
git diff --cached
git commit -m "Define validation control"
tu plan project steps/baseline
tu build project steps/baseline
tu products project --json
tu runs project --json
```

Inspect the proposed command and dependencies before confirming.
Closed standard input declines work. An owner who has reviewed and
authorized that exact local build can pass --yes without a prompt.
Delegated agents should request work through the running workspace. The
launcher enforces a wall limit per step. Numerical thread variables
request one thread. They cannot constrain arbitrary code. Missing
forecasts are unknown. Use run details for measured time and bytes.
See [the folder contract](contracts/project-folder.md) for disk limits,
raw output, cancellation and the scoped agent workflow.

For another variant repeat script with a new name and the changed
command. The existing environment is reused. Preserve the control and
compare predictions on the same cases. Keep a second Git worktree for
edits during a long build. Use --scratch on build for exploratory
edits. Commit the selected inputs and plan and build that target with
--recover to replace exploratory evidence with a committed run. A
successful step alone says nothing about the scientific decision.

If adding a step fails, read status first. Correct missing sources and
retry. After an interrupted write review pending definitions, then save.
A conflict needs a deliberate comparison before choosing keep or discard.
No existing steps are overwritten by script. An empty manifest may remain
if the first definition fails. Review the [researcher walkthrough](researcher-quickstart.md)
to publish an assessed benchmark or export a Git bundle.

## Ask a running workspace

Use `v1.Project` only in an already trusted local profile. This is a
local program with your OS access. A delegated agent should use the
authenticated project_folder tools with inspect and execute grants.
Leave edit and cancel off unless required. The request is visible in
Train. The owner reviews and approves, declines or stops it there.
Keep the desktop worker open. Closing the Python client leaves the
request with the worker.

```python
import json
from pathlib import Path
import uuid
from tuldok_project import v1

print(v1.capabilities()["operations"]["request_build"])
# Use a private directory outside Git. Keep one receipt per decision.
receipt = Path.home() / "baseline-review.json"
with v1.Project("project", request=True) as project:
    if not receipt.exists():
        plan = project.plan("steps/baseline")
        print(plan["steps"], plan["notes"])
        if not plan["buildable"] or not plan["counts"]["build"]:
            raise SystemExit("Inspect blocked steps or current products first")
        with receipt.open("x") as stream:
            json.dump({"key": uuid.uuid4().hex, "plan": plan}, stream)
    saved = json.loads(receipt.read_text())
    request = project.submit(**saved)
    print(project.status(request["id"]))
```

Reopen with the same profile and receipt after a lost reply. For a
delegated agent use project.plan and project.request_build with the
resolved targets, review, recover flag and a fresh 32-character lowercase
hex client_key. Repeating those arguments returns the original request
even after it ended. Keys are scoped to project and agent identity in
that store. Local scripts share an identity. Protect the receipt and
never reuse it across profiles. Use project.build_request for details.
A changed review with the same key is refused. Use a new key only for
a new decision. This guarantee applies to explicit committed requests.
For scratch work use project.build_requests and inspect pending requests
before considering a retry. An empty local store has no request history.

Use `project.call("activity")` for audit, `project.call("progress", run=run_id)`
for logs and `project.cancel(request_id)` with cancel enabled to ask for
a stop. Inspect status until terminal. A new plan with recover=True
rebuilds exploratory dependencies of a named step or benchmark. Use
`project.compare(benchmark, subject, baseline, metric)` on local benchmark
cases and `project.call("assess", benchmark=benchmark)` to check Git
agreement separately from objectives. Save ordinary edits with
`project.call("save")` after reviewing status, with edit enabled. Only
the owner can publish an assessed summary.

See [script results and recovery](contracts/script-v1.md) for types,
limits and local export.

## Report from training without a database client

Make `tuldok_project.reporting_v1` importable by the scientific
interpreter, or copy the single reporting_v1.py module into your
repository and declare it with --source. It uses only the Python
standard library. Pass the run's fresh output directory into your script
with `{output}`. The following example reports training observations.
Use your model's own serializer to write weights.

```python
from tuldok_project.reporting_v1 import Reporter

def train(output, model, batches):
    report = Reporter(output)
    for step, batch in enumerate(batches, start=1):
        loss = float(model.update(batch))
        report.metrics(step, loss=loss)
        if step % 100 == 0:
            path = f"checkpoint-{step}.bin"
            model.save(output / path)
            report.checkpoint(step, path, loss=loss)
```

Use a single writer per trusted local run. Metrics appear in
training/metrics.jsonl with elapsed seconds. A checkpoint entry records
an existing relative file and its measurements. Declare final weights
and other products separately as outputs. Keep all model bytes local.

In an evaluator use the same reporter once to save small traces. Match
the case, group and metric names to the measurements. For example,
`report.predictions([dict(case="a", target=2, prediction=3, error=1)])`.
The 4 MiB limit applies to the whole predictions.json. Save larger
arrays as separate outputs. The reader checks the terminal metric
against the actual case measurement. A trace alone grants no verified
status. See [the file contract](contracts/project-folder.md) for grouped
and repeated cases.
