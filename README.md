# Tuldok

Tuldok is a local workspace for preparing datasets, running machine
learning experiments and comparing models. You can trace a result back
to the dataset, recipe and benchmark behind it.

In **Data → Pipeline → Runs**, review and annotate images, text, audio
or supported spatial data, freeze a release and run a saved recipe.
Built-in training covers CPU classification of images, text and audio
intervals. The workspace also supports validation and export. Speech
recognition and general 3D training are outside the built-in workflows.

For research with your own code, a [project folder](docs/contracts/project-folder.md)
keeps dataset definitions, recipes, benchmarks and charts in Git alongside
your code. Tuldok works out which steps depend on each other and can run
them in order. Benchmark summaries travel with the project. Generated
datasets, trained weights and run logs stay on the machine that produced
them.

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
