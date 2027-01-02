# Research projects from a clean checkout

For the interactive workflow, start with [From a question to a shared finding](researcher-quickstart.md).
For a short exercise on a received study, try the [research walkthrough](research-walkthrough.md).
For CPU measurements against direct PyTorch and DVC, see the
[matched comparison and reproduction instructions](plans/single-computer-ai-research/plan.md#repeat-the-comparison).
This guide covers the local Linux research workspace. Use a trusted Git
checkout. A build executes project code with your user permissions.
Read commands, installation instructions and data licences before approving
work. Check scripts even when their runtime was previously approved.

## Install a private research profile

Use Linux or WSL2 with Git, Python 3.10+ with venv and pip, and
PostgreSQL 16–18. Python 3.12 matches the text study below. Make
`pg_ctl`, `initdb` and `psql` available on PATH or through
`pg_config`. Use your own account. The installer creates a new
directory outside Git and starts a private PostgreSQL service on a
local socket. No system service or shell startup files change.

From a **trusted Tuldok checkout**, choose a short, permanent path.
The command below allows downloads of the application requirements.
For offline installation replace `--online` with `--wheels "$WHEELS"`
using a local directory of compatible wheels including dependencies.

```sh
PROFILE="$HOME/.local/share/tu"
python3 -I scripts/install_research.py --directory "$PROFILE" --online
export PATH="$PROFILE/bin:$PATH"
tu doctor
```

The installer uses wheel packages and ignores pip configuration.
On a connected machine with the same Python and platform you can
prepare offline wheels for the application and the Python 3.12 example
with `python3 -m pip download --only-binary=:all: --dest "$WHEELS" -r requirements.txt numpy==2.3.5`.
An incomplete wheel set fails before database initialization. Add the
missing wheels and retry. Use a new profile path if a directory already
exists. Never delete a profile to fix a missing package.

`bin/tu` uses this checkout's code, a private application interpreter,
settings, database and product storage. Keep the profile and checkout
in place. Updating the checkout changes the running tool on the next
invocation. Protect the directory, which contains the database and local
credentials. Keep research interpreters separate. Use `tu profile desktop`
with Tk and a graphical session for the browser workflow below.

New installations also prepare a private `$PROFILE/bytecode` directory
to reduce startup time when you repeat a command. Python checks the
source content before using cached modules. Editing the checkout still
takes effect on the next invocation, even if a file's size and date
stay the same. The launcher reads this cache without updating it.
Changed modules can take longer to load. If preparation fails, installation
continues with ordinary imports. The cache holds executable code. Keep
it private and leave it out of study archives. Existing installations
keep their current launcher and need no migration.

In another shell repeat the PATH export or call `"$PROFILE/bin/tu"`
directly. Use `tu profile status` to inspect the service, `tu profile start`
when stopped and `tu profile stop` after closing workspaces and completing
runs. There is no automatic start on login. If database initialization
failed after installing the launcher, inspect the status and
`$PROFILE/pg/postgres.log` before attempting recovery.

**Existing users** can keep using the manual setup below. No migration
is required. The installed launcher selects its own settings and database
even when the shell has other Tuldok defaults. A new profile starts with
empty storage. To keep existing bindings and products use the original
interpreter and configuration. Avoid mixing a database from one profile
with storage from another.

### Find other studies inside Map

The main tree shows just the open project's recipes. For example, Small
research experiments contains vision, two adapter families, control and
sound. JEPA belongs to other projects. You can browse them in the same
workspace. Run `tu profile desktop`. Before opening a project, click
**Choose research library…** and select your private
`Research comparisons.map.json`. Open a project and check the study
count in the picker. The picker keeps that path until you quit or use
**Clear selection** between projects. Clearing leaves the file intact.

You can also supply the collection at launch.

```sh
tu profile desktop --research-library "$HOME/Documents/Tuldok Research/Research comparisons.map.json"
```

To discover studies during startup, select a trusted directory and a
private JSON destination. This writes the library. The plain command
above only reads the file.

```sh
tu profile desktop --research-library "$HOME/studies.map.json" --refresh-from "$HOME/studies"
```

You can open a project as soon as the picker appears. The scan includes
committed projects and local branch tips under the selected root, like
[`refresh-map --branches`](#find-experiments-on-other-branches).
Keep the JSON private since it includes branch names. Discovery runs
once and can finish after you close the window. The profile command
leaves any separate HTML map alone.

If the scan finds changes while a project is open, choose **Reload
library** in the picker. Save browser edits, then refresh your browser.
The project, worker and running jobs stay open. If the file did not
exist when you opened the project, use the same steps after the scan
creates it. If discovery fails, you can still use the previously
loaded Map. Check the picker message and the selected directory.
To change the selected file, wait for discovery and close the project.

Sign in as the local owner. Enter `JEPA` in the **Map** search box and
choose **Search library** beside it. Or open **Research library** first
and search there. A study can match by ID even when its title uses a
different name. Choose **JEPA · forecast with or without actions** to
see the design and its branches. Follow **Parents and inputs** for the
selected model. **Earlier studies** describes research history. Only
an explicit import identifies a transfer between saved projects.

To trace the project you have open, choose **Research library** and
then **Saved studies** beside **Models**. When the project has no models,
its saved entries appear directly. Choose a branch and revision to open
its recorded history. The list matches project IDs, so it can find a
renamed study and excludes unrelated projects with the same title. It
appears only when a loaded collection has a matching ID. **Back to open
project** returns to the working copy and your selected recipe.

For example, in the retained collection, open Small research experiments
and select the saved `fix/model-ancestry` entry. Follow **Earlier Git
revisions** to `main`.

To browse the whole collection without a search, choose **Map** →
**Research library** → **Study branches**. Expand **Plume world model**
and select **JEPA · forecast with or without actions**. Choose **Models**
to see the nine models in that study. **Small research experiments**
has its own branch for adapter research.

The overview groups saved studies by their recorded research links.
Each follow-up names its source and the role of that source. A study
with several sources appears under each one. Its descendants expand
only at the first occurrence. Select any occurrence to see all its
sources and follow-ups. Open **Study branches** again to return to
the same occurrence. Entries without study links have a separate
section. **Back to study list** restores your previous search.

To see where the code split, choose **Git branches**. The overview
uses recorded commits from each map file separately. A merge can
appear below both earlier revisions. If two starting revisions share
an unindexed commit on their recorded first-parent paths, look for
**Shared Git ancestor**. The heading gives its full commit ID. Read
the distance on each row to see how far the branch advanced. The
overview groups starts by their nearest shared ancestor. Earlier
history outside the recorded paths can be missing.

For example, search for **Scalar calibration fits** in the retained
collection, then choose **Git branches**. The selected JEPA study and
the direct prediction study share a starting commit. In
**Study branches** they have no recorded follow-ups. To add
branches from another checkout, [refresh the
collection](#find-experiments-on-other-branches) first.

Choose **Study family** in the middle column to trace a question across
studies. An analysis without models opens in this view automatically.
Read the **Study path** from the earliest linked study down to the
selection. When a study draws on several sources, each appears under
**Earlier sources** with its recorded role. Choose one to continue
backwards. **Follow-ups** shows the next branches from the selection.
**Compared studies** lets you move between controls in either direction.
The same links appear under **Compared studies** in the model details.
Use **Compared with** there for comparisons of individual models.
From model details, a study link opens the other study at its first model
or its family view when it has no models. A comparison alone says
nothing about which model supplied weights.
Choose **Models** to return to the model diagram when available.

If the only recorded connections are Git revisions, choose **Git
history** beside **Models**. Follow a source revision in either
direction. A shared source commit alone tells you nothing about
which trained weights a model used. When study links are also
available, use **Study family** and look in the details for Git links.

In the retained collection, search for `Does steering explain`. Choose
**Twelve-pair replication** to see how the JEPA question developed from
the original plume study. An inventory link identifies a data source.
Use the exact model and run records to establish weight inheritance.
An entry with no recorded links stays separate even if its name or
seed matches another study.

The library shows a read-only snapshot captured when you open the
project. The project tree and its build commands still belong to
the open project. Each saved diagram shows the whole study up to 256
nodes. Use the list and relationship links for larger studies.
Sign-out clears the browser's collection. Only reopening the project or
choosing **Reload library** locally captures a refreshed file. A failed
reload preserves the open snapshot. For a one-off view use **Map → Research library
→ Open maps** and select the JSON manually.

Keep this JSON private. The desktop serves its map data to the local
owner's browser session, including names, revisions, recorded inputs
and comparisons. Choose a trusted regular file up to 8 MiB. The browser
cannot specify a path or follow local report links through this reader.

### Open a saved research map alongside the project

The workspace shows the active project. To explore branches across a saved
collection, include the path to its trusted HTML map in your launcher.

```sh
tu profile desktop --research-map "$HOME/Documents/Tuldok Research/Research map.html"
```

Choose **Open research map** in the desktop picker. It opens the local page
in your browser, even before you choose a project. Check the path displayed
under the button. HTML can run scripts, so use a file you trust and control.
Use a regular `.html` file, keep its reports beside it and refresh the browser
after updating the collection. Changes to the active project will appear in
the saved map only after you update that file.

This shortcut works across project changes in the picker. Include the option
each time you launch it. The picker keeps the path out of project files,
profile settings, server responses and exports. Omit the option to hide the
shortcut.

### Check a received project before running it

From the full Tuldok Git clone, with compatible local wheels, prepare
a fresh study interpreter. The first check should flag missing NumPy.

```sh
python3 -m venv "$PROFILE/example"
CPU="$PROFILE/example/bin/python"
PROJECT=examples/text-intents/project
tu doctor "$PROJECT" --interpreter "$CPU" --benchmark routing
```

Review the requested version. Install it only in the study interpreter.

```sh
"$CPU" -m pip install --no-index --find-links "$WHEELS" numpy==2.3.5
tu doctor "$PROJECT" --interpreter "$CPU" --benchmark routing
tu connect "$PROJECT" cpu "$CPU"
tu plan "$PROJECT" --all
tu build "$PROJECT" --all
tu assess "$PROJECT" routing
```

Review the plan before approving the build. Expect seven targets and
eight runs because the benchmark has two subjects. The assessment should
match 12 statistics and show the original missed objective. Repeating
the plan should schedule zero work.

Use `tu plan "$PROJECT" --all --impact` for a quick count of
[current recipes and pending evaluations](contracts/script-v1.md#preview-the-impact-of-an-edit).
For example, a change limited to the evaluator can reuse the
trained recipes. Review the full plan before starting work.

`tu doctor` checks application package metadata, Git availability, a
local database query and product storage. Supply a folder to check
project definitions. With `--interpreter`, it starts the **trusted**
Python in isolation with CUDA hidden and compares Python and package
versions. Select `--environment NAME` if there are several. This leaves
the binding unchanged. Packages, hardware, data access, available memory
and device compatibility still require review before a build.

When testing a restored project, use a separate database and set
`TULDOK_PROJECT_HOME` to the restored storage. Before trusting the copy,
run this check with the original storage disconnected if possible.

```sh
tu doctor "$PROJECT" --check-run-paths
```

This checks recorded run and product directories, including interrupted
attempts and older products, against their expected locations under
the selected home. The check requires recorded runs. Missing directories,
links below the home, mismatched IDs and paths elsewhere fail this
single-home test. A project deliberately spread over multiple locations
can still work while failing this test. No binding or directory changes.

Keep the original storage until you have verified the copy. Changing
`TULDOK_PROJECT_HOME` affects future writes. Opening a copied checkout
with `--rebind` leaves recorded run and product paths untouched. An
apparently successful read may still depend on the original disk.
Restore the recorded layout if needed. Check the contents separately
with the [checkpoint checks](contracts/project-folder.md#continuing-training-from-a-checkpoint)
and the study's own verifier. [The plume restoration](plans/single-computer-ai-research/r16-relocated-recovery.md)
illustrates the difference.

Use `--benchmark NAME` to check a committed summary against the current
benchmark definition before spending training time. If the summary
requires earlier definitions, keep the cited Git history and project
layout. Copying the folder into a new repository loses this evidence.
The preflight checks up to 32 distinct legacy citations. It never
recomputes results or verifies a scientific claim. Use `tu assess` after
a build for actual comparisons.

The checks continue when the database is unavailable. The command
exits with 1 if any check fails and 2 on usage errors. With `--json`
each check reports a name, `ok`, detail and optional corrective action.
A skipped runtime has `ok: null` and does not fail the other checks.

## Faster starts for repeated Python runs

If your project declares `install.requirements` and you plan to start
many fresh trainers or evaluators, you can have uv compile the installed
packages once. Pick an environment name from `tu environments "$PROJECT"`.
For a new environment called `python`, review the commands first.

```sh
tu set-up "$PROJECT" python --compile-bytecode --dry-run
tu set-up "$PROJECT" python --compile-bytecode
```

Review package sources before installation. Omit the flag to keep
the usual setup cost. Existing connections and profiles need no
changes. Projects without installation instructions still use
`tu connect`. Keep an interpreter used for a saved run intact.

On one Linux workstation, [18 CPU decoder restarts](plans/single-computer-ai-research/b21-startup.json)
showed a tradeoff. Compiling packages added about 5.6 seconds to
installation and used 124 MiB. Median time from launching the trainer
through its first resumed update fell from 4.68 to 2.60 seconds.
About three such starts would repay the setup time. Direct PyTorch
using the same compiled packages took 2.62 seconds. These timings
exclude project review, queueing and checkpoint staging. Your savings
depend on the packages and whether they already have bytecode.

## CPU steps in a CUDA environment

After a successful CUDA environment check, you can edit a CPU evaluator
and reuse a trained GPU model while the GPU is busy or hidden. Check
`tu plan` first. If the plan shows zero GPU steps, the build can check
the shared interpreter and package versions with CUDA hidden. It keeps
the last hardware check and runs the evaluator without reserving the
GPU. The saved device details describe that earlier check.

For a benchmark with several independent CPU subjects, try
`tu build project benchmarks/validation --evaluation-jobs 2`. Each
evaluation needs its own memory and thread budget. Keep the default
of one if your code writes to shared locations. See
[concurrent evaluation and cancellation](contracts/project-folder.md#score-cpu-subjects-together).

If the interpreter changed or the binding failed its last check, verify
the environment again with the intended device visible. Each GPU command
still checks its selected device under the GPU reservation before launch.

## Offline setup

The candidate verification uses Python 3.12 with venv and Tk, Git, a browser
and PostgreSQL 16 with its server tools on PATH. Set `WHEELS` to an existing
local directory with compatible wheels for `requirements.txt` and its
dependencies. For the example include NumPy 2.3.5. Use a new private directory
outside the checkout. Run these commands from the Tuldok repository.

```sh
umask 077
PRIVATE="$(mktemp -d)"
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links "$WHEELS" -r requirements.txt
.venv/bin/python -m pip check
python3 -m venv "$PRIVATE/cpu"
CPU="$PRIVATE/cpu/bin/python"
"$CPU" -m pip install --no-index --find-links "$WHEELS" numpy==2.3.5
export TULDOK_PROJECT_HOME="$PRIVATE/products"
export TULDOK_SETTINGS="$PRIVATE/settings.json"
.venv/bin/python scripts/local_postgres.py init --directory "$PRIVATE/pg"
eval "$(.venv/bin/python scripts/local_postgres.py env --directory "$PRIVATE/pg")"
.venv/bin/python -m tuldok_project check examples/text-intents/project
.venv/bin/python -m tuldok_project.desktop
```

For lasting work choose permanent private storage instead of a temporary
directory. Retain the value of `PRIVATE` and the database directory. On later
starts use `start` in place of `init` and repeat the two exports and the
`env` command in that shell. If installation reports a missing wheel,
check the wheelhouse and Python version. Connect an existing interpreter
in **Train**. Automatic environment installers and project programs may
need a network unless configured offline.

Configured CLI commands refuse with usage status 2 when the database setting
is absent or the PostgreSQL Python client is unavailable. Use the installed
Tuldok profile above before planning or running work. These refusals do not
install dependencies, connect to a database or produce an execution plan;
`--json` does not turn a missing prerequisite into a successful result.

## Trace model ancestry across saved studies

Models appear in training order within their sections. Each child has
its own line from the shared design branch. For example, if Vision 17
has LoRA 17 and 4-bit LoRA 17 beneath it, both start from Vision 17.
Select a child to see which models it actually consumes as inputs.
Independent seeds can sit side by side without a connecting line.
Clear the list filters to see a hidden parent.

On the workspace Map, select a recipe to inspect its design parent,
inputs and children. Use `derived_from` for a design branch. Record
actual inputs separately under `run.inputs`, including when the same
recipe is both. Repeated seeds do not establish parentage.

For a derived recipe, expand **Design ancestry** in the drawer. Follow
the path from the first recorded design to the selected model. Open
any earlier recipe by name. Each step shows whether the design parent
also supplied an input. For example, two adapters can share a design
parent while the second uses the first adapter's weights. Look under
**Takes as input** for that separate link. The path describes recipe
definitions. Use run history to check the weights used by a particular fit.

In the active project's **Map**, select a recipe and scroll to
**Results**. Each benchmark lists the subjects it evaluates separately.
For example, two rollout lengths can use one trained model. When the
track has several subjects for one model, the drawer identifies which
subject supplied the displayed value. The map chooses the highest
eligible value for a higher-is-better metric and the lowest otherwise.
The result tables show medians even when the track uses another statistic.

Use **Open evaluation** to inspect a subject in Benchmarks. Return using
**On the map** or **View recipes/…**. A subject can have no ungrouped
results yet. If Tuldok cannot verify the measurements against the
current definition, **Review benchmark** shows where to investigate.
A recorded evaluation does not by itself establish a new training run.

For a private library with separate projects, create a local
`studies.json` list. Each study has an ID, title and report. Add a
project directory and revision to include its recipe definitions.
The paths below are relative to the directory of the new HTML file.

```json
[
  {"id": "vision", "title": "Vision and adapters", "report": "vision/README.md",
   "project": "vision/project", "revision": "pilot", "fields": {"rank": "Adapter rank"}},
  {"id": "analysis", "title": "Error analysis", "report": "analysis/results.html", "follows": "vision"}
]
```

From the Tuldok checkout run

```sh
python -m scripts.research_map "$library/studies.json" "$library/Research map.html"
```

Open the new file locally. Search by name, recipe ID or seed.
The left column groups related research questions using `follows`.
Only the model tree describes design and input links. The inspector
shows every parent even when the tree groups a child under just one.
Recipe IDs are local to one study. Counts include templates and can
include the same model in several revisions.

To trace copies between projects, add an `imports` list to the
receiving study. Each entry names a supplier study and three local
paths. For example, a transfer study using the vision project above
could contain the following entry.

```json
{"study":"vision", "receipt":"transfer/adoption.json",
 "source_products":"vision/saved", "products":"transfer/saved"}
```

Keep the completed `tu adopt --from-products --json` receipt and both
`tu products --save-to` exports. Save the receiving products before
replacing them. Include only recipe transfers, up to 256 file pairs per
receipt. The generator checks the project, recipe and run identities,
verifies both output trees and compares the copied files with the
receipt. Select **Imported from** or **Copied to** to follow a transfer
in either direction. Search by either run ID to find the import.
The page embeds run IDs and source metadata. Keep the original receipt
private because it can include absolute paths.

The check establishes matching bytes given trusted inventories and
receipts. It cannot authenticate authorship. Review the indexed recipe
against the source run revision and check each consumer's recorded
inputs before drawing conclusions about training.

For an explicit fork outside a project, a study can list `checkpoints`.
Give each an `id`, `title`, relative file `path`, expected `sha256` and
optional `parent` ID within the study. The generator verifies those
bytes and hashes the recipe files. Authors supply the revision label,
study relationships and checkpoint parentage. Consult the source run
records before claiming a fit consumed particular weights. Use trusted,
stationary local copies. The page embeds names, paths, seeds and any
inline settings named in `fields`. Keep the page private and regenerate
it under a fresh name after changing the collection.

## Exclude an invalid analysis from conclusions

A successful command can produce unusable evidence. For example, the
[JEPA control study](plans/single-computer-ai-research/w73-study-exclusion.md)
produced complete files with the two mass labels reversed. Keep the
run so others can diagnose it. Use an exclusion for a known flaw.
A valid experiment that disproves a hypothesis is still evidence.

In **Map → Research library**, open the study and copy **Project ID**
and **Indexed revision**. Check the private library before citing a
result. Use the full revision, even when two entries have the same title.

```sh
tu review-study "$LIBRARY" "$PROJECT_ID" "$REVISION"
```

The read exits 3 for **Excluded from conclusions** or **Review excluded
source**. The latter means one or more recorded product inventories
lead to an excluded revision. Inspect which inputs were actually used.
The nearest matching exclusion is shown. Git parents, comparisons and
project-only links do not carry a warning. Exit 1 means the check failed,
including when the entry is missing. Exit 0 means no exclusion was found
in this library. Missing source history can hide a problem.

When you establish an error, keep a copy of the library, then record the
reason in its JSON file. Anyone receiving that library can read the note.

```sh
tu review-study "$LIBRARY" "$PROJECT_ID" "$REVISION" --exclude "Mass labels were reversed."
```

Recording the same reason again succeeds without rewriting. A different
reason is refused. For a mistaken note, edit a private copy of the JSON
and remove the `exclusion` field from every matching entry. Recheck it
before using that copy. Reload the collection to see changes. Search
for **Excluded from conclusions**, **Review excluded source** or words
in the reason. Include the library explicitly in a private backup to
carry the decision forward.

This check uses the named library. It cannot block an independent script
or comparison that never consults the library. Ordinary product checks
still report file integrity. Older viewers can omit the warning. For
automation use the [Python check](contracts/script-v1.md#review-an-archived-study)
or require the read command above to succeed before proceeding.

## Inspect and reproduce

1. **Open project** and select `examples/text-intents/project/tuldok.json`.
   **Open workspace** opens the local browser. Copy **Get sign-in code**
   into **Session**. Leave the picker open.
2. Read the question, published statistics and objectives on **Benchmarks**.
   Click a point. Before a build, the summary is available and individual
   measurements need a local run. **Map** shows the parent training policy.
3. Connect `$CPU` in **Train** using its absolute path. In **Overview**
   select **Test class probabilities** and review the plan. Build that test,
   then plan all of this small study. Expect two jobs followed by six.
   Follow the [walkthrough](../examples/text-intents/README.md) to inspect
   a failure, change a recipe and run only the affected dependencies.
4. On **Benchmarks** a match means local statistics agree with committed
   values under the declared tolerances. It can also describe the original
   runs. Record the revision, fresh database, independent inputs and machine
   used for a replication. Inspect the objective separately. The baseline
   misses one case even on a successful replay. Plan again for zero work.

## Run a paired model experiment

The [byte decoder walkthrough](../examples/byte-decoder/) runs a small
CPU check or a 50.6M parameter model on local Python sources. It pairs
two attention windows at equal estimated compute, compares against
direct PyTorch, generates samples and checks which cases got worse.
Use [the smaller regression study](../examples/ablation-matrix/) to
learn the same CLI and Python workflow with three variants.

With inspection and edit access, open **Benchmarks** and expand
**Prepare a paired study**. Select the study's design JSON and choose
**Review study**. Check the source recipe, validation benchmark, seeds,
settings to override and cost of each fit. **Keep as unsaved edits**
opens the generated benchmark on Overview. Review the generated recipes
for private settings before saving. Save and commit the definitions,
then review the build plan and run the validation benchmark.

Once the paired models have been scored, open **Benchmarks**, choose
the validation benchmark and expand **Compare paired seeds**. Select
the original design JSON and choose **Check results**. The server
checks local runs against the design without starting work. Review
the candidate minus control difference, interval, warnings and worst
cases. A positive loss difference means the candidate did worse.
Individual cases and repeated seeds answer different questions.

Check how many cases got worse on every seed. A second list shows
**Regressions despite a tied or better mean** when results go in
opposite directions. For example, a loss change of −6 on one seed
and +5 on another averages −0.5. The list selects the +5 seed so
you can investigate what went wrong. These counts describe the
observed seeds. Keep the full comparison and interval.

To investigate a regression, choose a seed under the case and click
**Inspect pair**. For repeated measurements, select the full group
as well. The seed value averages all its groups. The opened measurement
can have a different sign. Compare both scores, expand their sources
and open the producing runs to check settings and inputs. Prediction
traces appear when the evaluator recorded them. Check the matrix again
after a rebuild.

Look for **Groups moved in opposite directions** when a scene has
several views or possible futures. **Inspect pair** there opens the
worst reading for that scene and seed, even if the average improved.
For this to work, keep the individual measurements. For example,
declare `"summary": {"group_by": ["future"]}` and record two rows
with the same case and metric but different groups,
`{"future":"continue"}` and `{"future":"turn"}`. A saved average
alone cannot recover those differences.

If the design includes a final benchmark, save and commit validation
results first. Check them again and expand **Choose a finalist**.
Use your selection rule to pick one candidate. **Review final evaluation**
shows the candidate and control fits to reuse. Keep the new benchmark,
save, commit and review the plan. Expect evaluations only. After the
build, choose the final benchmark and the same finalist to inspect
the [paired results](contracts/project-folder.md#review-and-interpretation).

If the benchmark records another outcome, use
`tu uncertainty PROJECT PRIMARY --matrix DESIGN --arm ARM --unit fit --final --secondary-metric METRIC`
for a fixed panel of paired fits. Keep the unit and grouping from your
design. The [JEPA comparison](plans/single-computer-ai-research/plan.md#s5-results)
checks whether the models predicted the effect of turning as well as
the final density. The check keeps the primary estimate and verifies
that each outcome covers the same cases.

If you fit several readouts per trained model, keep each calibration
sample's identity in the result rows. Use
[`tu sample-sensitivity`](contracts/project-folder.md#calibration-sample-sensitivity)
to see whether a different sample changes which model wins. Each
paired training seed still gets one vote in the fit interval.

To see which weights changed, run
`tu compare-weights PROJECT CANDIDATE model.safetensors BASELINE model.safetensors`
with the two finished run IDs. The [full weight scan](contracts/project-folder.md#scan-large-checkpoints-locally)
also accepts sharded indexes and compares up to one billion matched
parameters. Use `--engine numpy` for faster CPU scans when NumPy is
installed in the application interpreter.

The [character flow walkthrough](../examples/character-flow/) trains
an image generator on Kuzushiji-MNIST. Compare two conditioning methods
with identical starting noise, inspect intermediate images, recover
averaged weights after an interruption and replay the result offline.

The [plume world model](../examples/plume-world/) predicts a moving
density field under two possible command sequences. Compare a local
average with mass-conserving transport, track errors over 48 steps
and [inspect a difficult scene](plans/single-computer-ai-research/s1-scene-33.html)
offline with synchronized controls.

## Resume an interrupted training run

For a committed recipe that saved checkpoints, inspect the run and
choose a step. Replace RUN with its ID or a unique prefix of six or
more characters. Replace STEP with a listed step. Pick a new review
file outside the project and its Git repository.

```sh
tu run "$PROJECT" RUN
tu plan "$PROJECT" --continue-at RUN STEP --save-review "$PROFILE/resume.json"
```

Check the recipe, step, identity and code before continuing. If you
have since changed the trainer, inspect the original commit with
`tu run "$PROJECT" RUN --json`. To use that code explicitly, include
`--parent-commit FULL_COMMIT_ID` in the plan. To launch the saved
selection, run `tu build "$PROJECT" --review "$PROFILE/resume.json"`
and confirm. The separate `--recover` option plans a rebuild from
the beginning. See the [continuation rules](contracts/project-folder.md)
for verification and failure handling.

## Keep exploratory results before recovery

When a benchmark reuses an adopted file or a scratch run, keep its
outputs and input receipts privately. To see what a verified handoff
could cost, preview recovery on the benchmark. For example, the plume
readout follow-up reused 24 frozen models. Recovery would train all
24 again.

```bash
tu products "$PROJECT" --save-to "$copy"
tu plan "$PROJECT" benchmarks/fronts --recover
```

Use a new output directory and substitute your own benchmark.
The preview runs no training. If you need verified evidence, review
the work and available resources before running a recovery build.
A local export preserves the files without establishing training history.

## Add your own PyTorch model

The [model family walkthrough](../examples/model-families/) shows how
to plug a Python model and evaluator into a shared training loop. Try
the state-space synthesizer, depthwise image encoder with text queries,
rank-two adapters on FP32 or packed 4-bit weights, or an on-policy agent
with a custom optimizer. The walkthrough includes a small new model
you can add without changing Tuldok.

## Create a study

Choose **New project** and an empty directory. The picker creates a Git
repository containing `project/tuldok.json`. Put source, dependency locks
and small authorised inputs beside `project/` in your editor. Commit those
files with Git. Use your configured author identity. Describe any external
input's version, checksum, licence and acquisition in the project notes.

* Use **Overview → New definition** to describe an environment, dataset
  and optional annotation task. Build the input. Inspect **Data** and
  **Annotate**. Save human decisions, commit and freeze a reviewed dataset
  when its membership should affect training.
* Create a **Step** for a focused check. Use an executable and arguments
  on separate lines. For example the [check definition](../examples/text-intents/project/steps/check-model.json)
  invokes Python with `check_model.py`, `{inputs.data}` and `{output}`.
  Declare every imported local dependency. A failed check exits nonzero.
  Open the run to inspect standard error. Commit a correction in your editor
  and review a fresh plan on the failed request.
* Add a model, recipe, benchmark and chart. Use **Advanced properties** to
  connect multiple inputs, named outputs and complex settings. See the
  [run contract](contracts/project-folder.md#the-run-block) and
  [case trace](contracts/project-folder.md#inspect-individual-cases).
  Decide metrics, controls, thresholds and replay tolerances before evaluation.
* Keep edits, save and commit, then request the reviewed plan. Use **Train**
  to watch reported progress, free disk and logs. Cancel a request there.
  Replan after interruption. Branch a recipe on **Map**, edit its settings
  and add the new subject to the benchmark. Record interpretation and limits
  alongside the data. Use **Write summary for Git** and review the CSV diff.

## Keep trained outputs

Git saves the study definition and committed results. To keep weights,
traces, samples and checkpoints as well, review the current products and
choose a new folder outside the checkout and Tuldok storage. Allow space
for every file in the selected output directories, including private data
and logs. The listed sizes can cover only declared files.

```bash
tu products "$PROJECT"
mkdir -p "$HOME/Documents/Tuldok Research"
copy="$HOME/Documents/Tuldok Research/first-fit"
tu products "$PROJECT" --save-to "$copy"
tu verify-products "$copy"
```

To find these outputs in **Map → Research library**, keep the SHA-256
of `products.json` separately when saving the original. Choose your
existing private library JSON and preview the change.

```sh
tu map-results "$LIBRARY" --products "$copy" "$INVENTORY_SHA256" --check
tu map-results "$LIBRARY" --products "$copy" "$INVENTORY_SHA256"
```

The preview exits with 3 for changes, 0 when current and 1 on failure.
Repeat `--products DIRECTORY SHA256` to check several copies in one
update. Open the refreshed Map and search for **Saved results** or
paste a digest. Each listed inventory counts only outputs produced by
that project at that exact commit. One inventory can appear under
several revisions. Copies can overlap. A recorded count describes the
time of verification. Verify the copy again before relying on it.

By default the Map keeps counts and inventory digests. Store locations privately
alongside the original digests. A saved product can survive without
a project backup. To recover run history, see
[private project backups](#make-a-private-project-backup).

To follow an evaluation to the exact fit and dataset, use a complete
copy made with `tu products "$PROJECT" --save-to "$new" --with-lineage`.
Keep its own products.json SHA-256. Add `--include-runs` to both the
preview and the update for that copy.

```sh
tu map-results "$LIBRARY" --products "$new" "$NEW_SHA256" --include-runs --check
tu map-results "$LIBRARY" --products "$new" "$NEW_SHA256" --include-runs
```

Reopen the project with that library. In **Map → Research library**,
search for **Recorded runs** or paste a full run ID. **Produced the searched run**
identifies the matching project revision. Other results can be analyses
that cite the run. Choose **Subject model** to follow an evaluation to
its fit. Each **Inputs** button follows one recorded producer. **Used by**
lists each recorded input role across inventories in the same Map file
and project. A second export of the same link counts once. For example,
open a later evaluation and follow its subject to a reused fit. You can
now see the original evaluation alongside the later one. Select either
to inspect its exact run.

**Open recipe** keeps the full run ID selected even when the same recipe
ran twice at that revision. **View recipe design** identifies a recipe
without promising a match to a recorded run. If a consumer is outside
the current study and no single producing study can be identified, the
Map shows its ID without choosing a destination. Expand **Output and
inventory digests** to see the distinct exports that contain the run.
The Map can only show uses included in the saved inventories.

This option keeps complete private inventories in the Map, including
references, run IDs, subjects, commits, output digests and input roles
across revisions. Exports must contain every recorded input and only
committed runs. These records describe saved products. Confirm checkpoint
ancestry separately.

The library has an 8 MiB limit. When a Map update would exceed it,
Tuldok tries compact JSON before refusing the update. This drops
formatting whitespace and keeps all studies, runs and links. Later
updates keep the compact layout when the file has just one line
ending in a newline. A preview with `--check` applies the same size test
without rewriting your file.
If the compact Map still exceeds the limit, the original stays intact.

To keep a growing Map smaller, select the benchmark and its recorded
inputs from a trusted lineage export. This includes the full private
outputs of those dependencies. Pin the new inventory when adding it
to the Map. Keep the full project backup for recovery.

```sh
tu select-products "$copy" --benchmark coasting --with-inputs --save-to "$subset"
tu verify-products "$subset" --trace-benchmark coasting
```

To find a model or evaluation by name, run `tu verify-products "$copy" --index`
and open `first-fit.html` beside the copy. Expand a run for filenames and
sizes or choose **Open folder**. Keep the page private. Move it with the
folder and keep the folder name unchanged so the links still work.

You can also open `products.json` in the copy. Each run ID names the folder containing
that run's files. Move the whole copy to a second drive and verify it
there too. You can verify offline with Tuldok and no running database.
Keep the copy private. Keep the original profile and Git project for
history and continuation. [What gets saved](contracts/project-folder.md#saving-current-products)
includes selection limits and recovery after a failed copy.

To fit a new readout on a model from another project, you can
[import selected weights](contracts/project-folder.md#reuse-saved-outputs)
from this copy. Tuldok verifies the selected runs and copies the files.
The new project treats those weights as adopted inputs. Keep the source
project for training history. Results that depend on the import stay
local as exploratory work.

### Follow a file derived from evaluations

In the [steering swap study](plans/single-computer-ai-research/a69-episode-links.md),
each new score used a trained policy and a committed file of episodes
drawn from two earlier evaluations. The **Subject model** button
leads to the fit. Under **Declared source evaluations**, choose either
earlier evaluation. Follow **Declared uses in later evaluations**
to return. Each link shows the full ID and lets you inspect the
committed file digest.

To add these links for your own study, prepare a
[source declaration](contracts/script-v1.md#trace-a-benchmark-file-to-prior-evaluations)
using your analysis records. Include both the consumer and source
runs in the verified exports. Set `PROJECT` to the project folder
in a checkout that contains the relevant Git history.

```sh
tu map-results "$LIBRARY" --include-runs --source-links "$PROJECT" links.json \
  --products "$earlier" "$EARLIER_SHA256" --products "$later" "$LATER_SHA256" --check
```

Exit 3 means the preview found changes. Review them and repeat without
`--check` to save. Tuldok checks the file and the evaluations. To verify
how the file was made, reproduce the transformation and compare it
with the committed bytes or inspect its contents independently.

### Which saved runs match files in an analysis?

An analysis can rename a trained probe or combine several experiments.
Start with its project directory containing `tuldok.json` and the full
commit ID shown in the Map. Use the saved output directories and
original inventory digests for **every** inventory declared in the
analysis sources. For example, to preview a study with two exports, run

```sh
tu map-results "$LIBRARY" --match-inputs "$analysis" "$revision" \
  --products "$fits" "$FITS_SHA256" --products "$scores" "$SCORES_SHA256" --check
```

Omit `--check` to save. In **Map → Research library**, search for
**Matched inputs**, a file SHA-256 or a run ID. Expand a file to see
every matching run. Open its recipe when the Map links to the exact
source revision and contains the recipe. Multiple runs can produce
identical bytes. A stopped analysis can contain the same files as a
successful one. Check the analysis run separately before drawing
conclusions about what it used.

### Did the replay change the model?

Save each build to its own directory. Compare the copies offline.

```bash
tu compare-products first/outputs replay/outputs
tu compare-products first/outputs replay/outputs --check-weights python --limit 500
```

Start with the changed paths. In the plume JEPA replication, 24 training
runs produced different logs while all saved model and evaluation files
matched byte for byte. In other studies even a changed SafeTensors file
could contain the same values. The second command scans changed SafeTensors
files shown in the report. Increase the limit if paths were omitted.
Check for shared runs and use the [full report](contracts/project-folder.md#compare-two-saved-builds)
to inspect commits before treating this as an independent replay.

### Get the files from this build

After changing an evaluator, check the plan. If only the evaluator should
run, keep `--targets-only` on the build. This refuses a new upstream fit.
Save the result outside the checkout in a private folder.

```bash
tu plan "$PROJECT" benchmarks/chars-validation
tu build "$PROJECT" benchmarks/chars-validation --targets-only --yes --json > "$result"
```

On success the `tuldok_build_result_v1` object lists the selected
`products`, including reused inputs. Match `reference` and `subject`,
then read `directory` and `outputs`. Each row identifies the exact
`run_id` and commit, even if another build has already published a newer
version. It also marks reuse, scratch work and adopted files. If nothing
ran, `steps` is empty and the selected products are still present.
An `exploratory` result needs review before use as evidence. The local
paths are private and historical files can be removed later.

The command requires explicit confirmation with `--yes`. You can use
`--review FILE` with a saved selection. Check the exit status first.
A refusal can leave stdout empty. A failed step returns `ok: false`,
step states and run IDs with an empty product list. Inspect the run logs
locally. A sweep returns `sweep_run` for `tu sweep --run`. Check individual
trial outcomes there even when the schedule finished successfully.

### Return to an earlier evaluator

After committing a return to earlier evaluation code, check whether
you already have scores for the same trained models. In **Benchmarks**,
open **Find a matching evaluation**. Choose the subject and metric,
then select **Check saved scores**. For a loss, you can read the five
largest errors and follow the run link to the original evaluation.
An **Earlier result** leaves the active table and charts unchanged.

To locate the complete files from the terminal, run the following command.

```bash
tu products "$PROJECT" benchmarks/chars-validation --matching
```

Open the output directories in the listing or add
`--save-to "$copy"` to keep an independent copy. The lookup checks
the most recent 16 plans for that benchmark and keeps the current
selection unchanged. A later build can still schedule the evaluator.
If there is no complete match, check the plan before spending more
compute. See [what qualifies](contracts/project-folder.md#finding-an-earlier-evaluation).

To use those scores in your local charts and next build, copy the
full `plan_id` from the JSON lookup into `PLAN`, then restore it.

```bash
tu products "$PROJECT" benchmarks/chars-validation --matching --json
tu restore-evaluation "$PROJECT" chars-validation --expect-plan "$PLAN"
tu plan "$PROJECT" benchmarks/chars-validation
```

Restoration checks again before switching every subject together.
It stops if another plan now matches or if you would lose manually
imported values. The previous runs remain available. This command
does not publish scores or run the evaluator.

If you already know which evaluation to use, you can reach beyond
the 16 most recent plans. Find the full `plan_id` in
`tu runs "$PROJECT" benchmarks/chars-validation --json` and set
`PLAN` to that ID. Preview it first, then restore it if appropriate.

```bash
tu products "$PROJECT" benchmarks/chars-validation --from-plan "$PLAN" --json
tu restore-evaluation "$PROJECT" chars-validation --from-plan "$PLAN"
```

Both commands check only that plan. Even when a newer match exists,
you can choose the older result as long as its files are intact and
its inputs still match. A failed check leaves the selection unchanged.

### Find regressions in saved evaluations

Keep the Git history alongside the saved outputs. For example, in the
character-flow study, check which classes got worse when gating was
added. Use the same seed on both sides. Set `PROJECT` to the project
folder in the received checkout and `copy` to the transferred outputs.

```bash
tu compare-saved-cases "$PROJECT" "$copy" chars-final \
  chars-gate-s17 chars-add-s17 energy --limit 5
```

Energy is lower when the samples fit the data better. A positive
difference means the gated model did worse. The reader ranks the
whole panel before printing five rows. If nothing got worse, the
first row shows the smallest improvement or a tie. Inspect coverage
before drawing conclusions. Repeat with the other paired seeds.

The [offline report](contracts/project-folder.md#compare-saved-cases-offline)
identifies the two evaluations. Open the original project with its
database to trace those evaluations back to the exact fits.

### Does the result hold in each condition?

The plume JEPA replication compared two training objectives with two
ways to read each prediction. To check whether the ranking changed on
turns, run the following in a checkout with the original Git history.
Use the directory containing `products.json` as `$copy`.

```bash
tu compare-saved-conditions "$PROJECT" "$copy" test sharp \
  --arms objective direct jepa --change method magnitude density \
  --split future continue turn
```

For this lower-is-better metric, a negative gap favors JEPA. Read
`Pooled` first, then compare the two futures. A change in sign between
readouts means the average ranking flipped. Check the pooled winner
changes to see how often it flipped on the same case within a seed.
For the [twelve sharp pairs](research/jepa-case-overlap.md), 57 of 64
case means flipped from JEPA to direct. Only 35 also flipped that way
in a strict majority of paired fits. If an omission range crosses zero,
the lead depends on which seed or case you leave out.
The [offline comparison](contracts/project-folder.md#compare-saved-conditions-offline)
uses the settings recorded in Git. Check training history before making
claims about independent fits.

### Compare two saved models offline

For a character-flow copy, see how far the moving average has drifted
from the raw weights in the same fit. Use the recipe names from your
own `products.json`.

```bash
tu compare-saved-weights "$copy" recipes/chars-gate-s17 ema.safetensors \
  recipes/chars-gate-s17 raw.safetensors
```

You can also compare two fits. For a baseline from a second copy, add
`--other-directory "$older_copy"`. The reader checks the two selected
outputs without loading the model or connecting to a database. Use
`--json` for the complete [report and provenance](contracts/project-folder.md#compare-saved-weights-offline).

## Make a private project backup

Choose a trusted, clean Git checkout and its own connected database.
Finish or cancel active work and pending approvals. Keep the checkout,
database and storage stationary. Use a full Git clone with local branches
for every recorded training commit. Install a compatible `pg_dump` on
PATH. Choose a new directory on private local storage, outside the
checkout and product homes. Allow space for the run trees, Git history,
database dump and a temporary bare clone.

```sh
tu backup-project "$PROJECT" "$BACKUP"
```

Save the printed SHA-256 separately. Verify the backup after copying it
to independent storage. This step works offline without a database.

```sh
tu verify-backup "$BACKUP" --expect "$SAVED_SHA256"
```

To find saves from successful fits too, run
`tu verify-backup "$BACKUP" --expect "$SAVED_SHA256" --checkpoints`.
An ordinary receipt can show zero interrupted checkpoints even when
a trainer kept intermediate states in its final product. The optional
[inventory](contracts/script-v1.md) lists published steps by run and
checks the state files offline. Before continuing training, recover the
project and check the interrupted attempt and trainer compatibility.

If verification stops, keep the original and the separately saved
SHA-256. Leave the receipt intact. The same checks run at the start
of `recover-project`.

| What failed | What to check |
| --- | --- |
| Directory or unreadable receipt | Select the folder containing only `backup.json` and `payload`. Check permissions and whether copying finished. |
| Receipt digest | The receipt disagrees with its own digest. Verify the original and copy the complete backup again into a new directory. |
| Separately recorded SHA-256 | Confirm which digest belongs to this backup. Never replace the saved value with one from a copy you are trying to verify. |
| Receipt format or fields | Try the version of Tuldok that wrote the backup. A different version may know about additional fields. This message alone cannot establish that the backup is intact. |
| Payload | Check the transfer, read permissions and space on the destination. Verify the original before retrying the copy. |

The backup includes the selected project schema, repository history
from HEAD, local branches and tags, and recorded run directories. These
include earlier attempts, logs and checkpoints. Private material can
include deleted files, training data, paths, environment settings and
secrets in trainer arguments or logs. Protect the directory as sensitive
data. The backup is unencrypted. Use a reviewed export for sharing.

Preserve external data, Python installations and packages, application
versions, uncommitted scratch sources and other projects separately.
Keep the original files until you have tested recovery. An interrupted
write can leave a partial directory. A missing or invalid receipt fails
verification. Retry in a new directory.

### Keep edited titles and study relationships

A Git scan can rediscover a parent commit. Your explanation of why
a study branched, edited names and report links may live only in
the research library. To keep them, use this form of the backup
command with a new destination. It includes **the entire private
library**, including entries about unrelated projects. It leaves
linked files and other projects' training histories where they are.

```sh
tu backup-project "$PROJECT" "$BACKUP" --include-library "$LIBRARY"
```

Choose an existing research map JSON containing the current project
and Git commit. If needed, preview changes with
`tu refresh-map "$LIBRARY" "$CHECKOUT" --branches --check`, then
refresh without `--check`. Keep copies of the linked reports separately.
Use a Tuldok version supporting this option for verification and recovery.

After verifying the backup, copy `payload/research.map.json` to a new
private location. Select that copy with **Choose research library…**
before opening the recovered project. If you see the same title twice
in **Research library**, choose **Desktop collection** for saved study
links. **Open project** shows the current working copy. Leave the sealed
original untouched. Refresh the working copy of the library when you add
new experiments.

### Rehearse recovery

Use a trusted backup and a fresh, empty local database. Set PGHOST,
PGPORT, PGUSER and PGDATABASE for that database and point
TULDOK_DATABASE_URL at the same instance. Use standard PostgreSQL
credential handling. Choose new paths for CHECKOUT and NEW_HOME.
Use the verified receipt's `folder` under CHECKOUT as PROJECT.

```sh
tu verify-backup "$BACKUP" --expect "$SAVED_SHA256"
git clone "$BACKUP/payload/project.bundle" "$CHECKOUT"
pg_restore --no-owner --exit-on-error --dbname "$PGDATABASE" "$BACKUP/payload/history.dump"
cp -aT --no-clobber "$BACKUP/payload/products" "$NEW_HOME"
export TULDOK_PROJECT_HOME="$NEW_HOME"
```

The database records absolute run paths. For a new storage location use
a version with `tu relocate-runs`. Preview with `tu relocate-runs "$PROJECT"`,
check the proposed paths, then repeat with `--apply "$REVIEW"` using
the printed review ID. Rebind a moved checkout separately with
`tu runs "$PROJECT" --rebind`. Keep the source storage disconnected while
checking results. Recheck environments and repeat the study verifier
and plans before resuming work. See the [two recovery trials](plans/single-computer-ai-research/r18-project-backup.md).

## Hand off a revision

Commit saved research files in the picker. Manage source, conflicts, large
changes and staging in Git. Use **Export Git history** on a full clone for
source citations. The review checks declared paths and history. It cannot
find undeclared dependencies, prove that third-party data is obtainable or
review history for secrets. A snapshot omits the old commits. Inspect Git
history for private data, credentials and old generated files before sharing.

The declared `code_root` must reach a directory in the committed tree.
If it uses a relative symbolic link, commit the link and its shareable
destination or point the manifest directly at the tracked directory.
An ignored local link disappears when the recipient clones the bundle.
Sharing review also prepares a temporary Git archive with the build's
code selection. If a selected path or required source is missing, check
`export-ignore` in committed `.gitattributes` files and include any link
targets in the selection. Keep private files outside the repository.

Both export modes check the declared source paths of each runnable
definition, including earlier work marked `yes` or `after-inputs`. This
applies even if you omit `code_paths`. For a script reached through a
directory link, include the link and its destination. Check `.gitignore`
if a required file exists only on your machine. A relative import also
needs its source in the build archive. Earlier work marked `no` or
`needs-work` can still be shared with its documented limitations.
Review any historical dependency warnings with the recipient.

Both exports require every `code_paths` entry in `tuldok.json` to be a
committed regular file or a directory containing one, even if no definition
mentions it. Commit only shareable code. Remove local-only paths from the
manifest and commit that edit. For private datasets use an absolute import
source and document access and setup separately. Keep sensitive path names
out of shared definitions. A recipient must supply the external files.

A recipient can use `git clone /path/to/study.bundle study` in a fresh
installation and open `study/project/tuldok.json`. Keep generated products,
settings, login codes, interpreters and PostgreSQL private. To stop, close
the workspace in the picker after any builds have finished, quit the picker,
then run

```sh
.venv/bin/python scripts/local_postgres.py stop --directory "$PRIVATE/pg"
```

For a scripted end-to-end check with a second application checkout see
[Rehearse collaboration](../examples/text-intents/README.md#rehearse-collaboration-from-scratch).

## Recover a private project in one command

Use the directory made by `tu backup-project` and the SHA-256 you
kept separately at capture. **Only recover a backup you trust.**
The database dump can execute SQL with your local role's privileges.
The digest establishes which bytes you selected. It cannot establish
trust in the author or in the training code.

If your Map is missing an archived experiment, recover its **source
only** into a new directory. This works without PostgreSQL, a database
driver or an existing Map. It reads the entire archive for integrity
and needs temporary space for the Git bundle and checkout. It never
imports the dump, runs a trainer or copies the product store.

```sh
tu recover-project "$BACKUP" "$CHECKOUT" --expect "$SAVED_SHA256" --source-only
tu refresh-map "$LIBRARY" "$CHECKOUT" --branches --check
tu refresh-map "$LIBRARY" "$CHECKOUT" --branches
```

The preview exits with status 3 when it finds changes. Review the
branch names before applying them. The scan includes earlier branch
tips and analyses with committed definitions. A newly visible Git parent
describes source history. Check training inputs separately for evidence
of inherited weights. The recovered project keeps its original ID.
Avoid rebinding an existing live project when inspecting the copy.

For **full recovery**, use a different, unused checkout.
Choose a fresh local profile for a rehearsal. Configure
`TULDOK_DATABASE_URL` and `TULDOK_PROJECT_HOME` for that profile.
Install Git and compatible PostgreSQL clients (`pg_restore` and
`psql`) on PATH. The database role must be able to create schemas.
Allow space for a private copy of the backup, an expanded database
dump in temporary storage, the checkout and the restored database.
Choose a new checkout outside both the project home and the backup.

```sh
tu recover-project "$BACKUP" "$CHECKOUT" --expect "$SAVED_SHA256"
```

If Tuldok cannot open PostgreSQL, check that the server is running.
Compare the host or socket, port, database and login with the selected
local profile. Check for an override in `TULDOK_DATABASE_URL` or
`--database-url`. Keep credentials out of shared logs. Correct the
connection and retry with the original backup and digest.

Open the printed folder in the same profile. The operation keeps
local Git branches, tags, recorded runs, saved products and interrupted
checkpoints. It refuses an existing project schema, project storage
directory or checkout. It leaves other projects alone.

Check `git -C "$CHECKOUT" status --short --branch` before the next edit.
New backups remember the active branch even if several experiments
share a starting commit. A detached HEAD stays detached. Create a branch
with `git -C "$CHECKOUT" switch -c next-experiment` to keep new commits
on their own line. Older backups identify the commit alone. Recovery
warns when it has to select a branch for you.

Check local interpreter bindings, external training data and paths
in your own code before building. Review `tu doctor PROJECT`, your
study verifier and `tu plan PROJECT TARGET`. Choose any continuation
explicitly. Recovery doesn't start training.

Keep the backup until you have checked the result. A crash or disk
error can leave a directory or a temporary database schema behind.
Check the profile before retrying and use fresh destinations if in
doubt. See the [Python interface](contracts/script-v1.md#recover-a-private-project)
and [two recovery checks](plans/single-computer-ai-research/r19-recover-project.md).

## Upgrading a beta project

Commit or back up saved research and protect the existing database and
product store before an upgrade. For testing, start in a clone with a new
database and home. Older products without recorded content digests need a
rebuild before verification. The first read hashes file contents. Repeated
checks in the process use a bounded metadata cache. Use local filesystems
with reliable file identity and change timestamps. Git comparison failures
now require restoring the original history or rebuilding from a known source.

## Restore the project behind a saved study

Use a trusted research map JSON and a complete local Git bundle to
recover an editable checkout. Choose the study's `id` in the map.
Use a new destination under an existing directory. A study can be an
earlier commit in the bundle. For example, the original measured JEPA
recipes precede the annotations showing paired designs.

```sh
tu restore-study studies.map.json jepa-replication replication-full.bundle ./replication
```

```python
from tuldok_project import v1

study = v1.restore_study("studies.map.json", "jepa-replication",
                         "replication-full.bundle", "./another-copy")
print(study["manifest"], study["revision"])
```

Open the reported `tuldok.json` in the desktop picker. The local
`study` branch starts at the selected revision, with its Git history
and no remote. The command matches the project ID and recipe digests
or analysis digest, checks the folder and leaves existing destinations
alone. Use `--json` for the manifest path, project ID, revision and
study ID. [The recovery check](plans/single-computer-ai-research/a50-study-sources.md)
covers historical branches, analyses and a fresh validation run.

When a recipe records a seed or settings file digest in the Map,
restore checks it against the Git revision. It also checks the bytes
of each indexed settings file in the new checkout, even for older
maps without a digest. Indexing covers regular files up to 1 MiB
under the code root. A matching seed describes the configuration.
Only run records can show what a trainer actually used. See the
[library recovery check](plans/single-computer-ai-research/a61-restore-settings.md).

### Keep other experiments for the next backup

When several experiments share one repository, save their local
branches and tags in a private bundle. Keep a copy of the whole map
so links to studies outside this bundle still resolve. Choose a new absolute
bundle path outside the repository and protect it like the source.

```sh
git -C "$REPOSITORY" bundle create "$ARCHIVE" HEAD --branches --tags
sha256sum "$ARCHIVE"
```

Keep that digest separately from the archive. Two bundles can contain
the selected revision while only one includes an unmerged experiment.
To recover the exact bundle you reviewed, set SAVED_SHA256 to the
original digest and use a new destination.

```sh
tu restore-study studies.map.json jepa-replication "$ARCHIVE" ./recovered \
  --keep-branches --expect "$SAVED_SHA256"
```

The optional `--expect` checks the entire Git bundle before Git
opens it. Allow temporary space for one additional copy. With the
option, `--json` includes `bundle_sha256`. Without it Tuldok still
checks the selected study. Use a trusted Map and bundle in either
case. The digest cannot establish who made the archive.

In Python, pass `keep_branches=True` to `v1.restore_study`. The result
includes `branch`. The command keeps the bundle's local branches and
tags, then opens a branch pointing at the mapped commit. If several
match, it prefers `study`, then the first matching name in byte order.
If none match, it creates `study`. An otherwise unnamed bundle HEAD
gets `bundle-head`. New names get a numeric suffix when already taken.
Remote refs stay out of the checkout. The checks cover the selected
study. Review other branches separately before using their code.

A plain clone can leave other experiments under `origin/`. A second
bundle made with `--branches` would omit those names. Check
`git branch -v` before backing up again. [See the recovery test](plans/single-computer-ai-research/a52-study-branches.md).

### What remains separate

This operation reads local files without connecting to a database
or running project code. Use only trusted files. The checks establish
agreement with the supplied map and do not authenticate its author.
Source restoration requires a recorded full commit, an unambiguous
manifest, a code root within the repository and an ordinary file tree
without links or submodules. Use Git for other layouts.

Original run history, external data, environment connections and saved
weights outside Git remain separate. Inspect the code and the plan
before rebuilding. The restored checkout keeps its original project
ID. For copies already open elsewhere, use the existing project or
a fresh profile to avoid moving the original binding.

## Recover recorded runs under a different home

Use this when you have a trusted database backup and a full copy of
the run directories. Keep the originals. Close workers and use a separate
database restored from the backup. Check that `TULDOK_DATABASE_URL`
selects that database. A Git bundle and a product export alone cannot
restore the run history.

Put the copied directories under
`NEW_HOME/PROJECT_ID/runs/RUN_ID`. If the history spans several old
homes, bring every run together under the selected project ID. Keep
the copy stationary. Select the parent of the project ID directory.

```sh
export TULDOK_PROJECT_HOME="$NEW_HOME"
tu home
tu relocate-runs "$PROJECT"
```

Check the project ID and old and new locations. Compare the inventory
with your backup, especially for interrupted runs. Tuldok checks the
recorded product digests and the checkpoints it finds in interrupted
recipes. A checkpoint missing from the copy can go undetected unless a
continuation selected it. An interrupted attempt can lack an independent
digest for its output. A valid local manifest cannot authenticate the
archive. Use an original file inventory or archive checksum too.

If verification stops at a named checkpoint step, keep the original
copy intact. Compare the Tuldok versions on the two machines first.
An older reader can reject a valid save with newer measurement fields.
Retry with the writer's version or a compatible release. If verification
still fails, compare that step's files with a separately verified backup.
See the [offline recovery check](plans/single-computer-ai-research/r22-offline-install.md).

When the preview agrees, set REVIEW to the printed identifier and run

```sh
tu relocate-runs "$PROJECT" --apply "$REVIEW"
```

This updates the database paths after another check. It never copies
or deletes files. If the checkout moved too, use `tu runs "$PROJECT" --rebind`
in the restored database to bind that checkout separately. Check the
environments, verify checkpoints, repeat the study verifier and review
the next plan before starting training. See the [Python interface](contracts/script-v1.md#relocate-a-restored-run-history)
and [plume recovery checks](plans/single-computer-ai-research/r17-relocate-runs.md).

## Find training backups in the research Map

To see which study revisions have recorded backups, check your
trusted archives against the digest saved when each was created.
Use an existing private Map. This command works offline without a
database or checkout.

```sh
tu map-backups "$LIBRARY" --backup "$BACKUP" "$SAVED_SHA256" --checkpoints --check
tu map-backups "$LIBRARY" --backup "$BACKUP" "$SAVED_SHA256" --checkpoints
```

Repeat `--backup DIRECTORY SHA256` for more copies. Tuldok verifies
each entire archive, including duplicates, before recording anything.
A failed check leaves the Map alone. Preview exits with 3 for proposed
additions, 0 for none and 1 for a verification or file error. Use
`--json` for updated entry IDs, the number of distinct matching receipts
and unmatched digests. A verified backup without a matching project ID
and full Git revision stays unmatched. Refresh with `--branches` if
the corresponding checkout is missing from the Map.

Reopen the file in **Map → Research library**. When records are present,
choose **Backup recorded**, **With checkpoints** or **No backup listed**.
Search by study title or paste a backup digest. Each record shows
run and product counts. The receipt counts checkpoints from interrupted
runs. With `--checkpoints`, Tuldok also verifies the published states
and manifests in completed products and saves a total by backup digest.
The total includes interrupted runs. A valid backup payload can still
contain a damaged training save, which makes this extra check fail.

**With checkpoints** includes a study when either count is positive.
For older entries the total across all outputs may read **unchecked**.
Run the commands above again to fill it in. Omitting `--checkpoints`
preserves any previously checked total. Earlier clients show only the
interrupted count. The Map omits archive paths. Keep original receipts
and locations separately. Verify trainer compatibility before continuing.

Records survive refresh even if an archive moves or disappears. Verify
the original again [before recovery](#recover-a-private-project-in-one-command).
The counts cover a whole project snapshot. Runs may span commits and
snapshots may overlap. Check the run history to identify a particular
fit. A missing record leaves recovery unknown. See the
[library checks](plans/single-computer-ai-research/a62-map-histories.md).

## Keep the research library current

Use a dedicated private JSON file. Give Tuldok a trusted directory of
study checkouts, or list individual checkouts. A preview exits with 3
when it finds additions, 0 when current and 1 on a refresh error.

```sh
tu refresh-map "$HOME/studies.map.json" "$HOME/studies" --check
tu refresh-map "$HOME/studies.map.json" "$HOME/studies"
```

Choose **Map → Research library → Open maps** and select that file.
Repeat after committing a branch, or run the second command in your
launcher. Reopen the file to see changes. No build or database is needed.

Keep the Map file with your research backups. Starting with an empty
file discovers the current checkouts and selected revisions. Earlier
branch tips, curated study links and recorded results can be missing
from a new scan. Refreshing the existing file preserves those entries.

Tuldok looks for the next checkout while reading earlier ones in order.
A failed refresh leaves the saved file intact. Each checkout is read
at its own observed revision. To repeat a selection exactly, use the
[recorded commit IDs](#find-an-earlier-training-revision) for that repository.

By default each checkout contributes its current Git commit. Hidden directories,
linked directories, nested checkouts inside a repository and uncommitted
edits are outside discovery. Extract a bundle to a checkout
before scanning it. Each new project ID or changed set of recipe files adds
a snapshot. Changes to the contents of an indexed settings file also add
a snapshot. Edits confined to notes or training code add none. Earlier
snapshots remain available. Several snapshots can describe the same fit.
For earlier commits, scan separate worktrees.

Design parents come from `derived_from`. Recipe inputs show which output
a child expects to use. Comparisons are recorded separately. Refresh preserves
existing import evidence and never infers weight transfers. It includes
titles, references, project and commit IDs, recipe hashes and integer
seeds. Keep the file private. If even the compact JSON exceeds the 8 MiB
library limit, split the checkouts into smaller collections.

Search for `seed 17` to find recipes with a top-level integer `seed`
in their settings. For `run.settings_file` the scanner uses the committed
code root at the indexed revision. Select a model to see the settings
file SHA-256 alongside the recipe SHA-256. The library retains only the
digest and any integer seed from a JSON object. Non-JSON settings get a
digest only. No project code runs. Missing files, symbolic links, paths
outside the repository and files over 1 MiB are skipped. Changes confined
to skipped files can be invisible to the default scan. Use `--branches`
to distinguish their Git tips.

Refresh can fill in missing settings details in an older map for the
same project, commit and recipe digest. Check `updated` in the JSON
preview. A conflict with an existing seed or settings digest stops
publication. Check the named recipe and restore a consistent map
before retrying.

### Find experiments on other branches

Run the following commands to include local branch tips alongside HEAD.
The preview also reports existing entries with changed branch or settings
information under `updated`. It exits with 3 for pending metadata or link changes.

```sh
tu refresh-map "$HOME/studies.map.json" "$HOME/studies" --branches --check --json
tu refresh-map "$HOME/studies.map.json" "$HOME/studies" --branches
```

Search Map for a branch name or part of a commit ID. In the research
library open **Earlier Git revisions** or **Later Git revisions** to
follow the source history. A direct parent can be a merge parent. If
the first parent is missing, the viewer looks up to 64 commits back
along the first-parent path in the same map. A revision with multiple
study entries has no unique destination. The viewer leaves that link
out. Check the parent hashes in the details. Model design, input and
weight-transfer links have their own evidence.

The scan reads up to 64 local branch refs per checkout (64 KiB of
listing, UTF-8 names). It leaves your checkout in place. Tags and
remote-tracking refs alone do not select a revision. Each observed
project revision can add an entry even if only code or notes changed.
Several branches at one commit share an entry. Saved names record
where a commit was seen and remain after a branch moves or disappears.
Keep the map private since it contains branch names and history.

### Find an earlier training revision

A saved run can point to a commit between branch tips. Take its full
commit ID from a verified products.json, then choose the root of the
local Git checkout that holds it. Preview the selected commit before
adding it to the Map.

```sh
tu refresh-map "$LIBRARY" "$CHECKOUT" --revision "$COMMIT" --check --json
tu refresh-map "$LIBRARY" "$CHECKOUT" --revision "$COMMIT"
```

The preview exits with 3 when the Map would change. Repeat
`--revision` for up to 64 commit IDs in one repository. The scan reads
committed definitions without switching branches or touching local edits.
It includes every eligible project at those commits. Compare the recorded
project ID to the run, especially in a repository containing multiple
projects. One missing commit or a selection with no study definitions
stops the update. The historical scan records parent commits and
preserves previously observed names.

### Refresh one known study with its branch names

After committing a study you can keep its branch names searchable
without inspecting the definitions on unrelated branches. Use the
full commit ID you want to add. The preview exits with 3 for pending
changes.

```sh
tu refresh-map "$LIBRARY" "$CHECKOUT" --revision "$COMMIT" --with-branch-names --check --json
tu refresh-map "$LIBRARY" "$CHECKOUT" --revision "$COMMIT" --with-branch-names
```

This option lists local branch tips once and records every name pointing
to a selected commit. The checkout must have at most 64 local branches
and 64 KiB of branch listings. A commit between tips can have no names.
Tags and remote-tracking refs are ignored. If a branch moves during
the scan, the study still comes from the requested commit. Previously
recorded names remain visible. Omit `--with-branch-names` to avoid
collecting new names. Use `--branches` separately to discover other
studies.

A newly indexed revision can resolve an analysis source previously
known only by project. An **Inventory revision** link identifies a
commit recorded in an input inventory. Confirm the particular runs
and any weight transfer separately. See the
[JEPA producer check](plans/single-computer-ai-research/r37-producer-history.md).

### Analyses without training recipes

A project containing only custom steps can appear in the library too.
When neither recipes nor steps exist, the scanner indexes benchmark
definitions instead. Script subjects stay at study level. For example,
a comparison of restart times can be saved without adding model nodes.
The scanner looks for saved product inventories named `products.json`
or `*-products.json` among the files and directories listed in each
selected definition's `run.sources` under the committed code root. For example, keep
the inventories from two studies as `inputs/first-products.json` and
`inputs/second-products.json` alongside their extracted arrays and list
`inputs` as a source. A changed step definition or inventory adds a
snapshot. The map stores project IDs, recorded revisions and inventory
digests. It reads at most 64 such JSON files per analysis. It does
not include the arrays or the run list.

Both ordinary inventories and exports with recorded input history are
checked. Malformed run links stop the refresh before publication. The
first scan after upgrading can restore missed sources on an existing
analysis. Scan the original commit. The repair requires a match to the
previous scanner's metadata and preserves the entry's ID, title and
report. Preview these updates with `--check`. A source project can be
added later.

**Inventory revision** means exactly one map entry matches the source
project ID and a recorded commit. **Inventory project only** means
there is a single entry for the project without a matching commit.
Scratch and adopted runs cannot establish a revision match. Refresh
resolves these links again when new projects appear. Ambiguous matches
stay unlinked. A listed inventory cannot prove an analysis used any
particular run. Check the original products for that evidence.
