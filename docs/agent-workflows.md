# Agent workflows

[Short first run](agent-quickstart.md) · [Work in parallel](#work-in-parallel) · [Save a command](#save-a-command-without-running-it) · [Review and build](#review-and-run-locally-as-owner) · [Transfer a CSV view](#pass-the-comparison-to-another-researcher) · [Request work](#ask-a-running-workspace) · [Training logs](#report-from-training-without-a-database-client) · [Reproduce a result](#hand-off-a-deterministic-comparison)

Use a trusted local checkout and an [installed profile](research-projects.md).
Here `tu` runs `python -m tuldok_project` with Tuldok on PYTHONPATH.
CPU is your scientific Python interpreter. Write the model in your
editor. Keep the final data reserved. A delegated agent should use
[workspace requests](#ask-a-running-workspace). The commands below
are for a local owner or an explicitly authorized local operator.

**Reviewing a shared project?** From the Git root run
`git ls-files '*tuldok.json'`. Use the folder containing the study’s
manifest in place of `project` below. For example, Lab uses
`tu saved-case projects/surrogate-lab --summary` and Digits uses
`tu saved-case project --summary`. This needs only the checkout and
installed Tuldok. If the delivery names a different note, use its filename
with the summary, for example `tu saved-case projects/surrogate-lab
--note correction.md --summary`. In Python pass the same folder to
`v1.read_decision("project")`. Read the reported outcomes and
limitations before connecting a database. Choose the preview command
for the question you want to check. Keep `--view` to display the
author’s CSV selection on a match. Omit it for a file check without
rows. The preview shows the actual targets and
work required. Verify the data split before approving a build. With
no saved decision, read the delivery commit. A repository can contain
earlier handoffs for other studies. Look for replay instructions such
as REPLAY.md. For a named JSON or Markdown receipt use
`tu resume project RECEIPT --summary`. This reads the file as it
stands without a database. It lists both panels, Git runs, optional
trial IDs and output hashes. Use [the Python equivalent](contracts/script-v1.md#read-a-named-receipt)
or add `--json` for scripts. To check local outputs and preview missing
validation work use `tu resume project RECEIPT` in a private profile.

## Get a validation result

Suppose fit.py takes a local input path and an output directory and
writes cases.csv. From the source root try
a baseline and a variant. Tuldok records the installed Python and
NumPy versions and prints the plan before asking. Repeat --use for
other packages. For Python alone, replace --use numpy with --stdlib.
Each trial prints the run ID, end of the logs and
paths to its files.

**Local imports?** From the code root, preview them once with
`tu sources . -- python fit.py > ../sources.json` or substitute
`python -m package.module`. Read the JSON and its notes. Correct
missing or extra paths. Add `--sources-from ../sources.json` to the
baseline below. Its variant keeps that list. For individual files use
`--source path`. The [preview](contracts/script-v1.md#review-local-sources)
needs neither a PostgreSQL connection nor its Python driver and never runs
your program. Saving and planning below still require a configured profile.
Revisit the list when imports change.

`tu check project --json` statically checks the project files without a database
client or executing project code. Review any errors before configured planning;
this does not verify scientific results or execution readiness.

```bash
tu trial --cpu "$CPU" --use numpy --env DATA="$DATA" --output cases=cases.csv \
    project baseline -- python fit.py '{env.DATA}' '{output}' --baseline
tu vary project baseline variant --replace=--baseline=--variant --env DATA="$DATA"
```

Use [vary](contracts/script-v1.md#change-a-saved-trial) for a different
Python file, module, arguments or output paths. It keeps the saved CPU step's
sources, limits and input pins. Check the diff and full command
before approving. Change an exact argument with `--replace old=new`,
remove one with `--drop=--baseline` or add one with `--append=--new`.
If the first command used `'{output}/control.csv'` for the output
named cases, `--output cases=variant.csv` changes that argument and
path together. The name stays the same, so choose a name like
`cases` or `report` for both.

To extend a frozen result, leave the shared files unchanged. Write a
separate Python script alongside the original, outside any directory
declared as a source. It can import the original functions. For example,
if alternative.py takes the same arguments as the validation step,
save its definition without executing it.

```bash
tu vary project variant alternative --script alternative.py --save-only
```

Review the command and sources. The new step tracks both files, even
when the original entry was implicit. For additional local imports or
different dependencies, start a new trial and declare the full list with
`--source`. Commit the script and step before building. Preview the
original receipt again. Editing shared code makes every step using it
subject to review, even if the new behavior needs a flag.

For separate review and approval, use these two commands in place
of the vary command above. Review the proposed edits and command
before using your private preview. Keep the file outside Git.

```bash
tu vary project baseline variant --replace=--baseline=--variant --preview > ../variant.json
tu vary project --from-preview ../variant.json --env DATA="$DATA"
```

Use `'{env.DATA}'` where the original command takes a data path.
Set DATA to an absolute path to a regular file or a directory of
inputs only. Tuldok pins its contents in the step and keeps the path
local. It works with `python -m package.module` too. Review the
[limits](contracts/script-v1.md#local-data-arguments) before sharing.
If the script already reads DATA from its environment, keep the
original arguments and the script's own data checks.

For a **preauthorized** noninteractive trial put --yes before the
project path. Closed stdin declines execution and leaves the step
saved. Trials use working files with a default 60-second wall limit.
Choose --seconds for a different limit. Never reuse a name. After a
failure inspect `tu runs project` and `tu progress project RUN_ID`.
Fix the cause and preview the retry. Pass the same local overrides to
both commands. Keep the first run.

```bash
tu plan project steps/baseline --scratch
tu build project steps/baseline --scratch
```

For a benchmark use its reference in both commands. After an evaluator
edit you should see only the affected scoring work if the input commands
and their products still match. Earlier scratch results without source
evidence need one rebuild. Check [working-file review](contracts/script-v1.md#retry-with-working-files)
for the delegated route. Use `os.environ.get("TULDOK_SNAPSHOT_COMMIT")`
for optional provenance. Working files have no snapshot revision.

Use `steps/name` in a shared comparison command. Each reader gets
the current local product of that step. It may come from an earlier
build if a new one failed. For a specific attempt or more pages,
use the returned run IDs.
Find the history with `tu runs project "$name"`. On earlier versions,
use `tu products project "$name" --json` to get each local run ID.
If you need the output name, use `tu run project RUN_ID`. For a line
like `output cases  validation.csv  file`, use `cases`. To see the
columns and one example, use `tu table project steps/variant cases --limit 1`.
Use your own output and column names below.

The example assumes both files have `case`, `truth` and `prediction`
columns. The last two column arguments select the variant prediction
and the baseline prediction, in that order.

```bash
tu table project steps/variant cases --compare steps/baseline cases case truth prediction prediction --outcome regressed
```

This pairs exact case IDs and compares labels as text. Check unmatched
cases and confirm the split yourself. The [Python and agent operation](contracts/script-v1.md#ordinary-csv-outputs)
returns both run IDs and error counts. Compare each file_sha256
with the receipt for that CSV. The content_sha256 covers the entire
output directory. The comparison stays exploratory. For a handoff from committed
runs, add `--save-review ../choice.json` to the inspection. You can
[reuse the selection](#pass-the-comparison-to-another-researcher)
without typing the columns or targets again.

To put a drawing beside those rows, declare a static SVG as another
named file output of the step. Include a title. Check the [supported
subset and original digest](contracts/script-v1.md#static-step-figures)
with `project.figure(run, "plot")` before sharing the study.

When the method is ready, review the diff, commit the protocol, scripts
and definitions, then rebuild the selected validation steps from Git.
Only committed inputs can support a [handoff](#hand-off-a-deterministic-comparison).
Verify the case IDs, controls and metrics again before final scoring.

```bash
tu check-trials project steps/variant --control steps/baseline --build --env DATA="$DATA" --receipt replay.json
```

Use `steps/NAME` for a step with one successful working-file trial.
For multiple trials or a committed control use its original run ID.
Check that the commands and their inputs use validation data only.

**Preview and approve separately?** Keep the same pair with a private
file outside Git. Use a new filename. After reviewing the plan, the
second command prompts before building. Use --yes only with prior
authorization. Choose either this sequence or the single command above.

```bash
tu check-trials project steps/variant --control steps/baseline --save-review ../pair.json
tu check-trials project --review ../pair.json --build --env DATA="$DATA" --receipt replay.json
```

After a disconnect, `tu check-trials project --review ../pair.json`
checks the original pair without launching work. Keep pair.json local.
The rebuild asks first and compares every named file, including scores.
Read **File bytes** and **Same SHA-256** under each target to see
which original and Git runs produced identical output. A difference
shows both hashes. Inspect both paths and keep both runs. During
replay, **Observations** means normalized benchmark JSON. On a match,
the check-trials command above
writes only the portable [receipt](contracts/script-v1.md#check-a-local-trial)
to a new file.
Keep replay.json **beside** the project directory or under
`project/notes/`. A loose JSON file directly in `project/` blocks
import. Review it before committing and run `tu check project` after
adding the handoff files. Keep full --json output local. Matching
files alone cannot establish the data source or the scientific conclusion.

### Cite exploratory runs

If the report mentions trial IDs, add `--cite-trials` to the
`check-trials` command with `--receipt`. This opts into sharing the
working-file IDs after all named files match. Otherwise they stay local.

When you have also built a frozen final step, generate one combined
receipt. Use a new filename. The same trial options work on `tu handoff`.

```bash
tu evidence project --validation steps/baseline --validation steps/variant \
  --trial steps/baseline --trial steps/variant --final steps/final > study.json
```

Use an exact run ID after `--trial` when several runs succeeded.
Check the new file and commit it. Run `tu preview-export project`
to see each trial beside its Git producer. The author checked every
named output. Recipients can check Git outputs against the reported
digests. They still need the original private products to recheck
the trials themselves. See [compatibility](contracts/script-v1.md#trial-citations).

To compare both CSVs from that receipt without looking up run IDs,
use the selected step first and the control second. Substitute your
own column names in key, truth, prediction and baseline order.

```bash
tu resume project replay.json --table variant cases \
    --compare baseline cases case truth prediction prediction --outcome regressed
```

The comparison uses the verified files from the same replay. Error
counts cover all paired rows before filtering. The file match cannot
verify that the chosen columns mean what you think they do. Read
[paired table options](contracts/script-v1.md#read-a-table-during-replay)
for case filters and paging.

For one paired validation case, use the run IDs from the table and
the same columns as the table. Review the case ID and author text for
sensitive information before saving the printed Markdown to a new file.

```bash
tu case-note project VARIANT_ID cases --case CASE_ID \
  --compare BASELINE_ID cases case truth prediction prediction \
  --reasoning "Keep the control and inspect the miss" \
  --limitation "One validation split" --next-experiment "Inspect neighbours"
tu open-case-note project NOTE.md
```

Save the reviewed note as `project/notes/validation-case.md` to show it
in Overview. Run `tu saved-case project` for the recorded comparison
and `tu saved-case project --check CHECKSUM` to verify it locally using
the returned decision checksum. Neither starts a build. If the checked
decision says `needs-build`, review its `rebuild` plan. You can submit
that exact plan with request access and a saved retry key. Check again
after runtime setup or a stale review.

Before repeating a proposal, read `decision.followups` in order.
If a study in `project/notes` answers the proposal, try
`tu case-followup project project/notes/validation-case.md --from-study NAME.md`.
This uses the committed study's report and links its receipt in one
draft. Add `--check CHECKSUM` to require a specific study. Save the
output separately and review the diff before updating the decision.
For a report with `comparison`, check its evidence by number, starting
at 1. For example, `tu resume project project/notes/validation-case.md
--followup 1` checks just the first linked report if report 1 has a link.
Read the file state and each objective separately. If the receipt
explicitly includes a counts CSV, inspect the numbers behind a percentage
with `tu resume project review.json --table steps/overlap counts`.
Only matching evidence shows rows. Use the local run ID printed with
the file for more pages. Keep the output private. To add a
[reviewed link](contracts/script-v1.md#check-a-linked-report), use
`tu case-link project NOTE.md 1 audit-replay.json`. Use
[`tu case-followup`](contracts/script-v1.md#record-a-follow-up) to draft
an updated note with the result, evidence, limitation and next question.
Include `--comparison pair-replay.json` when drafting a new report to
link the committed validation receipt in one step. Inspect the resulting
Markdown before saving. A preview never runs the comparison.

The [case note](contracts/script-v1.md#validation-case-notes) works with
`tu resume project NOTE.md`. A matching recipient sees the same case with
their own run IDs. Check the scientific claim separately. To change
one command while preserving its original inputs, [preview a variant](contracts/script-v1.md#branch-a-matched-validation-case).
Keep and save only after reviewing the diff. Commit the question and
method before running the new step.

For existing work, start long prerequisites early. The following build
connects an unbound runtime before presenting the plan. It refuses to
replace an existing connection. Review the commands and offline inputs
first. To [preview and build in separate commands](#review-and-run-locally-as-owner),
save the selection with `tu plan project recipes/control --save-review ../work.json`.
Supply local values with `--env` on `build` only. Use a separate
worktree for edits until the build finishes.

```bash
tu build project recipes/control --connect cpu="$CPU"
```

For a new trial with existing inputs, select the existing runtime with
--environment and declare --input weights=recipes/control:weights.
Pass `'{inputs.weights}'` as a script argument. The trial requires
current inputs. See [the trial contract](contracts/project-folder.md#local-trials)
for Python, permissions and failure behavior.

## Freeze a final command

When a validated script has a separate final mode, save a new step
without trying it on working files. This example assumes the variant
uses a pinned local DATA file and accepts an extra `--final` argument.
For an explicit split argument use `--replace validation=final` instead.

```bash
tu vary project variant final --append=--final --save-only
git add project/steps/final.json
git diff --cached
```

Check the full argument list, controls, inputs and limits. Commit the
method, criteria and definitions before opening final data. Confirm the
validation comparison from Git first. For an authorized evaluation
review the final plan, build once and include both panels in a new
receipt. Use a fresh name and keep the original validation receipt.

```bash
tu plan project steps/final
tu build project steps/final --env DATA="$DATA"
tu evidence project --validation steps/baseline --validation steps/variant --final steps/final > study.json
tu resume project study.json --include-final
```

Inspect the scientific results and case counts separately. Tuldok
cannot infer whether an arbitrary script respects the held-out split.
After an interruption inspect the run and plan before retrying.
[Python and preview handling](contracts/script-v1.md#change-a-saved-trial).

## Review the Git delivery

From a clean local checkout use the folder containing tuldok.json.
These checks need no database, destination or network. In a source checkout
with the project-format dependencies installed, they also need no PostgreSQL
Python driver. Git is still required. This previews only the existing export
inventory and recorded citations; it does not verify outputs or publish files.

```bash
tu preview-export project
tu preview-export project --snapshot
```

Read the paths under **Replay receipts in Git**. For each comparison
check the validation targets, any final targets, producing run IDs and
Git revisions. Prose may describe exploratory trials. Cite the recorded
Git run when referring to a receipt. **Trial** identifies an earlier
working-file run the author compared with that producer. Check any
unexplained differences with the author.
A snapshot keeps the current files and drops the original revisions.
For a saved `compare-saved-evidence` report, also read the path-specific
revision warning: its files can travel while its pinned source commit does
not. The preview identifies that citation only; recheck the report separately.
History can include deleted private files. Review the whole inventory
and history before sharing. Supply external data and runtimes separately.

If a receipt is missing, look for standalone instructions. When a
recipient needs Tuldok replay, [prepare a comparison](#hand-off-a-deterministic-comparison),
review it for sensitive content and commit it alongside the study.
A private request key or build review belongs outside Git. If the
search is incomplete, inspect the warnings and intended paths in Git.
A citation does not verify outputs. Use `tu resume project study.json`
with the actual receipt path and review the proposed work first.
[JSON fields and search limits](contracts/script-v1.md#local-export-review).

After local review, save a bundle through the same checked exporter:

```bash
tu preview-export project --snapshot --json > ../export-review.json
# Read the complete inventory and warnings before copying any files.
tu export project ../finding.bundle --review ../export-review.json
```

Keep both files outside the repository. The review must be unchanged and
complete; the new bundle is never overwritten. Omit `--snapshot` from the
preview only when reviewed full history, including deleted files, should
travel. This writes a local bundle, not a publication. Sharing it requires
separate authority and an appropriate recipient.

## Pass the comparison to another researcher

For a validation study with ordinary files or benchmark observations,
keep the decision with its receipt. Use the [study fields](contracts/script-v1.md#validation-study-handoff)
after building the committed steps. Review the generated file for
private information. Keep an existing saved decision intact.

**Already inspecting a CSV?** Use `tu table` with `--save-review`
on the committed runs. Keep the new file outside Git. Review the
printed cases, targets and control results before continuing.

```bash
tu table project steps/variant cases --compare steps/baseline cases case truth prediction prediction \
  --outcome regressed --controls controls.json --save-review ../choice.json
```

For a single CSV replace `--compare` and `--outcome` with ordered
columns such as `--column case --column error --percent error`.
Use `--include steps/report` on the table command to bind another
required validation output. Omit `--controls` or supply just the
[controls object](contracts/script-v1.md#controls-in-a-saved-view),
for example `{"agreement":["majority"]}` for a pair.

In the handoff below replace both `--validation` arguments with
`--review ../choice.json` to carry that selection. Omit `--view`
when using a review. If a producer changes, inspect again.
For an experiment the printed page can suggest a `study_filename`.
Use it with `--note` to link the study in Experiment notes. The
private review file contains only the selection.

For a separate follow-up set `note=correction.md` in the example.
Use the same name when generating, saving and reading the study.
Overview shows `validation-case.md` by default. For a
[separate experiment](#work-in-parallel) use `note="$name.md"`
and include its validation target in the receipt. Commit the generated
study to let other readers discover it in **Experiment notes**.

```bash
note=validation-case.md
mkdir -p project/notes
(set -C
tu handoff project --note "$note" --validation steps/baseline --validation steps/variant \
  --question "Does the variant improve held-out accuracy?" \
  --outcome "$RESULT" --evidence "$PRIOR_WORK" --limitation "$LIMIT" \
  --next-experiment "$NEXT" > "project/notes/$note")
tu saved-case project --note "$note" --summary
```

Supply your own text for the four variables. Cite the protocol,
control, prior rejections and where to check them. Check the printed
preview and commit the reviewed note. A recipient can use the same
summary. For JSON results, run the summary's `--check` command.
It includes the checksum for the complete decision, including
its controls. For a readable validation plan use the `tu resume`
preview. Neither command starts a build.

If project code expects a local variable, add `--variable DATA`
using its name alone. Tuldok already includes declared file and
directory inputs. Review **For a fresh build** in Overview or read
`tu saved-case project --summary`. A name supplied by an author
does not establish a digest. Explain the required contents and point
to the script that checks them. For a declared input, the generated
note cites the exact definition and field. Leave the digest there.
Use the `tu resume` preview to see the expected value. See [local prerequisites](contracts/script-v1.md#study-prerequisites).

To specify a view manually, add `--view view.json` to the study
handoff command. Supply the step, CSV output and ordered columns.
For example, use `{"target":"validation","output":"cases","columns":["case","error"],"percent":["error"]}`
when error is stored as a fraction. See the [paired example and
Python interface](contracts/script-v1.md#saved-csv-views).
For a paired view, add `"controls":{"agreement":["majority"]}` to
check that column across both files even when showing only losses.
[Numeric limits](contracts/script-v1.md#controls-in-a-saved-view)
can include an alternative bound on the same case. Inspect exceptions
and unmatched cases even when file hashes match.

For a separate HANDOFF.md or a receipt that includes final work,
write the question, decision, controls, evidence, a difficult case,
limitations and next test in HANDOFF.md. Describe external prerequisites
and how to check them. After building the committed study, **append once**
from the Git root. Include --final steps/final only after the frozen
evaluation. Use --variable only for extra names needed by validation.
Keep values private. For an authorized final replay, add --include-final
to the preview and review any additional inputs before rebuilding.

```bash
tu handoff project --validation steps/baseline --validation steps/variant \
    --variable DATA >> HANDOFF.md
# For a new untracked note, before staging it
tu resume project HANDOFF.md
```

For a new, untracked note, check for `matched` before staging it.
Review and commit the handoff. If the note is already tracked inside
the source tree, commit the reviewed edits before checking again.

In a fresh clone, run the first generated command to inspect validation.
No interpreter binding or local values are required for that preview.
“No build needed” means the plan has no work to schedule. Check the
file comparison separately. Current local outputs can differ from
the author’s receipt.
If missing products need rebuilding, review the inputs and use the
second command with the installed CPU interpreter and local archive.
It shows the current plan before prompting, so an authorized operator
ready to build can skip a separate preview. Reserve `--connect`,
`--env` and `--yes` for builds. Use `--yes` only with explicit approval.
The [JSON alternative](#hand-off-a-deterministic-comparison)
works with existing receipts.

## Save a command without running it

Use the Tuldok interpreter with the app on PYTHONPATH. Supply the
installed scientific interpreter separately as CPU. From your Git root,
choose the CLI or Python form. Substitute your actual pinned packages.
In this example fit.py reads DATA from its environment directly.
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

To score the outputs with your own evaluator, pass `study=` and
`outputs={"results": "values.json"}` to the same helper. Set the question
with `title=`. A workspace editor can stage the same declaration with
`project.draft_script`. See [the Python example and CLI equivalent](contracts/script-v1.md#register-an-evaluator).
Review and commit the criteria before inspecting new measurements.

## Work in parallel

From the code root, give each independent contribution its own
directory. Authors in different clones can use the same label.
Run this once per contribution and keep the printed name.

```bash
name=$(tu experiment mixed --name-only)
echo "$name"
```

Write your own `$name/model.py` and `$name/test_model.py`. Put the
prediction, criteria, later results, producing run and limitations in
`$name/README.md`. Leave the shared handoff untouched. Run the module
with `python -m "$name.model"` to keep imports from the code root.

For a saved benchmark, keep the original evaluator and inputs intact.
Use the directory name for the [new benchmark](contracts/script-v1.md#change-a-saved-benchmark).
For example, if the parent takes a literal benchmark ID of `validation`
and the module accepts the same other arguments, preview with

```bash
tu vary project benchmarks/validation "$name" --module "$name.model" --replace 'validation={benchmark.name}' --preview > "../$name.json"
cat "../$name.json"
tu vary project --from-preview "../$name.json" --save-only
```

The evaluator receives the current benchmark name on every copy.
Keep panel arguments separate. Leave an existing `{benchmark.name}`
in place and omit the replacement on later variants.

Review the files and commit the separate definition and method before
building. After the extension check the original handoff at the new tip.
Keep generated data and private previews out of the commit.

If the module takes the same arguments and dependencies as a saved
validation step, keep the original step and adapt its command. Review
the preview before saving. Add any argument edits to the first command.

```bash
tu vary project baseline "$name" --module "$name.model" --preview > "../$name.json"
cat "../$name.json"
tu vary project --from-preview "../$name.json" --save-only
```

For different dependencies, use `tu script` instead of `tu vary`.
For example, suppose steps/baseline supplies a validation report
named report, and the new module takes that input and one output
path. Review the imports and correct the list in the private file
before saving. Set the environment to the project's existing CPU
environment. Use the same name for the step.

```bash
tu sources . -- python -m "$name.model" > "../$name.json"
cat "../$name.json"
tu script --environment cpu --seconds 60 --sources-from "../$name.json" \
    --input data=steps/baseline:report --output report=new.json \
    project "$name" -- python -m "$name.model" '{inputs.data}' '{output}/new.json'
"$CPU" -B -m unittest "$name.test_model"
git add "$name/model.py" "$name/test_model.py" "$name/README.md" "project/steps/$name.json"
git diff --cached
```

Keep generated products and caches out of Git. Commit the method
and criteria before evaluation. Review `tu plan project "steps/$name"`
and run the approved build. Update the note in a separate commit.
After merging, recheck the original receipt and plan both new targets.
See [experiment paths in Python](contracts/script-v1.md#independent-experiments).

## Undo a pending removal

For an existing saved step marked for removal by mistake, inspect
`tu status project`. If the removal is still pending and the file is
intact, use `tu revert project steps/baseline`. Check
`tu runs project steps/baseline` and `tu plan project steps/baseline`
before requesting work again. Saving the deletion discards the local
run records. See [the storage contract](contracts/project-folder.md)
for the distinction between local records and files on disk.

## Review and run locally as owner

```bash
tu connect project cpu "$CPU"
git add fit.py project
git diff --cached
git commit -m "Define validation control"
tu build project steps/baseline
tu products project --json
tu runs project --json
```

Inspect the proposed command and dependencies before confirming.
If you need to preview first and return later, use these two commands
in place of the build above. Pick a new private filename outside Git.

```bash
tu plan project steps/baseline --save-review ../work.json
tu build project --review ../work.json
```

The second command checks the selection against the current work.
If it changed, inspect a fresh plan. Put `--recover` on the preview
when needed. Add `--connect cpu="$CPU"` or `--env DATA="$DATA"` to
the build when needed. The [private file](contracts/script-v1.md#reuse-a-build-selection)
contains neither local values nor approval.

Closed standard input declines work. An owner who has reviewed and
authorized that exact local build can pass --yes without a prompt.
Delegated agents should request work through the running workspace. The
plan shows the launcher’s periodic checks per run. Read
`steps[].limits` for seconds and bytes, including defaults. Compare
`resources` for declarations and `estimate` for forecasts. The launcher
does not enforce CPU thread or memory requests. Numerical thread variables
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
To inspect a pending request once, use `tu request project ID --preview`
or `project.status(request["id"], preview=True)`. Check preview_problem
before reading preview.steps. Leave preview off when polling.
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

While the owner reviews or the worker runs, continue independent tests in
a separate worktree. Keep the approved checkout and index unchanged.
To collect by full ID, use `project.wait(request["id"], seconds=20)`,
`project.wait_build` through the agent tools or
`tu request project ID --wait 20 --json`. Check `ended`. If false,
keep the same ID and check later. Omit `--wait` for immediate status.
An inspection can succeed even when the build failed. Check its state,
problem and runs before relying on any product. For an interrupted
request, read `status.get("recovery")` on the returned record. If it
names a run, open that run's logs. A changed approval can stop work
before any run exists. Review inputs and plan again only when warranted.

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

## Hand off a deterministic comparison

From the Git root after committed builds, include every control and
variant. Check that the validation commands cannot read final data.
Use new receipt filenames. Review the JSON and commit it beside the
protocol and decision. The example uses two validation stages and one
frozen final. A target can also be a benchmark with multiple subjects.

```bash
tu evidence project --validation steps/baseline --validation steps/validation \
    --final steps/final > replay.json
tu resume project replay.json
```

For a fresh local build use `--connect cpu="$CPU"` with `--build`
or connect the installed interpreter first. Read the
handoff and the commands. The first inspection runs nothing. An owner
can run missing validation work with the first command below. Use the
second **only** for an unchanged final comparison. Pass any required
local inputs with --env on the build. A local owner who has already
reviewed and authorized the exact plan can append --yes. Closed stdin
declines work. Leave --build off for JSON inspection.

```bash
tu resume project replay.json --build
tu resume project replay.json --include-final --build
tu resume project replay.json --include-final --json
```

Read the panel states beside the file result. A validation match with
**Final omitted** leaves the declared final targets unchecked. A receipt
with **Final undeclared** covers validation alone. For an authorized
replay of a final decision, require both panels to match. Then compare
the scientific criteria. Use the objective counts across all cases.
Examples can stop at ten even when more cases missed the limit.

For a benchmark, cite a [case count](contracts/script-v1.md#record-a-case-count)
directly from the receipt. After a committed build, run `tu handoff`
with the validation and frozen final targets. For example, from the Git
root with an existing finding in HANDOFF.md, append the generated
section once and review the diff.

```bash
tu handoff project --validation benchmarks/score --final benchmarks/frozen >> HANDOFF.md
tu resume project HANDOFF.md --summary
tu resume project HANDOFF.md --include-final
```

Use the last command only for authorized replay. One match covers
every stored observation in the selected benchmark files. This also
checks entries marked unavailable. It does not compare against rounded
numbers in the report. The receipt carries the original digests and
producer IDs. A repeated run on your own machine alone cannot check
agreement with the author.

To analyze every subject without separate exports use
`tu resume project HANDOFF.md --include-final --json --observations`
on the authorized rebuild. Read [the matched rows](contracts/script-v1.md#use-matched-benchmark-rows)
in `files[].values`. Keep this JSON local. Drop `--include-final` for
validation only.

The table reports
cases above each absolute upper limit in the selected objectives.
Keep the generated section intact. For subgroup claims cite the
separate analysis that establishes them. A panel total cannot tell
you which subgroup missed.

To select specific counts, repeat `--count-above` on `evidence` or
`handoff` for each subject and threshold. These replace the automatic
selection. JSON evidence includes counts only on request. This example
counts errors strictly above 0.5 in the score benchmark.

```bash
tu evidence project --validation benchmarks/score \
    --count-above score zero error 0.5 > counts.json
tu resume project counts.json
```

Check for `Count matched` beside each measured total. If a count
differs, check the rule, correct the report and regenerate the receipt
from the reviewed products. Preserve the earlier version. Resume
cannot read a number out of your prose.

```python
import json
from pathlib import Path
from tuldok_project import v1

with v1.Project("project") as project:
    check = project.resume(json.loads(Path("replay.json").read_text()))
    print(check["validation"], check["plan"]["steps"], check["state"], check["coverage"])
    for item in check["files"]:
        print(item["target"], item["subject"], item["name"], item["path"])
    for report in check["assessments"]:
        print(report["benchmark"], report["reproduction"], report["statistics"])
        for objective in report["objectives"]:
            print(objective["rule"]["title"], objective["status"], objective["examples"])
```

A delegated agent uses project.evidence with validation and optional
final arrays, or project.resume with the JSON receipt **text** and
optional include_final. Both require inspect. Python project.evidence
returns a dict and project.resume accepts that dict. For needs-build,
review the returned plan and follow the request workflow above.
Matched means the recorded outputs agree. Read each selected benchmark's
assessment too. A statistic can reproduce exactly and still miss its
target. Use `tu assess project NAME --require-objectives` when both
reproduction and declared objectives must pass. Ordinary steps return
no assessments. On older servers use `assess` separately for each
selected study with criteria. For different, inspect the expected and
actual hashes and check the evaluator and local data. Preserve the
original run. Use the validation list and plan commands to create a
new named step with the same inputs and a different source file.
See the [receipt contract](contracts/project-folder.md#portable-comparison).

### Inspect an earlier local build

After switching branches, an ordinary replay may propose a rebuild
even though the files you want are still in local history. Check out
the code and definitions used by the earlier comparison.

For a saved validation study, read the question and use the checksum
in the printed check command. List candidates first. Choose the date
and Git revision you need, then use the full plan ID to verify it.
Repeat `--from-plan` if the targets were built separately. Keep the
same `--note NAME.md` on all three commands for a named study.

```bash
tu saved-case project --summary
tu saved-case project --check "$CHECKSUM" --history
tu saved-case project --check "$CHECKSUM" --from-plan "$VALIDATION_PLAN"
```

The summary names the runs cited in Git. The history response labels
each local producer for its target and subject. A `cited-run` check
revisits the output used to write the receipt. A `different-run`
check can show agreement on another run. The runs can still share
inputs, code and a machine. Neither result establishes independent
reproduction. Check each file's `producer`, `run` and `state` in
`study.comparison.files`. The comparison's `runs` map always gives
the receipt's citations.

Read `study.comparison.input_history` in the same reply for different
producers. In each `shared` list, look for a reused training set or
fitted model. Quote its reference and run ID. Depth 1 means a direct
input. A larger depth points to an earlier stage. A separate data run
can still read the same source. If history is unavailable or truncated,
report that uncertainty. A clean checkout may lack the cited records.

To check **two builds together**, take the full plan IDs from the
readable list. Choose the two you need before checking their files.

```bash
tu saved-case project --check "$CHECKSUM" --history --text
tu saved-case project --check "$CHECKSUM" --from-plan "$FIRST" --against-plan "$SECOND" --text
```

The first line of the report compares the two selections. Read each
receipt verdict separately. Two builds can agree with each other and
both differ from the receipt. Check for the same producer on both
sides, shared inputs and unassessed claims. Repeat either plan option
for a split build. Omit `--text` for JSON under `study.pair`. No
build or final evaluation runs. A missing file or incompatible source
blocks the comparison. Check each selection separately to isolate it.

Add `--view` to a single selection for a saved CSV view.
An empty history means no successful committed runs for these targets
in this store. Check the [Python result](contracts/script-v1.md#saved-study-history)
or review the ordinary preview before considering a build.

For a standalone receipt, use `tu runs project` to find successful
validation runs by reference, subject and Git revision. Use
`tu run project RUN_ID` to inspect the plan and input runs. For full
commit and plan IDs in scripts use `tu runs project --json`. A single
plan can cover several runs.

```bash
tu resume project replay.json --from-plan "$VALIDATION_PLAN"
```

For a previously authorized final comparison built separately,
add `--include-final --from-plan "$FINAL_PLAN"`. If both panels used
one plan, add only `--include-final`. The Python equivalent for
validation is `project.resume(receipt, from_plans=[validation_plan])`.
The agent operation accepts the same list. You can request the saved
CSV view with `--view` or inspect a linked report with `--followup N`.
If you have a validation receipt and do not know whether the author
saved a CSV view, use `--view-if-present` for the first page. A
single inspection handles both formats. Keep final checks separate.

Check the local run IDs, coverage and objectives in this response.
The selected files have to survive the full input and output checks.
If they are missing, use the ordinary preview to decide whether to
rebuild. Historical inspection cannot build or change which products
the workspace uses. [How this works](decisions/project-history.md).

### Inspect a paired prediction

In the adopted digit project, build benchmarks/validation-errors
after checking the plan. A trusted local client can read the same
case as the workspace. Pass a case ID from your validation table
as the first argument to this script.

```python
import sys
from tuldok_project import v1

with v1.Project("project") as project:
    case = project.compare("validation-errors", "five", "centroid", "error", case=sys.argv[1])
    baseline = case.get("comparison", {})
    print(case["trace"], case["reason"])
    print(baseline.get("trace"), baseline.get("trace_reason") or baseline.get("reason"))
```

Select a case on the current page. For repeated IDs also pass
case_group with its full group string. Each trace contains step,
target, prediction and optional metric value. A missing trace can
coexist with a valid paired count. Inspect reason for an unavailable
comparison and trace_reason for a missing baseline prediction.
Keep checkpoint sequences separate. Earlier clients can ignore the
additional keys. On earlier servers there is no baseline trace.
