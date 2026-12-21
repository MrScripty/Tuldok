# Research projects from a clean checkout

For the interactive workflow, start with [From a question to a shared finding](researcher-quickstart.md).
This guide covers the local Linux research workspace. Use a trusted Git
checkout. A build executes project code with your user permissions.
Read commands, installation instructions and data licences before approving
work. Check scripts even when their runtime was previously approved.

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

## Upgrading a beta project

Commit or back up saved research and protect the existing database and
product store before an upgrade. For testing, start in a clone with a new
database and home. Older products without recorded content digests need a
rebuild before verification. The first read hashes file contents. Repeated
checks in the process use a bounded metadata cache. Use local filesystems
with reliable file identity and change timestamps. Git comparison failures
now require restoring the original history or rebuilding from a known source.
