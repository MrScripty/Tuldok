# Start from an ordinary script

**Returning to a study?** Choose the entry for your interface.
These reads show the author's account. [Check the selected evidence](contracts/script-v1.md#open-a-project-with-its-research-question)
before relying on the finding.

| Interface | Start here | What you get |
| --- | --- | --- |
| Local CLI | `tu saved-case project --summary` | Saved decision and check instructions, even offline |
| Python with an open project | `project.call("summary", research={})` | Project counts and the selected research note |
| [MCP research tools](contracts/project-folder.md#start-with-research-tools) | `project_summary` with `{"research":{}}` | Same project operation with the caller's permissions |

For a validation study, pass the selection from the summary to
[check the evidence](contracts/script-v1.md#check-a-study-with-a-concise-receipt).
Use the structured fields for automation. Check file coverage and
run identity separately. Identical bytes can come from a new run.

For a project without a saved decision, try `tu experiment-notes project`
for committed reports. To inspect pending work, use `tu plan project steps/NAME`.
`tu status project` reports edits. For a running build request in
Python use `project.request_status(request)` for a short update or
`project.status(request)` for details.

For a saved matrix, check that a build will still match the study
with `tu matrix project design.json --plan` or
[`v1.matrix(folder, design, plan=True)`](contracts/script-v1.md#check-a-generated-matrix-before-building).
Use `--report` after the build.

**Training interrupted?** To check the highest published step of a
stopped run and pin a review outside the project, use
`tu plan project --check-latest RUN --save-review /private/path/review.json`.
Read the step, identity and logged gap before approving anything. A
failed check stops there. Inspect older saves with
`tu run project RUN --verify-checkpoints`. To
[preview a specific step](contracts/project-folder.md#continuing-training-from-a-checkpoint)
from metadata, use `tu plan project --continue-at RUN STEP`.
If restoration failed, inspect the earlier attempt shown by `tu run`.
`tu resume` checks a research receipt. It never selects a training checkpoint.

**Investigating a score after resuming training?** Use
`tu run project SCORE_RUN --verify-restores --json` to
[check the selected files](contracts/project-folder.md#verify-the-selected-checkpoints-behind-a-result).
Look at `restore_check.status`. An empty history provides no checkpoint evidence.
To [compare logged updates](contracts/project-folder.md#find-the-first-difference-after-a-restart)
against an uninterrupted 48-step control, use
`tu run project SCORE_RUN --check-trace control.jsonl 48 --json`.
Read `score.fit` and `first_retained_mismatch`. A discarded update
can differ even when all retained updates match.

**Bringing a script?** [Choose between an exploratory trial and a committed build](#choose-the-route-before-the-next-run).

Use the [private launcher](research-projects.md#install-a-private-research-profile)
to run `tu` from your own research directory. Run `tu doctor` to check
the installation. With a manually configured source checkout, read
`tu` as `python -m tuldok_project`.

Investigating a failed build in an existing project? Start with
`tu decision-review project recipes/NAME --json` for training or
`tu decision-review project steps/NAME --json` for a step. A previous
result can survive a failed retry. Use the [two run IDs](contracts/script-v1.md#diagnose-a-failed-retry)
to tell which run produced it and which attempt needs attention.

## Before connecting a database

Use an installed setup or make the Tuldok source checkout importable from
your research directory, for example through your existing `PYTHONPATH`.
Keep the project-format Python dependencies installed, including JSON Schema.
The reads below do not need PostgreSQL's Python driver. The normal full installation still
includes that driver; this is not a separate lightweight package.

From the directory containing your existing `fit.py`:

```bash
tu new project --name "My investigation" --code-root .. --json
tu check project --json
tu sources . -- python fit.py
```

`new` creates the manifest without changing your script. `check` validates
project files. For `sources`, substitute your unchanged original command
after `--`. Keep any further `--` arguments in place. For example,
`tu sources . -- python fit.py -- --help` preserves both arguments after
`fit.py`. The same rule applies to `script` and `trial`.

`sources` suggests local imports without running the script or opening
its data. Review the uncertainty notes and suggested paths before saving
anything. [Source review and configured trials](agent-workflows.md#get-a-validation-result).

If `project` is nonempty, `new` refuses to overwrite it. Use its manifest
folder, or deliberately choose a new empty destination. If source preview
refuses a missing entry, correct its path or flags and repeat the preview;
no script rewrite or project reset is needed.

To inspect the exact declaration before saving or connecting anything:

```bash
tu script --preview --stdlib --output cases=cases.csv project baseline -- python fit.py '{output}'
```

Use `--stdlib` only for code that needs no third-party packages. The preview
preserves the argument array, checks the definition and local source paths,
and reports the requested environment. It creates no project or step and
checks neither project dependencies nor installed packages. It is not a plan
or approval. Use [the normal save and review flow](agent-workflows.md#save-a-command-without-running-it)
when ready.

## Capture an existing Python environment

If your script already works in a trusted virtual environment, you can
skip the separate source review and manual package list. After `tu new`,
set `CPU` to the absolute path of that environment's Python. This
example uses [fit.py](../examples/first-trial/fit.py), which takes
an output directory, accepts `--scale` and writes `cases.csv`.

```bash
draft=$(mktemp)
tu capture --interpreter "$CPU" --seconds 60 --output cases=cases.csv \
  project captured -- python fit.py '{output}' --scale > "$draft"
cat "$draft"
```

To use the browser, open **Overview → Import captured script**.
Choose the JSON file or paste its contents. Check the argument list,
source files, runtime and package pins against the working project.
**Keep script** stages the definition and any new environment together.
**Save** writes the edits. Commit the code and definitions in Git,
connect the interpreter in Train and review the plan for
`steps/captured`. [How capture review works](contracts/project-folder.md#review-a-captured-script).
Use one path per new name. If you keep the script here, skip the
command-line creation steps below.

Capture runs the selected interpreter to read package metadata with
CUDA hidden. It does not run your script. Check the command, sources,
package versions and notes. Keep secrets out of arguments. Pass
`--source settings.yaml` for an extra configuration file, or
`--use PACKAGE` for a plugin loaded at runtime. Repeat capture if
anything looks wrong. [Import matching and corrections](contracts/script-v1.md#capture-a-script-in-a-trusted-environment).

With a [configured local profile](#connect-before-requesting-work),
choose one path. To try the working files, save the reviewed step and
check the same interpreter in one command. Inspect the command, limits
and sources at the prompt. Declining keeps the definition.

```bash
tu trial --cpu "$CPU" project --from-preview "$draft"
```

After a successful trial, commit the reviewed code, manifest, step
and environment. Then compare the committed rebuild with the trial.

```bash
tu check-trials project steps/captured --build
```

To save and inspect the plan without trying the script, use this
sequence instead of the trial. Both paths create a new step once.

```bash
tu script project --from-preview "$draft"
tu connect project cpu "$CPU"
tu plan project steps/captured --scratch
```

For an already saved step, use `tu build project steps/captured --scratch`
to try the working files. For a recorded result, commit first and use
`tu build project steps/captured`. Keep the temporary preview outside Git.
See [trying a preview](contracts/script-v1.md#try-a-reviewed-preview)
for CUDA, file pins and Python.

## Estimate a night's training from a pilot

Time a representative stretch after warmup using
[`WorkMeter`](contracts/project-folder.md#measured-training-budgets).
Use a unit that stays meaningful across batch sizes. For a language
model, count tokens that contribute to the loss. Put data loading inside
the step so it counts toward elapsed time.

```python
from tuldok_log import WorkMeter

meter = WorkMeter("decoder-v1", "tokens", batch_size=8, context_length=96,
                  precision="fp32")
for _ in range(160):
    with meter.step() as step:
        batch = next(batches)
        step.compute(batch.valid_tokens)
        train_step(batch)
meter.publish()
```

For asynchronous GPU work, pass a synchronization callback such as
`synchronize=torch.cuda.synchronize`. This waits after each measured
step and can change performance. Combine several updates into one
measured step if synchronization is expensive. Count the whole group.

Open a finished run in Train to see the rate, time breakdown and
eight-hour projection. Compare up to 16 runs with the same workload
and unit. Save a forecast before the longer run and check it afterward.

```bash
tu budget project PILOT ALTERNATIVE --hours 8 --units 1228800
tu budget project PILOT --units 1228800 --json > ../forecast.json
tu budget project PILOT --units 1228800 --actual LONGER
```

Use the fixed output scenario for one retained checkpoint and the
linear scenario for an output stream that grows with work. Keep a
separate allowance for logs, temporary files and checkpoint rotation.
Try the [runnable CPU decoder pilot](../examples/work-budget/README.md).

## See which tensors occupy memory

Use `MemoryMeter` on one representative update after the optimizer
has initialized its state. Supply the activations and temporary buffers
you want counted while they are live. Keep the probe outside the timed
throughput window unless you want to include its cost.

```python
from tuldok_log import MemoryMeter

with MemoryMeter(model, optimizer) as memory:
    optimizer.zero_grad(set_to_none=True)
    logits = model(inputs)
    loss = criterion(logits, targets)
    memory.sample("forward", inputs=(inputs, targets), activations=(logits, loss))
    loss.backward()
    memory.sample("backward", inputs=(inputs, targets), activations=(logits, loss))
    optimizer.step()
    memory.sample("update")
```

Open **Tensor storage** in the run drawer and switch phases. The same
measurements appear in `tu run project RUN` and alongside a measured
pilot in `tu budget project RUN`. Shared storage counts once. Treat
these totals as the [selected tensor storage](contracts/project-folder.md#tensor-storage-by-phase)
at each observation. Leave headroom for unobserved activations, workspaces
and other processes.

## Try an ordinary PyTorch script on CUDA

For a complete example, [run a small attention experiment](../examples/cuda-trial/README.md).
It includes a standalone CPU check, a CUDA trial, a one-argument change
and a committed rebuild of both results.
For JAX without PyTorch, [train a controlled dynamics model](../examples/jax-trial/).
Select a separate CUDA environment and pin JAX and its CUDA packages.

Use a [configured local project](research-projects.md) and a trusted CUDA
Python interpreter. The first trial reads installed package versions,
saves the step, checks the interpreter and asks before it runs your code.
This example assumes `fit.py` accepts a device name, batch size and output
directory and writes `cases.csv`. It must select CUDA explicitly and raise
an error if CUDA is unavailable. Keep an independent memory margin on a
display GPU. The time limit does not cap GPU memory.

On Linux with a single NVIDIA GPU you can opt into
[GPU memory checks](contracts/project-folder.md#gpu-memory-checks).
Install [nvidia-ml-py](https://pypi.org/project/nvidia-ml-py/) in the
interpreter that runs Tuldok. Set `TULDOK_GPU_RESERVE_MIB` in the shell
that starts the CLI or workspace to the free memory you want to leave
for other activity. Optionally set `TULDOK_GPU_LIMIT_MIB` to the largest
sampled compute allocation you will accept for the job.
If a desktop app keeps a small GPU context open, you can also set
`TULDOK_GPU_BACKGROUND_MIB=128` to allow existing clients belonging to
you up to 128 MiB combined. Sharing requires at most 10% device use
when admitting those clients. New outside clients still stop the job.
Choose values for your machine. Leave all three unset to disable monitoring.
Check the current desktop load in the same shell before launching work.
For example, on a 24 GiB desktop you could start with

```sh
export TULDOK_GPU_RESERVE_MIB=8192 TULDOK_GPU_LIMIT_MIB=6144
export TULDOK_GPU_BACKGROUND_MIB=128
tu gpu-status
```

For this configuration, at least 14,336 MiB must be free. Check
the reported shortfall and the combined use of existing compute
clients. A competing client can block launch even with enough free
memory. In JSON, read `status` alongside the optional
[`memory_check`](contracts/project-folder.md#gpu-memory-checks).
This check launches no CUDA job. A pass
applies only to these readings. The actual launch checks again.
Read the plan before approving work. Afterward, `tu run project RUN_ID`
shows sampled peaks and any stop reason. A spike between readings can
still exhaust memory or disrupt the display.

```bash
tu trial --cuda "$CUDA_PYTHON" --use torch --seconds 60 --output cases=cases.csv \
  project small -- python fit.py --device cuda --batch 4 --out '{output}'
tu vary project small larger --replace 4=8 --preview
```

Add `--use` for each additional package. The arguments after `--` belong
to your script. For another trial in the same connected environment,
use `--device cuda` in place of `--cuda "$CUDA_PYTHON" --use torch`.
Review memory use before increasing the batch. To try the saved variant
proposal, rerun the second command without `--preview` and review its plan.
Commit the reviewed sources, manifest and definitions. Compare the
committed rebuild with the two working-file results using
`tu check-trials project steps/larger --control steps/small --build`.
This checks bytes. Stochastic training needs a separate evaluation with
declared tolerances.

In the workspace, add a CUDA environment with an exact `torch==VERSION`
or `jax==VERSION` pin. Choosing it in **New definition** reserves the GPU for the step,
recipe or benchmark. Review time and disk limits, save and connect the
runtime in Train. Plan the step from Overview. Choose the working-file
checkbox for exploration. After committing, reopen the normal plan and
choose **Review committed rebuild** to inspect the work before submission.
See the [device and approval contract](contracts/project-folder.md#local-trials).

## Receive a saved comparison

If the delivery names a saved comparison, read its accompanying research note
for the author's question, interpretation, limits and proposed next step.
Then recheck that file directly, substituting the manifest folder and supplied
comparison filename:

```bash
tu compare-saved-evidence project --check-review comparison.json --json
```

This recomputes the report from its selectors and exact committed summaries.
It verifies agreement with those archived inputs, not the note's scientific
claims or authorship. It does not run jobs or grant approval. The local Git
history must contain the pinned revision; missing history is a refusal, not
a request to rebuild. [Recheck details](compare-saved-evidence.md) and the
[public Python equivalent](contracts/script-v1.md#read-saved-evidence-without-a-database).
No additional discovery or export preview is needed to recheck a named file.

## Receive a replay receipt or find a decision

A v1 replay receipt is a different format from the saved comparison above.
For a supplied replay receipt, inspect its citations without a database:

```bash
tu resume project replay.json --summary
```

Do not substitute a saved-comparison JSON file for `replay.json`. If the
delivery does not name its decision, use `tu saved-case project --summary`
to discover unchecked author statements and recorded citations. Neither
summary verifies outputs or scientific claims, runs jobs, or grants approval.

Before sharing the project, use `tu preview-export project` from a clean Git
checkout to [inspect the delivery and history scope](agent-workflows.md#review-the-git-delivery).
Export preview is a separate inventory review, not an evidence check.

For committed aggregate summaries and authored case context, agents can also
use the public local Python interface without parsing CLI output:

```python
from tuldok_project import v1

print(v1.capabilities()["offline_evidence"])
report = v1.check_saved_evidence("project", "comparison.json")
context = v1.read_case_context("project", revision=report["revision"],
                               benchmark=report["baseline"]["benchmark"],
                               subject=report["baseline"]["subject"])
```

The same interface provides `v1.compare_saved_evidence` for explicit selectors.
These are local read-only calls, not managed workspace operations or approval.
A recheck establishes agreement with committed summaries, not a scientific
finding. [Arguments, refusal codes and missing-history recovery](contracts/script-v1.md#read-saved-evidence-without-a-database).

## Choose the route before the next run

When generating a family of models in Python, [record its design](contracts/script-v1.md#record-the-design-of-a-recipe-family)
before writing the recipes. Map will show the parent and comparison
controls for each variant, keeping independent seeds separate.

Use the [configured profile and owner approval](#connect-before-requesting-work)
for these managed routes. Both keep ordinary code; choose based on what you
need to learn, not a different standard of evidence.

1. **Uncertain whether the code or idea works?** Start with
   [`tu trial`, then `tu vary`](#get-a-validation-result). Inspect failures
   and cases before committing. These runs use working files. Keep them as
   exploratory observations; do not relabel them as committed evidence.
2. **Already ready to commit the method?** Declare without executing. For
   the standard-library `fit.py` example below, save both commands first:

   ```bash
   tu script --stdlib --seconds 60 --output cases=cases.csv project baseline -- python fit.py '{output}'
   tu vary project baseline scaled --append=--scale --save-only
   ```

   Review sources, arguments, packages and data identity, then commit them.
   [Connect, review and build from Git](agent-workflows.md#review-and-run-locally-as-owner).
   This avoids an initial scratch execution, not a required evidence check.
   Use different names if these definitions already exist.
3. **After a failed attempt, identify both histories.** Run
   `tu decision-review project steps/NAME --json` or use `recipes/NAME`
   for training. A bare name always selects a step. Use the ID from
   `latest_attempt.run` with `tu run project RUN_ID --logs` to see
   the outcome and both log tails. If a product remains, compare its
   `retained.producer.run`
   with the named table's `source.run` and cite the producer commit.
   Keep the failed run and the baseline. [Inspect before handing off](#hand-off-a-deterministic-comparison).
4. **Leave a decision, not just a winning score.** Cite the actual evidence,
   what failed, what remains unknown and one next test. For a claim about
   new devices, scenes or people, consider the optional
   [pinned input group check](next-test-preflight.md#use-the-original-csvs-instead-of-maintaining-duplicate-lists).
   Zero overlap in supplied files does not establish all prior exposure,
   independence or a fresh holdout. [Generate and review the handoff](#pass-the-comparison-to-another-researcher)
   before sharing it; a proposed next test grants no execution approval.

## Connect before requesting work

To register managed work, plan, check local run products or execute work,
use an [installed profile](research-projects.md) with its normal database
and product-store prerequisites. The offline steps above did none of that work.
CPU is the absolute path to your trusted Python interpreter. Only an
authorized local operator should run the build commands.
[Delegated agents request work](#ask-a-running-workspace).

In the text preview from `tu plan`, `tu resume` or `tu check-trials`,
look for confirmation guidance beside the build counts. Review the
commands and limits below it before deciding whether to proceed.
Use an interactive terminal for confirmation. Closed standard input
declines work. In a noninteractive shell, use `--yes` only after
reviewing the exact plan and obtaining authority to run it. Leave
approval out of shared commands. A declined trial leaves a saved
step. See [how to retry](agent-workflows.md#get-a-validation-result).

**Received a project?** From its Git root, find the manifest with
`git ls-files '*tuldok.json'`. Replace `project` with its folder.
Check declared dependencies before connecting a trusted interpreter
with `tu doctor project --environment cpu --interpreter "$CPU"`. To
check the published baseline too, add `--benchmark NAME`. Preserve
the original Git history for earlier producer evidence.
If you have an agent connection, start with `project_summary` and
`{"research":{}}` to read the selected question, outcome, evidence,
limitations and proposed next step alongside the project counts. The
author's account is unchecked. [Check the selected outputs](contracts/script-v1.md#open-a-project-with-its-research-question)
before relying on a finding.

Run `tu experiment-notes project` to see what others have already tried.
This lists [committed experiment reports](contracts/script-v1.md#find-earlier-experiment-notes).
Check the evidence separately. Run `tu saved-case project --summary`
before connecting a database. From a source checkout with project-format
dependencies installed, this unchecked discovery and `tu note project PATH`
also work without the PostgreSQL Python driver. `PATH` is relative to
`project/notes/`; note reading does not require a project manifest. Neither
command checks outputs, grants execution or certifies author prose. If a
decision has follow-ups, read
**Next question** and check the latest supporting report before
repeating the **Original proposal**. To [return a completed study](contracts/script-v1.md#record-a-follow-up),
use the `tu case-followup` command printed by `tu experiment-notes`
or `tu saved-case project --note NAME.md --summary`. It copies the
findings and links the committed study. Review the draft outside
the checkout. To preview its evidence before replacing the decision,
run `tu resume project DRAFT.md --followup N` while Git is clean.
Use the new report number for N. Never redirect onto the input.
If it shows `HANDOFF.md`, read the full report at the printed revision.
The author’s claim and any embedded panel names are unchecked. Look
for instructions about separate evidence before choosing a preview.
For a separate study add `--note NAME.md`. Read the claim and limits,
then run the printed preview. Keep `--view` to see the saved comparison.
If the summary is empty, follow the delivery's replay instructions.
For a JSON receipt, read `tu resume project replay.json --summary`
without a database. It lists all recorded panels and prints preview
commands. From the Tuldok source checkout, this named-receipt read also works
without the PostgreSQL client package when the project-format Python
dependencies, including JSON Schema, are already installed. The normal
full installation still includes the driver; no separate package is provided. The equivalent Python call is
`from tuldok_project import v1; v1.read_receipt("project", "replay.json")`.
Both return recorded counts as **unchecked**, including any final panel.
A marked count table must agree with its embedded receipt, but neither
that agreement nor this read verifies the numbers or surrounding prose.
Configured replay, planning and execution still need their normal database
and product-store prerequisites. In a private profile, `tu resume project FILE --report`
checks an unfamiliar Markdown or JSON report, including a paired
case or saved validation view when present. If asked and authorized
to reproduce a frozen finding with a final panel, choose the preview
with `--include-final`. Keep that flag if you approve a build. Check for
both **Validation matched** and **Final matched**. **Final omitted**
leaves the finding unchecked even when the validation files match.
**Final undeclared** means this receipt has no final panel. Keep new
experiments on validation only.

[Investigate a saved comparison without running it](compare-saved-evidence.md).
Before interpreting its counts, use `tu case-context project --revision COMMIT
--benchmark NAME --subject NAME` to find [authored sampling context and methods
citations](case-context.md). Declarations are unverified; missing sampling facts
stay unknown. This command does not need a database or run project code.

**Git summary comparison unavailable** can accompany a full receipt
match. Read the reason. The receipt checks the listed outputs. The
separate statistics check needs a committed summary. Inspect scientific
misses even when both checks pass. To verify a passing control's
largest error, read the maximum under its fixed upper limit. The
[limiting case](contracts/script-v1.md#open-a-measured-example)
includes the exact run selection in JSON.

**Checking a delivery?** Run `tu preview-export project` in a clean
checkout. Compare the [receipt paths and producer IDs](agent-workflows.md#review-the-git-delivery)
with the handoff before sharing or rebuilding.

**Extending a benchmark?** Start with `name=$(tu experiment quarter --name-only)`
from the code root. Put the evaluator, tests and note in that directory.
For a new evaluator, write `$name/model.py` and use
`tu vary project benchmarks/validation "$name" --module "$name.model" --preview`.
If the evaluator takes `validation` as a separate result name, add
`--replace 'validation={benchmark.name}'` to the preview. Each copy
then supplies its own name. [Check the panel argument](contracts/script-v1.md#change-a-saved-benchmark)
separately before saving. If a copied description still claims a
registered result, supply `--description "Exploratory validation"`
in the same preview.

**Using the same evaluator?** Use
`tu vary project benchmarks/validation matched --replace validation=matched --preview`
when the evaluator takes a panel argument. Check its source for the
argument that selects the conditions and the name it writes into results.
If the panel size changes, declare the new count with `--cases`. [Save the reviewed variant](contracts/script-v1.md#change-a-saved-benchmark)
before planning its build.

**Working in parallel?** Run `tu experiment mixed` once from the code
root. Write the protocol in `NAME/README.md` beside `NAME/model.py`
and `NAME/test_model.py`. Commit it before collecting evidence.
Use the printed name for the definition. [Register a validation extension](agent-workflows.md#work-in-parallel)
without changing a shared handoff. To make a
[reviewed validation study](agent-workflows.md#pass-the-comparison-to-another-researcher)
discoverable after a run, use `--note "$name.md"` with `tu handoff`, cite the
experiment and commit the output as `project/notes/$name.md`.

**Extending a shared result?** Editing shared code invalidates its
original replay, even behind a new flag. Write a separate Python file
with the same arguments. It can import the original script. From a
validation step named baseline, try
`tu vary project baseline alternative --script alternative.py --save-only`.
Add `--title` and `--description` to the same command to record the
[question and rationale](contracts/script-v1.md#change-a-saved-trial).
[Check the inputs](agent-workflows.md#get-a-validation-result), commit
the new file and step, and recheck the original receipt at the new tip.

## Get a validation result

Copy [fit.py](../examples/first-trial/fit.py) into a new empty directory
and work there. This example fits two class centers to four invented
points. Predict whether scaling distances by the training ranges will
help. Review each command, inputs and limits before confirming.

```bash
tu trial --cpu "$CPU" --stdlib --seconds 60 --output cases=cases.csv project baseline -- python fit.py '{output}'
tu vary project baseline scaled --append=--scale
tu table project steps/scaled cases --compare steps/baseline cases case truth prediction prediction --outcome regressed
```

Use `--stdlib` only for scripts with no third-party requirements.
Older clients that require package pins cannot read this environment.
For NumPy use `--use numpy` instead. Read the validation counts and
inspect the logs. If a trial fails, follow the printed
`tu run project RUN_ID --logs` command before trying another run.
Add `--json` for a structured answer. Check the run state even if the
trainer exited zero. A GPU stop can prevent publication and leave
both logs empty. Review logs for private data before sharing.

The second trial keeps
the original settings and adds one flag. Both use working files.
The table shows which case scaling lost. Use `steps/name` on either
side to share the command across profiles. It selects the current
product, which may predate a failed build. For
your own script, see [packages, private data and imported code](agent-workflows.md#get-a-validation-result).
Keep final data reserved. For a script with a final mode,
[save the final step without running it](agent-workflows.md#freeze-a-final-command).
For example, `tu vary project variant final --append=--final --save-only`.
Review and commit the method before running `tu build project steps/final`.
The toy example above has no final mode.

If the same ID occurs in several splits of one CSV, use
`tu table project steps/scaled cases --different prediction truth`
to find errors and add `--where case ID` for a particular example.
[Single-file filters](contracts/script-v1.md#find-rows-in-one-csv)
keep every matching occurrence.

Comparing training strategies across seeds? [Choose the unit before
requesting intervals](contracts/project-folder.md#choose-the-unit-before-requesting-intervals).
A benchmark-only request resamples measurements within each subject.
Use `unit=fit` for paired training seeds on a fixed evaluation panel.

## Find the worst measured cases

After the [decoder comparison](../examples/byte-decoder/README.md),
read the four largest local-attention validation losses and check
which evaluation, fit and dataset produced them.

```sh
tu cases project span-validation --subject span-local-s17 --metric nll --limit 4
```

Use `--offset 4` for the next four, or change the limit without
running another evaluation. To find the cases where local attention
lost the most ground to full attention, rank their paired changes.

```sh
tu cases project span-validation --subject span-local-s17 --metric nll \
  --baseline span-full-s17 --rank regression --limit 4
```

Check the outcome column. The list also includes equal measurements,
improvements and missing pairs. For grouped studies use `--group KEY=VALUE`.
Check the first row's prediction trace if the evaluator recorded one.
See [ranking and exit status](contracts/script-v1.md#rank-current-cases)
for automation.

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

For a study with a frozen final result, include it with
`tu evidence project --validation steps/baseline --validation steps/variant --final steps/final > study.json`.
Use a fresh filename. Check the whole receipt with
`tu resume project study.json --include-final` before sharing.

## Pass the comparison to another researcher

Keep the reviewed receipt and a short finding in Git. Include the
question, prediction, evidence, limitations, next test and replay command.
For a benchmark, use `tu handoff project --validation benchmarks/score`
and include any frozen targets with `--final`. Copy the generated section
once into HANDOFF.md. Cite its [measured counts](agent-workflows.md#hand-off-a-deterministic-comparison)
directly. The receipt lets a recipient compare every unrounded result
against the original producers while per-case scores stay local.
Preview with `tu resume project HANDOFF.md`. For a small comparison,
add [`--json --observations`](contracts/script-v1.md#use-matched-benchmark-rows)
to get the checked rows for all selected subjects at once.
Check both panels with `--include-final` for an authorized final replay.
For missing work review the plan before adding `--build --connect cpu="$CPU"`.
For [a study on Overview](agent-workflows.md#pass-the-comparison-to-another-researcher)
carry a committed CSV view and controls from `table --save-review` to
`handoff --review`. [More replay options](agent-workflows.md#hand-off-a-deterministic-comparison).

For a new decision on a matched validation benchmark, pass the
[`study_review` from resume](contracts/script-v1.md#reuse-a-checked-benchmark-study)
to `handoff` with the five study fields. Keep the original report.
Review the new Markdown before committing it under `notes/`.

## Review and run locally as owner

For existing steps use `tu build project steps/baseline`. To
[preview separately](agent-workflows.md#review-and-run-locally-as-owner)
use `plan --save-review` and `build --review` with a new private file.
For committed work, leave local paths out of the preview. Supply
them at build time with `--env DATA="$DATA"`. Only `plan --scratch`
takes overrides for a working-file preview. A saved selection still
requires approval.

For validation with frozen fits, use `tu plan project benchmarks/NAME
--targets-only` or `project.plan(target, targets_only=True)`. This
[refuses additional builds](contracts/script-v1.md#limit-work-to-explicit-targets)
such as training a missing fit. Check that the reused runs are the
ones you intended. Keep the same option when requesting work.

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

For a note that carries the selected methods source with it, add `--markdown`
to `tu case-context`. It prints exact Git citations and explicit unknowns,
not a scientific finding; review authored text before sharing it.
