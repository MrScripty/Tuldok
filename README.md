# Tuldok

Tuldok is a local workspace for preparing datasets, running machine
learning experiments and comparing models. You can trace a result back
to the dataset, recipe and benchmark behind it.

In **Data → Pipeline → Runs**, review and annotate images, text, audio
or supported spatial data, freeze a release and run a saved recipe.
Built-in training covers CPU classification of images, text and audio
intervals. The workspace also supports validation and export. Speech
recognition and general 3D training are outside the built-in workflows.

For research with your own code, [start from an ordinary Python script](docs/agent-quickstart.md).
With an installed local profile, use `tu trial` to try a Python command
on validation data and see the run, metrics printed by the script and
output paths together. After checking committed results, `tu handoff`
prints a replay section to append to HANDOFF.md. A recipient can
check it with `tu resume project HANDOFF.md`.
A [project folder](docs/contracts/project-folder.md)
keeps dataset definitions, recipes, benchmarks and charts in Git alongside
your code. Tuldok works out which steps depend on each other and can run
them in order. Benchmark summaries travel with the project. Generated
datasets, trained weights and run logs stay on the machine that produced
them.

Try the [CPU text classification study](examples/text-intents/README.md).
From **Overview**, create a definition, choose a test or training target,
and review its plan before running it. Use your editor for the source and
Git for code and input files. Keep the scripts a command imports in its
source list so a change invalidates every affected result.

![Tuldok Data workspace with an authored sample image and annotation controls](docs/images/workspaces-m2/catalog-data-1440.jpg)

*Actual app capture using authored CC0 sample drawings. [Capture source and details](docs/images/workspaces-m2/README.md); more [image, text and audio views](docs/images/workspaces-combined-20261012/README.md).*

## How the projects work together

[Rheon](https://github.com/MrScripty/Rheon) simulates a scene → [Surrogate Lab](https://github.com/MrScripty/rheon-surrogate-lab) tests faster ways to simulate it → **Tuldok** compares the results.

For example, the [lab's project](https://github.com/MrScripty/rheon-surrogate-lab/tree/main/projects/surrogate-lab)
compares models that predict water pressure. The lab supplies the
training and evaluation code. In Tuldok you can [plot pressure error
against GPU time](https://github.com/MrScripty/rheon-surrogate-lab/blob/main/docs/images/tuldok-benchmarks.jpg),
pick a model and read its training notes. That comparison helps decide
which models to test in a longer simulation.

Follow [recorded producers and inspect a synchronized 3D replay](docs/paired-volumes.md) from the project workspace or the command line.

## Run locally

The supported setup is Linux or WSL2 with Python 3.10+ and PostgreSQL 16–18 installed locally. PostgreSQL 17.11 is the tested migration version. Put PostgreSQL's tools on `PATH`, then run from this checkout:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/local_postgres.py init
eval "$(.venv/bin/python scripts/local_postgres.py env)"
.venv/bin/python app.py
```

The helper creates a private local PostgreSQL service without a TCP listener. There is no JavaScript build step or hosted database requirement.

Open http://127.0.0.1:8091/workspaces. In a second terminal, from the same checkout, load the database environment and create a one-time login file:

```sh
eval "$(.venv/bin/python scripts/local_postgres.py env)"
.venv/bin/python access.py login --data ./data --out /absolute/private/new-login-code
```

Replace the output path with a new file in an existing private directory. Enter its code in the browser's **Session** dialog within ten minutes. Sessions last eight hours. [Access details](docs/contracts/actors.md).

For later starts, run the helper's `start` action, load `env` again, and start `app.py`. Stop the app before running the helper's `stop` action. [Storage setup, backup and recovery](docs/contracts/local-storage.md).

Existing catalogs need the explicit [schema upgrade](docs/contracts/workspace-storage.md) before use. Keep each data folder's `.tuldok.json` with its files. Native Windows is unsupported; macOS is not qualified.

## Research from a Git project

To use `tu` from any checkout on Linux or WSL2, install a private
research profile from this trusted Tuldok checkout. Use an ordinary
user account with Python 3.10+ and venv, Git and PostgreSQL 16–18.
This downloads Python wheels and starts a local socket-only database.

```sh
python3 -I scripts/install_research.py --directory "$HOME/.local/share/tu" --online
export PATH="$HOME/.local/share/tu/bin:$PATH"
tu doctor
```

Keep both directories. Use `tu profile desktop` to open the picker
with Tk installed. For later starts use `tu profile start` if the
database is stopped. [Install offline, check a recipient environment
or keep an existing setup](docs/research-projects.md#install-a-private-research-profile).

See the [offline setup and research workflow](docs/research-projects.md)
for a fresh local installation, a complete CPU example and beta upgrade notes.

With the database environment loaded and Python's Tk support installed, run
`.venv/bin/python -m tuldok_project.desktop`. Choose **New project** to create
a Git repository in an empty directory, or **Open project** to select a
trusted checkout's `tuldok.json`. **Open workspace** starts your browser.
Use **Get sign-in code** and paste it into **Session**. Leave the picker
running during your work. Closing the project cancels active builds.

Use **Save** in the browser. Review **Commit saved changes** in the picker to
record definitions, human annotations, Markdown notes and summaries. The picker
uses your Git identity. Manage code outside the project folder, staged changes,
large changes and conflicts with your usual Git client. Export from a clean
checkout after reviewing all tracked files, including those outside the project
folder. **Export snapshot** writes the current committed tree as a standalone
one-commit Git bundle. It works on shallow clones and omits previous revisions.
**Export Git history** requires a full clone. Use it to preserve shared ancestry
for contributions and retain the revisions cited in summary CSVs. Review
the export dialog for missing sources, external data or omitted commits.
Resolve warnings or document how to acquire inputs and older history.
Review the entire history for private or deleted files before you share it.
The recipient runs
`git clone /path/to/study.bundle study` and opens the cloned project in Tuldok.
Nothing is uploaded.

For the command line, use `.venv/bin/python -m tuldok_project check FOLDER`
and start `.venv/bin/python app.py --project-folder FOLDER`. The folder contains
`tuldok.json`. Inspect the map, models and published summaries before connecting
interpreters and approving commands. Keep `TULDOK_PROJECT_HOME` outside the clone.
Under **Benchmarks**, projects can compare measurements with committed results
and report which cases met the scientific objectives.
[Define replay tolerances and publish a summary](docs/contracts/project-folder.md#tolerances-and-objectives).

Use **Overview → New definition** to create a runtime, dataset, annotation task,
model, recipe, step, benchmark, chart or sweep. For programs, enter one command
argument per line, then list the sources the command depends on. For a
chart, select the benchmark first. Choose one of its metrics or use
**Tradeoff** with a second metric for the horizontal axis. Use **Benchmarks**
to switch statistics and inspect the chart as a table.
**Advanced properties** accepts the type-specific JSON fields for other
frameworks or input layouts. **Keep** validates each definition. **Save**
writes the edits to the folder. [Try the CPU text study](examples/text-intents/README.md)
for a full example including branching and independent replay.

## Start with your data

1. Open **Data** to import records, annotate them and save human review.
2. Select the records you want, preview a release and freeze their exact revisions.
3. In **Pipeline**, choose a compatible validation/export or classification recipe. Training needs its separate [CPU runtime setup](docs/contracts/workspace-image-training.md#optional-runtime).
4. Open **Runs** to inspect progress, results and artifacts.

The earlier dataset editor remains at `/workbench`; the book-corner capture studio remains at `/`. Tuldok runs independently of Book-Be-Gone.

The [Python workflow client and CLI](docs/contracts/workflow-client.md) export exact submission and collection manifests, monitor with finite deadlines, explicitly cancel, collect verified artifacts and delegate exact comparison through the existing local agent API. They use its private configuration and owner-issued grants.

## Go further

- [Supported formats and workflow guides](docs/README.md)
- [Project folder format and checker](docs/contracts/project-folder.md)
- [Inspect an external project manifest](docs/contracts/projects.md)
- [Local agents and MCP](docs/contracts/agent-operations.md)
- [Execution permissions](docs/contracts/external-recipes.md)
- [Training evaluation guide](docs/research/training-evaluation/README.md)

AI assistance is optional. Inspect the selected provider and data it receives before submitting a request. Model output still needs human review.

## Quick start with Docker Compose

This starts only PostgreSQL 17 in a container; Tuldok itself runs from this
checkout. Use this option with a new database volume. The container creates a
dedicated application role on first start. An existing volume keeps its roles,
data and passwords. Adding a password to .env will not create a role there.
For an existing installation, keep the original volume and configuration.
Back up the database before migrating and restore the application data into
a fresh database as `tuldok_app` without restoring old ownership or grants.

Create a private `.env` once, using the keys in [the example](.env.example).
If you already have one, preserve it and add the missing keys separately.

```bash
(umask 077; set -C; python3 -c 'import secrets
for key in ("POSTGRES_PASSWORD", "TULDOK_PASSWORD"):
    print(key + "=" + secrets.token_hex(32))' > .env)
```

Use plain hexadecimal passwords and start from the same checkout.

```bash
docker compose up -d --wait     # database on 127.0.0.1:54329 only
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
export TULDOK_DATABASE_URL="postgresql://tuldok_app:$(sed -n 's/^TULDOK_PASSWORD=//p' .env)@127.0.0.1:54329/tuldok"
.venv/bin/python app.py
```

Keep the administrator password separate from the application connection string.
If you customize `POSTGRES_DB`, use that name in the URL. Reserve `tuldok_app`
for the application when choosing a bootstrap `POSTGRES_USER`.
Open http://127.0.0.1:8091/workspaces. In a second terminal, export the same
`TULDOK_DATABASE_URL` and create the one-time login file with
`.venv/bin/python access.py login --data ./data --out /absolute/private/new-login-code`.
The data stays in the `tuldok-postgres` volume; `docker compose down` keeps it.
