# Project folder format

Owner: the package `tuldok_project/` (`folder.py` reads the folder, `documents.py`
and `schemas/*.json` check single files, `check.py` applies every rule,
`results.py` owns summary files, `annotations.py` the files of annotations,
`store.py` and `result_rows.py` the database copy and its results, `charts.py` charts and the report page, `plan.py`
plans, `environments.py` environments, and `builds.py`, `launcher.py` and
`snapshot.py` building). The format names are `tuldok_project_v1` for
the folder and `tuldok_definition_v1` for each definition.

A project folder describes a piece of research as a set of small JSON files that
people and agents write and keep in Git. Each file is a **definition**: it says
what a dataset, model, training recipe, benchmark, build step, environment,
chart or annotation task is and, where something has to be produced, which
command produces it.
What a command writes is a **product**. Products stay on the machine that made
them; the folder holds only what someone wrote, plus benchmark summaries.

`python -m tuldok_project check FOLDER` tells you whether a folder is valid. This
document says exactly what the checker accepts.

## What belongs in the folder

Put in the folder: the definitions, the result summary of each benchmark
(`results/`), the annotations of each annotation task (`annotations/`), and
cards and notes written by people (`notes/`).

Keep out of the folder: generated datasets, weights, logs, run directories,
installed environments, caches, checksums of other files, and history. Git is
the history of every file in the folder. The scripts that commands run stay in
your code repository; definitions name them by path.

A rule of thumb: if a person or an agent wrote it, it belongs in the folder. If a
command produced it, it does not. Result summaries are the one exception, so that
results travel with the project.

## Layout

```
tuldok.json
README.md                optional, not read
.gitignore               optional, not read
datasets/<name>.json
models/<name>.json
recipes/<name>.json
benchmarks/<name>.json
steps/<name>.json
environments/<name>.json
charts/<name>.json
annotations/<name>.json
annotations/<name>.jsonl   the annotations of task <name>
annotations/<name>/        their sidecars: masks and arrays too large for a line
sweeps/<name>.json         a search over a recipe's settings
results/<benchmark name>.csv
notes/...
```

- `tuldok.json` is required. Every other entry is optional.
- Any other top-level entry is an error. Move such files into `notes/` or out of
  the folder.
- The nine **definition directories** (`datasets/` to `annotations/`, and `sweeps/`) hold only
  `<name>.json` files, one definition each, and no subdirectories.
  `annotations/` also holds `<name>.jsonl`, the annotations of the task in
  `<name>.json`, which must exist.
- `results/` holds only `<name>.csv` files.
- `notes/` holds plain files and directories to any depth. Their contents are not
  read.
- Every file is a regular file and every directory a real directory. A symbolic
  link anywhere in the folder, including under `notes/`, is an error.
- Size limits: `tuldok.json` 64 KiB, a definition 1 MiB, a results file 16 MiB,
  a file of annotations 64 MiB.

A **name** is 1 to 120 characters of lowercase letters, digits, `.`, `_` and `-`,
starting with a letter or digit (`^[a-z0-9][a-z0-9._-]{0,119}$`). The file
`recipes/pilot-dense-k1.json` defines the recipe named `pilot-dense-k1`.

## JSON rules

`tuldok.json` and every definition are UTF-8 JSON, without a byte order mark,
holding one JSON object. The checker refuses:

- a key that appears twice in one object;
- `NaN`, `Infinity` and `-Infinity`, and numbers too large to represent;
- any field this document does not define. The contents of `settings`, `config`
  and the keys of `labels` are free.

## `tuldok.json`

| Field | Required | Rule |
| --- | --- | --- |
| `format` | yes | exactly `tuldok_project_v1` |
| `id` | yes | 32 lowercase hexadecimal characters; make a new one per project |
| `name` | yes | 1 to 120 characters |
| `code_root` | no | the path from the project folder to the root of the code that commands run in; default `.`; not empty and not absolute; may contain `..` |
| `code_paths` | no | 1 to 64 paths relative to the code root, in normal form (no `..`, no empty or `.` parts, no trailing `/`), each listed once and each existing under the code root; default: the whole code root |
| `groups` | no | 0 to 200 objects, in the order their sections are shown on the map. Each: `id` (1 to 64 characters, `[A-Za-z0-9][A-Za-z0-9_.-]*`, each id once), `title` (1 to 200 characters), `parent` (optional: the `id` of another group; a group is never its own ancestor), `description` (optional, at most 2,000 characters); no other field |
| `map` | no | `{"chart": <reference to charts/>}`, no other field: a chart of the form `progression`, whose benchmark, metric and statistic are the map's track |

`code_paths` names the parts of the repository a run needs: a run sees a
read-only copy of only those paths at the commit it runs from, and only
changes to tracked files under them stop a run that is not a scratch run.

A tracked file can differ from the commit even when Git status appears
clean. If Tuldok reports a change you cannot see, run `git ls-files -v`
from the code root. A lowercase letter marks an assumed-unchanged file.
`S` or `s` marks a skip-worktree file. Tuldok checks those paths using a
temporary index and leaves your index and flags intact. Files omitted
by sparse checkout remain available from the commit. Checking thousands
of flagged files can take longer than an ordinary status check.

The **code root** is the directory that commands run in and that code paths in
definitions are relative to. It must be an existing directory. A folder kept at
`projects/surrogate-lab/` inside the code repository uses `../..`.

Example, `tuldok.json`:

```json
{
  "format": "tuldok_project_v1",
  "id": "0dcc3af1e6b84b89a0e70554d98e7326",
  "name": "Rheon surrogate lab",
  "code_root": "../.."
}
```

## References and inputs

A **reference** is the string `<directory>/<name>`, for example
`datasets/sinusoidal-v1`. It names the definition in `datasets/sinusoidal-v1.json`,
which must exist. Each field that takes a reference accepts only some
directories:

| Field | Accepts |
| --- | --- |
| `run.inputs` | `datasets/`, `recipes/`, `steps/` |
| `run.environment` | `environments/` |
| `model` (recipe) | `models/` |
| `subjects[].recipe` (benchmark) | `recipes/` |
| `cases.dataset` (benchmark) | `datasets/` |
| `benchmark` (chart) | `benchmarks/` |
| `dataset` (annotation) | `datasets/` |
| `run.annotations` (a dataset's freeze) | `annotations/` |

An **input** is what a command reads from another definition's product. It is
written either as a reference, meaning the whole product, or as
`{"from": <reference>, "output": <output name>}`, meaning one named output that the
other definition declares in its `run.outputs`.

## Fields common to every definition

| Field | Required | Rule |
| --- | --- | --- |
| `format` | yes | exactly `tuldok_definition_v1` |
| `kind` | yes | `dataset`, `model`, `recipe`, `benchmark`, `step`, `environment`, `chart` or `annotation`; must match the directory |
| `title` | yes | 1 to 200 characters |
| `description` | no | at most 4,000 characters |
| `card` | no | path of an existing file under `notes/`, written from the project folder, for example `notes/fits/early-fit.md` |
| `labels` | no | object of at most 32 entries; any keys; string values of at most 400 characters |
| `earlier_work` | no | see below; allowed on `dataset`, `model`, `recipe`, `benchmark` and `step` |

`earlier_work` marks an item converted from work done before this format existed:

| Field | Required | Rule |
| --- | --- | --- |
| `rebuild` | yes | `yes`, `after-inputs`, `needs-work` or `no` |
| `reason` | when `rebuild` is `needs-work` or `no` | 1 to 1,000 characters |

The label states a fact about this item alone, never about what it uses:

- `yes`: its command, code and settings are in Git and the command runs as written.
- `after-inputs`: the same, and one of its inputs is an earlier model's weights.
- `needs-work`: nothing it names is lost, but the recorded command does not run as
  written. The reason says what has to change.
- `no`: its command, its code or its producer is lost or was never in Git. The
  reason says which.

Whether an item can in fact be rebuilt also depends on everything it uses; Tuldok
works that out from the references, so do not record it here. An item with
`rebuild: no` may leave out `run`. Code paths that are missing in an item with
`earlier_work` are warnings, not errors.

Example, `recipes/pressure-fit-0042.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "recipe",
  "title": "Pressure fit 0042",
  "card": "notes/fits/pressure-fit-0042.md",
  "labels": {"fit_id": "fit-0042", "trained_at": "2026-03-14"},
  "earlier_work": {"rebuild": "no", "reason": "Trained by the earlier study harness; its command and training data were not recorded."},
  "model": "models/divergence-free-stepper"
}
```

## The `run` block

`dataset`, `recipe`, `benchmark` and `step` say how they are produced in a `run`
object. It is required unless `earlier_work.rebuild` is `no`.

| Field | Required | Rule |
| --- | --- | --- |
| `command` | unless `step` is given | 1 to 64 strings, the program and its arguments; run in the code root. When the first string is exactly `python` it means the environment's interpreter |
| `step` | no | datasets only: `import`, `freeze`, `generate`, `embed` or `select`, a step Tuldok provides in place of a command; see [Steps Tuldok provides](#steps-tuldok-provides) |
| `environment` | when the first string of `command` is `python` | reference to `environments/` |
| `inputs` | no | at most 32 entries; keys `^[a-z][a-z0-9_]{0,31}$`; values are inputs from `datasets/`, `recipes/` or `steps/` |
| `local_inputs` | no | ordinary steps only, up to 32 local data names mapped to file or tree digests, [details](script-v1.md#local-data-arguments) |
| `settings` | no | object, free content, written to a file whose path replaces `{settings}`; not together with `settings_file` |
| `settings_file` | no | code path of a settings file whose path replaces `{settings}` |
| `env` | no | at most 32 environment variables; names `^[A-Z_][A-Z0-9_]*$`; string values |
| `outputs` | no | keys as for `inputs`; each value `{"path": <path inside the output directory>, "role": <role>}`; role `data`, `weights`, `results`, `log`, `report` or `file` |
| `resources` | no | any of `gpu` (boolean), `cpu_threads` (integer ≥ 1), `memory_gb`, `wall_hours`, `disk_gb` (numbers > 0). A recipe can also [reserve time to stop](#reserve-time-to-save-before-timeout) with `checkpoint_before_timeout_seconds`. |
| `sources` | no | at most 64 code paths (files or directories); a change in them means the code changed |
| `estimate` | no | `{"command": [...]}`, 1 to 64 strings; the command prints one JSON object with any of `disk_bytes`, `wall_seconds`, `items` |
| `annotations` | with `step: "freeze"` or `"annotate"` only | 1 to 32 different references to `annotations/`: the tasks a freeze reads, or the one task an annotate makes a set for |

A **code path** is a path relative to the code root, at most 1,024 characters.
`settings_file`, `sources`, a model's `config_file` and `sources`, and an
environment's `install.requirements` are code paths. A code path, and an output's
`path`, must be in normal form: not absolute, no `..`, no `.` or empty parts, no
trailing `/`. A code path must exist under the code root (as a file or a
directory) and may not lead outside it through a symbolic link.

**Placeholders** are written in braces in `command`, in `env` values and in
`estimate.command`:

| Placeholder | Becomes |
| --- | --- |
| `{output}` | the directory the command writes into |
| `{settings}` | the path of the settings file; requires `settings` or `settings_file` |
| `{inputs.<name>}` | the path of that input; `<name>` must be a key of `inputs` |
| `{subject}` | benchmarks only: the current subject's `argument` |
| `{subject.name}` | benchmarks only: the current subject's name |
| `{benchmark.name}` | the bare name from the benchmark definition, including during estimation |
| `{env.DATA}` | ordinary steps only, the pinned local file or directory supplied for DATA. Use one full argument after a Python script or module. Excluded from estimates and env values |

Any other placeholder is an error, and so is a brace without its partner. Write
`{{` and `}}` for literal braces.

## The nine kinds

The examples below come from one project. References in them point at the other
examples, except `environments/cuda-torch`, a second environment not shown.

### `dataset`

| Field | Required | Rule |
| --- | --- | --- |
| `run` | unless `earlier_work.rebuild` is `no` | see the `run` block |
| `splits` | no | object, split name to a number of items (integer ≥ 0) |
| `view` | no | how its product is shown as records; see [Looking inside a product](#looking-inside-a-product) |
| `generation` | no | the data generation its data comes from, 1 to 64 characters of `a-z`, `0-9`, `.`, `_` and `-`, not `mixed`; without it, its inputs' (see [Data generations](#data-generations)) |

A dataset's run may name a `step` instead of a `command`: see
[Steps Tuldok provides](#steps-tuldok-provides).

Example, `datasets/sinusoidal-v1.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "dataset",
  "title": "Sinusoidal-forcing scenes v1",
  "run": {
    "command": ["python", "-m", "surrogate.datasets", "generate", "sinusoidal-v1", "--root", "{output}"],
    "environment": "environments/lab-cpu",
    "inputs": {"solver": {"from": "steps/reference-solver", "output": "probe"}},
    "env": {"SURROGATE_PROBE": "{inputs.solver}"},
    "outputs": {"bank": {"path": "sinusoidal-v1/bank.json", "role": "data"}},
    "resources": {"cpu_threads": 1},
    "sources": ["surrogate/datasets", "surrogate/scenes.py", "surrogate/solver.py"],
    "estimate": {"command": ["python", "-m", "surrogate.datasets", "plan", "sinusoidal-v1", "--root", "{output}"]}
  },
  "splits": {"train": 16, "development": 8, "reserved": 88}
}
```

#### Steps Tuldok provides

A dataset's `run` names either a `command` or a `step`, one of `import`,
`freeze`, `generate`, `embed`, `select` and `annotate`. A run with `step` has no `command`, `environment`, `outputs`,
`settings_file`, `env` or `estimate` (an `annotate` may have `command`, `environment` and `env`; see
below): the step's outputs are fixed, its
settings are inline in `settings`, and it runs with Tuldok's own interpreter
(see [The command and its environment](#the-command-and-its-environment)).
It may have `resources` and `sources`. A plan shows it as `tuldok import`,
`tuldok freeze`, `tuldok generate`, `tuldok embed`, `tuldok select` or `tuldok annotate`. It is planned, requested, approved, run, cancelled and
recorded like any build, from a commit as builds are. `check` reports a
setting the step does not take, a required one missing and a value of the
wrong form.

**`import`** brings files on this machine into the dataset. Its run takes no
`inputs`. Settings:

| Setting | Required | Rule |
| --- | --- | --- |
| `source` | yes | a directory. Relative to the code root, it is a code path read from the code the run sees (the commit, or the working tree for a scratch run), and a change to a selected file makes the product out of date; absolute, it is read on this machine only, and `check` warns |
| `pattern` | no | which files, as a pattern of [Looking inside a product](#looking-inside-a-product) without `!`, matched against paths under the source; default `**/*` |
| `kind` | no | one of the seven kinds, for every file; default by extension |
| `rights` | yes | 1 to 1,000 characters: what may be done with the files |
| `lines` | no | `true` makes each line of each text file a record of its own (a line that is empty or blank is skipped). A line of a `.jsonl` file that is an object with a string `text` gives that string; any other line gives itself |

Import and verification use the same source resolution, pattern, link
policy and bytewise path order. For a relative source, a managed import
records a local SHA-256 digest of each selected name, its resolved target
relative to the code root and the delivered bytes, in that order. Tuldok
checks the selection before and after the import and records the combined
digest with the product. Planning compares it with the proposed build's
actual Git archive, including the selected root, `code_paths`, directory
exclusions and `export-subst` expansion. A plan can populate the local
snapshot cache. It runs no research commands.

An equivalent selection preserves the product. A linked source or a chain
of links can change which files are selected. A link out of the source
does not supply data. A change to an excluded link alone leaves the product
current. Tuldok checks tracked local edits separately. Explicit dependencies
in `run.sources` still apply. If the comparison fails or an older managed
import lacks this evidence, freshness is unknown and the product cannot
support verified reuse. Its files and history remain available. Check the
reported cause, review the plan and approve a rebuild to establish evidence.
Scratch imports retain their separate working-tree semantics.

Import reports skipped entries. An unreadable subtree prevents verification
of an external source, since the selected set may be incomplete.

For an absolute source, Tuldok verifies a local SHA-256 digest of the selected
paths and bytes before and after importing and before reuse. This includes
text read as lines and files copied across devices. Changes outside the pattern
do not invalidate the import. Keep this directory accessible and stable.
For sharing, prefer committed relative inputs or provide acquisition instructions
and content identities so another researcher can obtain the same files.

Its product holds the files under `files/`, each at its path under the
source, hard-linked (copied when a link cannot be made, such as across file
systems), and `records.jsonl` with one line per file, or per line with
`lines`:

```
{"id":"images__cat.png","kind":"image","path":"files/images/cat.png","sha256":"9f…","bytes":5120,"rights":"Photographed by us; free to use.","origin":{"path":"images/cat.png"}}
{"id":"notes__a.txt__4","kind":"text","text":"second line","sha256":"…","bytes":11,"rights":"…","origin":{"path":"notes/a.txt","line":4}}
```

An id is made from the path (and `/` and the line number): `/` becomes
`__`, any other character outside `A-Z a-z 0-9 . _ -` becomes `_`, it is cut
to 200 characters, and an id already taken gets `-2`, `-3`, … before its
extension. Files are taken in the order of their paths, bytewise in UTF-8. A
path holding `!` (which an address reads as an archive) is placed with `_`
in its place. `sha256` is the SHA-256 of the file, or of the UTF-8 of a
line's text; null for a file over 1 GiB. A symbolic link whose target is in
the source is taken where it stands; one that leaves the source is skipped
and counted, and so are names that are not UTF-8, entries that are not
regular files, lines that are not UTF-8 and lines too long for one line of
`records.jsonl` (64 KiB). The step never follows a link out of its source,
writes only its output and deletes nothing.

**`freeze`** makes a dataset with splits from another dataset's records and
their annotations. Its run takes one input, `"inputs": {"records":
"datasets/<name>"}`, and `annotations`, one or more tasks on that dataset;
`check` reports a task on another dataset. Settings:

| Setting | Required | Rule |
| --- | --- | --- |
| `seed` | yes | an integer of at most 63 bits |
| `shares` | except for chronological cutoffs | 1 to 16 splits and their relative sizes, integers from 0 to 1,000,000, at least one above 0, for example `{"train": 8, "validation": 1, "test": 1}` |
| `include` | no | the states of the first task's annotations that take a record in; default `["accepted"]` |
| `records` | no | 1 to 20,000 different record ids of the input: only those are taken, before the first task's states decide (a selection on the map); an id the input does not have fails the step |
| `group_by` | no | 1 to 16 distinct fields such as `origin.path`, `meta.speaker` or `meta.trajectory`. Records sharing **any** value of the same field stay together. |
| `image_pixels` | no | Compare oriented RGB pixels for image splits by default. Use `true` to request the check even on a single destination or `false` to use only byte and source checks. |
| `image_links` | no | Keep [reviewed image pairs](#resolve-image-pairs-offline) together by file SHA-256. Supply 1 to 3,000 distinct pairs. |
| `temporal` | no | [Group nearby windows or hold out future windows](#time-windows). Specify the complete interval used for inputs and targets. |

It reads each task's line file from the commit the build uses, at the
project folder's place in the code's Git repository (a scratch build reads
the working tree): annotations that are not saved and committed are not
frozen, as code is not. A build from a commit refuses a project folder that
is not in the code's repository. The input's records are its product's
`records.jsonl`, or its files (an input shown through a `view` is refused).
Freeze checks the entire manifest for invalid records and duplicate
IDs before filtering. Correct invalid or oversized lines and repeated
JSON keys first, even when making only a training set. A discarded line
could otherwise hide an existing test assignment.
A record is taken when the first task has an annotation of it in a state of
`include` that is not stale: its record exists and, when the annotation
carries a `sha256`, the record's hash is the same. The records taken are
ordered by the SHA-256 of `<seed>:<record's sha256>` (`<seed>:id:<id>` for a
record with no hash), breaking ties by record id. Within each split, this
order is stable. Splits are written in name order.

**Existing holdouts take precedence over shares.** A second freeze
preserves a record's assigned split, even if the seed or weights change.
For example, if a test record and an accepted training candidate have
identical content, omitting the test ID from `records` still leaves
the candidate in the test group. A train-only freeze refuses that
candidate. Include `test` with a positive weight or remove the whole
group from the training selection. Use the original unsplit data for
a new study with different holdouts and keep previously inspected
examples out of its final evaluation.

Even without `group_by` or `temporal`, freeze uses the connected
group rules below if an existing assignment could change or multiple
positive shares involve images or files with nonempty inline text. This protects
shared transcripts and captions alongside different media files and
can require checking unselected files. The resulting `split-report.json`
has `group_by: []`. Distinct files with different transcripts can
still share a speaker. Declare `group_by` to protect that relationship.

For a simple freeze without any of those constraints, each target end is
`count × shares so far ÷ all shares`, rounded down.

With two or more positive shares, freeze verifies SHA-256 from the actual
UTF-8 text or file bytes. A conflicting digest stops the build. Extract
archive members and break files larger than 1 GiB into smaller records
before requesting splits. A single positive share still supports those
records when no connected group checks are needed. Exact copies stay
together. For repeated content in a simple freeze the cut moves
to the nearest group boundary that leaves at least one group for each
positive share, preferring the earlier boundary on ties. If repeats leave
too few distinct groups, add distinct data or set unused shares to zero.
In a simple freeze, empty selections and tiny selections of distinct records retain the
original rounding rule. Check the run log for actual counts and warnings
about empty splits. Different bytes alone cannot establish independence
between records from the same source.

**Keeping related records together**

For text imported with `lines: true`, use `"group_by": ["origin.path"]`
to keep sentences from the same file in one split. For speech recorded
in multiple sessions, the following freeze protects both the speakers
and the sessions.

```json
{
  "step": "freeze",
  "inputs": {"records": "datasets/clips"},
  "annotations": ["annotations/quality"],
  "settings": {
    "seed": 17,
    "shares": {"train": 8, "validation": 1, "test": 1},
    "group_by": ["meta.speaker", "meta.session"]
  }
}
```

Use this as the dataset's `run`. Each field names one key of `meta` or
`origin`. Keys may contain ASCII letters, digits, underscores and hyphens,
up to 128 characters, with no leading hyphen. Each record needs a nonempty
printable string or a nonempty list of such strings per field. Remove
surrounding whitespace. Values are case-sensitive and normalized to Unicode
NFC. A clip with two speakers links both speakers' other clips. A speaker
and a session with the same name remain distinct. Other useful fields
include `meta.document`, `meta.video`, `meta.trajectory` and
`meta.simulation_family`.

Tuldok checks the **entire input** for identical bytes and linked field
values, including records outside `records` and those without accepted
annotations. A nonempty inline transcript beside a file also links records
with matching text. A missing field, duplicate record ID, invalid line or
unverifiable content stops the grouped freeze. An excluded clip can connect
two accepted clips. Apply `records` on this freeze if excluded clips are
needed to establish those relationships. An earlier `select` product can
only supply the records it retained.

Each connected group with selected members inherits its members' existing
split, including assignments on excluded records. Omitted or null splits
and `unassigned` (unless named in `shares`) leave the choice open.
Conflicting assignments, absent or zero-weight destinations and too few
groups to populate every positive share stop the freeze. After fixed
assignments, the largest remaining groups go first by selected count,
with seeded ties. Tuldok chooses the split furthest below its target,
reserving enough groups to fill empty splits. Ties favor `train`, then
`validation`, then `test`, then custom names in sorted order.
Whole groups can make exact ratios impossible.

A grouped freeze writes two extra files. `split-report.json` gives the
policy, fields, seed, requested shares, input and selected counts, linked
unselected count, fixed group count and actual record and group counts
per split. Each line of `split-groups.jsonl` gives a frozen `id`, `split`
and `group` digest of the sorted input IDs in its connected component.
The digest is local to that membership. Use it to count groups when
analyzing this dataset. These checks cover declared relationships and
exact bytes. Missing relationships and near-duplicates can still leak.

#### Images saved in different encodings

In **Data → Freeze**, leave **Keep identical RGB images together across
file encodings** checked. A PNG saved at two compression levels can have
different file bytes and identical decoded pixels. These copies belong
in one split. To build both training and evaluation sets you need
another independent group. Keep `group_by` for shared sources such as
different frames of the same video.

Freeze checks every `kind: image` record when making multiple splits,
applying grouping or temporal rules, or checking an existing assignment
that could change. This includes excluded images that connect other
records. A simple freeze to a single destination can still copy images
without decoding. Image checks require Pillow in Tuldok's interpreter.
They accept readable still PNG, JPEG, WebP, BMP and GIF files up to
25 MiB and 40 million pixels each. An unreadable or animated image
stops the check. Extract animation frames with explicit source IDs
before splitting.

The checker verifies the encoded file hash, applies EXIF orientation
and compares dimensions and RGB bytes using the catalog's pixel
digest. Metadata differences alone do not separate identical RGB
images. The comparison ignores alpha and converts to 8-bit RGB.
It preserves the original files. Lossy recompression, cropping,
resizing or changes to a single pixel may evade this check. Images
declared as generic files receive only file and source checks.
For resized or recompressed copies, [review similar images](#review-similar-images)
before using the split for evaluation.

For scientific formats where RGB is inappropriate, uncheck the option
or use `"image_pixels": false` in the freeze settings. Keep explicit
source groups and verify the measurements with the appropriate reader.
Byte checks remain active. The plan warns about the weaker protection.
For a grouped freeze involving images, `split-report.json` records
`image_pixels.method` (`oriented-rgb-v1` or `bytes_only`), total image
`records`, `selected` images, distinct file hashes `decoded` and
`decoded_pixels`. When decoding, it also gives `distinct_rgb` and
the Pillow and codec versions. Record these versions when comparing
replays on different machines.

#### Time windows

In **Data → Freeze**, choose a split method. For an unseen speaker,
video or simulation family, use **By shares** and enter the source
fields under **Keep related records together**. For temporal studies,
use one of the following two methods. Each example is a freeze's
`run.settings` object.

**Group nearby windows** when a source can contribute separated
windows to different splits. This protects against frame overlap and
short gaps. It permits training on later windows than a test example.

```json
{
  "seed": 17,
  "shares": {"train": 8, "validation": 1, "test": 1},
  "temporal": {
    "source": "meta.episode",
    "start": "meta.first",
    "end": "meta.stop",
    "unit": "frame",
    "gap": 2
  }
}
```

Use a single printable source identifier per window, with the same
string and normalization rules as a group label. Within each source,
windows must stay together if they overlap or have fewer than `gap`
unused ticks between them. With a gap of two, [0,10) and [12,18)
may separate. A third window [9,13) links them, even when excluded
from selection. Dense sliding windows can join an entire episode.
Inspect `selected_sources` and `sources_in_multiple_splits` in the
report. Separated clips from one source can still be correlated.

**Hold out future windows** to evaluate forecasting on a common clock.
Omit `shares` and `source`. Supply the first allowed tick of the test
period and optionally the first tick of validation. The same cutoffs
apply to every input. Align the clocks before freezing.

```json
{
  "seed": 17,
  "temporal": {
    "start": "meta.first",
    "end": "meta.stop",
    "unit": "frame",
    "gap": 2,
    "validation_from": 10,
    "test_from": 20
  }
}
```

| Example interval | Result |
| --- | --- |
| [0,8) | Train |
| [5,12) | Excluded for crossing into validation |
| [8,10) | Excluded for entering the gap before validation |
| [10,18) | Validation |
| [18,20) | Excluded for entering the gap before test |
| [20,30) | Test |

Each window must fit completely inside one period. A gap removes ticks
immediately before each cutoff. The freeze fails if any requested
period would be empty, an existing assignment disagrees with its time
period or a connected group would cross periods. The seed still orders
rows within each split. Sort by the clock fields for sequential loading.

**Clock and coverage.** Give distinct paths in `meta` or `origin` for
the required fields, including the source when used. Every record must
have integer start and end ticks with start less than end. The interval
includes the first input tick and ends one tick past the final target.
For example, predict frames 6 and 7 from frames 0 through 5 using
[0,8). A shorter declared interval can hide leakage. Use integers with
magnitude at most 9,007,199,254,740,991 for all ticks, including
cutoffs and the nonnegative gap. The unit is a 1 to 32 character ASCII
identifier starting with a letter and containing letters, digits,
hyphens or underscores. There is no automatic unit conversion.

Both methods verify the full input, preserve identical content and
honor optional `group_by` constraints. Temporal metadata must cover
every input row, including records outside a map selection. Prepare
`records.jsonl` with the window metadata in the producing dataset.
Each window needs its own content. Reusing the same file bytes under
different window labels connects those records. Catalog sequence
releases retain whole trajectories and their existing family rules.

The grouped report includes `temporal`, `bounds_by_split`,
`eligible_before_exclusions`, `excluded_windows` and
`exclusions_by_reason`. Bounds give the earliest start and latest
exclusive end of emitted records per split. For chronological splits
`shares` is null. Each omitted eligible window appears in
`split-exclusions.jsonl` with its input ID, start, end and first reason
in time order. The file is empty if none were omitted. This audit
excludes records already filtered by selection or annotation state.

#### Benchmark contamination

Before opening a final evaluation, compare its data with the material
used for training. For a committed study, find the producer IDs with
`tu run project FIT_RUN --lineage` and `tu run project EVALUATION_RUN
--lineage`. Use the **data runs** that produced the records. Save the
JSON report with the study. For a new benchmark, check the proposed
inputs before running the evaluator.

```sh
tu contamination project TRAIN_DATA_RUN EXAM_DATA_RUN \
  --train-split train --benchmark-split test \
  --group-by meta.document --phrase-words 13 --fail-on-overlap --json > overlap.json
```

Both selectors accept a full ID or unique prefix of at least six
characters. Supply the same ID twice to check two splits of one run.
Omit a split filter to check every record on that side, including
unassigned rows. Omit `--group-by` for data without comparable source
labels. Omit `--phrase-words` to skip excerpt matching. The Python
equivalent returns the report and raises `v1.Error` if inspection fails.

```python
from tuldok_project import v1

report = v1.contamination("project", train_data_run, exam_data_run,
                          train_split="train", benchmark_split="test",
                          group_by=["meta.document"], phrase_words=13)
if report["matched"]:
    print(report["examples"])
    raise SystemExit("Review possible contamination before scoring.")
```

The CLI returns 0 for a completed check, or 3 with `--fail-on-overlap`
when it finds overlap or a requested image review candidate.
Treat any other nonzero status as an incomplete
check. An empty selection, missing data, bad individual hash, changed
product or exceeded limit prevents a report. Inspection verifies both
complete product digests, including historical products. It runs no
project code.

Each `tuldok_contamination_v1` report names both runs, references,
product digests and split filters. Each side gives `records` in the
manifest, `selected`, selected records `with_text` after normalization
and selected records `with_phrase` long enough for the requested search
(zero when disabled). The report records the grouping fields, phrase
length and Unicode version. It counts affected benchmark records once
in `matched`. The counts in `by_reason` can overlap.

| Reason | What was shared |
| --- | --- |
| `content` | Exact file bytes or UTF-8 inline text, including a nonempty transcript attached to media |
| `image_pixels` | Same oriented dimensions and RGB pixels, even across different file encodings |
| `normalized_text` | A whole nonblank text passage after Unicode NFKC normalization, case folding and collapsing whitespace |
| `phrase` | A contiguous sequence of 2–64 whitespace-delimited words of the chosen length in normalized text. Punctuation stays attached. Phrases cannot cross record or passage boundaries. |
| A field such as `meta.document` | A shared source label in this field. Repeat `--group-by` for up to 16 fields using the freeze rules. Labels must have the same meaning in both products. |
| `connected` | An indirect connection through exact content, decoded images, normalized text or declared labels without a direct match on those keys. Records outside both selections may form links. Phrases never join groups. |

Text comparisons include inline text and UTF-8 files marked `kind:
text`. Record IDs alone never establish a match. For each shown benchmark
ID, `training_by_reason` gives the first matching training ID in lexical
order for each reason. `--limit` (1–1,000, default 20) caps the example
list in benchmark ID order. `truncated` applies only to that list.

With `--phrase-words N`, add `--phrase-details` to measure the extent of
the overlap. Python accepts `phrase_details=True` with `phrase_words=N`.
The default report stays unchanged. The additional `phrase_coverage`
object describes **all selected benchmark records**, even with `--limit 1`.

| Field | Meaning |
| --- | --- |
| `words` | Normalized benchmark words, including passages shorter than N. |
| `matched_windows` | Benchmark starts whose N words occur in any selected training passage. Each start counts once regardless of repeats in training. |
| `covered_words` | Benchmark word positions in the union of those windows. Overlapping windows share positions. |

For instance, two matching three-word windows starting at 2 and 3
cover four words. Each shown phrase match has a `phrase_detail` with
the same counts for that benchmark record and one matching pair of
locations. Use the training ID in `training_by_reason.phrase`.
Both `benchmark` and `training` give the `passage` (`inline` text or
`file`) and zero-based `start` in normalized words. To locate the
match, normalize that passage as above and take `words[start:start+N]`.
For the chosen training ID, the first matching benchmark window wins,
then the first matching training window. Inline passages precede files.
The counts include matches to other records as well. No passage text
is returned. Corpus overlap alone cannot establish which examples
a trainer sampled or whether a model memorized them.

The [image checks](#images-saved-in-different-encodings) also run on
historical products even if the original split used only bytes. Each
side with image records includes its own `image_pixels` coverage.
The audit allows four billion decoded pixels per product, counting
each distinct encoded image once. It decodes one file at a time.
Use `--skip-image-pixels` or `image_pixels=False` in Python only when
you accept that the check can miss re-encoded images.

#### Larger text corpora

The default allows 32 MiB for each product's root `records.jsonl`
and separately 32 MiB for that product's referenced text files.
For a larger search, choose `--corpus-mib` or `corpus_mib` in Python
(an integer from 1 to 4096). For example, with a 256 MiB budget a
140 MiB manifest and 180 MiB of text files in the same product fit.
Repeated references count each time. The limits apply to all records
even if the selected split is smaller.

```sh
tu contamination project TRAIN_DATA_RUN EXAM_DATA_RUN --phrase-words 13 \
  --corpus-mib 256 --fail-on-overlap --json
```

```python
from tuldok_project import v1

report = v1.contamination("project", train_data_run, exam_data_run,
                          phrase_words=13, corpus_mib=256)
print(report["training"]["phrase_windows"], report["matched"])
```

The report records `corpus_mib`. Each side gives `manifest_bytes`
(including blank lines), `file_text_bytes` (excluding inline text,
already in the manifest), and `phrase_windows` (all selected windows
searched, including repeats, zero when disabled). Earlier reports may
lack these fields. A failed verification or exceeded limit produces
an error without an overlap result. Never count a failed audit as a
clean evaluation panel.

The checker reads manifests line by line and text files individually.
It verifies those bytes against the recorded product. The budget limits
the inputs. Memory use also depends on record count, source links, the
benchmark index and any requested image comparison. Each manifest allows
up to 200,000 unique records, 64 KiB per line and 32 MiB of distinct
UTF-8 payload paths. Extract archive members first. Individual text
files remain limited to 1 MiB. Across the two products the
checker allows one million content, image, normalized text and source links
combined, plus one million phrase occurrences in selected benchmark
passages. It scans training phrases against this index.

Review `overlap` findings before interpreting scores. Boilerplate and
legitimate shared context can match. A `no_match` result covers only
these checks. Independence remains `unknown`. The report cannot see
omitted data, prove which records a script sampled, identify every
paraphrase or detect re-encoded media in general.

#### Review similar images

If training and evaluation may share resized or recompressed images,
use the optional thumbnail comparison. This example checks two splits
of a single data product. It leaves the source files and split unchanged.

```sh
tu contamination project DATA_RUN DATA_RUN --train-split train \
  --benchmark-split test --image-rmse 5 --fail-on-overlap --json > images.json
```

```python
report = v1.contamination("project", data_run, data_run,
                          train_split="train", benchmark_split="test", image_rmse=5)
for pair in report["near_images"]["examples"]:
    print(pair["benchmark"], pair["training"], pair["rmse"], pair["alternatives"])
if report["status"] in ("overlap", "review"):
    raise SystemExit("Review the data before scoring.")
```

Choose an integer cutoff from 0 to 32. Lower values require closer
agreement. Start by checking known copies and unrelated examples from
your own training data, then fix the cutoff before checking the holdout.
The example value 5 was tested on synthetic images and screenshots.
It has no universal interpretation. Even zero error can hide a changed
label or symbol. Crops, rotations, contrast changes and other edits
can escape detection. Compare the originals, including the alternatives.
For confirmed copies, [link the reviewed files](#resolve-image-pairs-offline)
or add a reliable shared source ID such as
`meta.original`, include it in the freeze's `group_by`, rebuild the
affected split and repeat the audit. For a fixed external benchmark,
exclude the shared sources from training and rebuild affected fits.

The existing `matched`, `by_reason` and `examples` keep their original
meaning. Similarity alone never joins source groups. When requested,
`near_images` reports the following information.

- `already_exact` counts selected benchmark images with identical
  oriented RGB pixels in the training selection. The search covers
  the remaining `searched` images. A text or source match can also
  have a visual candidate.
- `candidates` counts benchmark records with a training image within
  `max_rmse`. `ambiguous` counts those with several. The overall
  status is `overlap` for existing match reasons, `review` for visual
  candidates alone and `no_match` if both checks found nothing.
- `examples` shows the nearest training record and up to two
  `alternatives` within the cutoff, ordered by error then training ID.
  `within_threshold` counts all eligible training records for the
  example and `tied_records` counts those tied for first. Examples
  are ordered by best error then benchmark ID. The same `--limit`
  applies separately to each example list. Each has its own
  `truncated` flag. `offset` counts skipped image cases, starting at zero.

The method `oriented-rgb-bilinear-16-gaussian-rmse-v1` resizes
the verified RGB image to 16 × 16 using Pillow bilinear resampling
with `reducing_gap=4.0`, then applies a Gaussian blur of radius
0.5. `squared_error` sums the squared differences over all 768
channel values on the 0–255 scale. The score is
`rmse = sqrt(squared_error / 768)`. The cutoff is inclusive.
Search uses sums over the entire thumbnail and then over disjoint tiles
to rule out pairs. The `training_thumbnails` and `query_thumbnails`
counts reflect deduplication for search. Counts of candidates and ties
still use record IDs.

Both selections must include images, and pixel checks must be enabled.
The additional limits are 100,000 distinct oriented rasters across
both full products, 25 million pairs reaching the tile check
(`coarse_pairs`) and 250,000 reaching the full distance calculation
(`fine_pairs`). Exceeding a limit stops the audit. For a larger corpus,
partition it into smaller products and check every training partition
against every benchmark partition. Keep the full source grouping checks
separate so partitioning cannot hide a transitive connection.

#### Resolve image pairs offline

Create a local review page outside the repository. Use the same
data run twice for two splits of one freeze. Both run IDs and the
split filters appear under **Inputs and search limits**.

```sh
tu contamination project DATA_RUN DATA_RUN --train-split train \
  --benchmark-split test --image-rmse 5 --limit 10 \
  --image-review ~/pairs-01.html
```

Python accepts `image_review=path` on `v1.contamination`. Choose a new
`.html` file. The exporter verifies the product digests and file hashes
again and publishes the complete file with owner-only permissions.
Keep it private. It contains the audit report and embedded RGB previews
with metadata removed. Previews retain the aspect ratio and have a
maximum edge of 1,024 pixels. Inspect the originals if fine details,
alpha or color profiles matter.

1. Open the HTML locally with JavaScript enabled. Use **Next** to
   inspect alternatives. The lowest error can point to the wrong
   source. [Try the example](../plans/single-computer-ai-research/d9-review.html)
   where the correct screenshot is second.
2. Choose **Same source**, **Different sources** or **Undecided**.
   Each decision applies to every occurrence of the same pair of file
   hashes on this page. Only **Same source** creates a link.
3. Choose **Save decisions** before closing or reloading. The page
   holds changes in memory. The downloaded `tuldok_image_review_v1`
   JSON records the report, record and file identities, decisions and
   proposed settings. It omits the images. Keep this evidence with
   the study. The page cannot modify project files.
4. Open **Freeze settings** and merge the proposed `image_links`
   into `run.settings` of the freeze that assigned the splits. The
   same object is under `settings` in the download. Preserve prior
   pairs and remove duplicates. An empty object adds no constraints.
   Save and commit the definition, review the plan, build and audit
   the new run. Previous products and audits remain historical.

Each link is an array of two different lowercase SHA-256 digests of
the encoded image files. Both must still occur as images in the
freeze input, even if excluded by annotation or selection. Replacing
an image can invalidate a link and require another review. Links join
transitively with identical content, source fields, other links and
temporal constraints. Conflicting prior assignments or chronological
cutoffs stop the build. Repair the original split upstream. A second
freeze cannot undo a holdout. The split report retains the canonical
pairs. A decision of **Different sources** never overrides a constraint.

Preview data after base64 encoding is limited to 24 MiB. Reduce
`--limit` for large images. To continue after the first ten cases,
repeat the command with the same selections, `--image-offset 10`
and a fresh filename. Python accepts `image_offset=10`. The offset
counts benchmark cases, including all shown alternatives together.
It changes only the image example page. The full search, totals and
exit status stay the same. Each page shows at most three training
matches per case. Check `within_threshold` for additional candidates.

#### Reuse and file identity

Freeze and select now assign unique paths when different input files
would otherwise land at the same address under `files/`. Multi-split and
grouped freezes verify output file bytes against the grouped digest.
Review and rebuild older affected products before reuse. Committed and
scratch runs record `separated-windows-v1` for proximity groups,
`chronological-windows-v1` for forward cutoffs,
`connected-sources-v1` for explicit `group_by` without time windows,
`whole-content-v3` for all other freezes and `record-paths-v1` for
selections. Freeze dependency evidence appends `+oriented-rgb-v1`
or `+bytes-only` to the base policy. Earlier freeze evidence cannot
show whether decoded pixels were checked. Review the new plan before
rebuilding, including for single-destination or non-image datasets.
Earlier versions could also overwrite a test assignment with `train`.
Earlier files and run history remain available. Import and selection
policies are unchanged.

The output holds their
files linked under `files/` (an archive member brings its whole archive)
and `records.jsonl` with each record's keys, `split` and `annotations`: per
task by name, its `state` and `value`, for each task whose annotation of the
record is not stale.

```
{"id":"images__cat.png","kind":"image","path":"files/images/cat.png","sha256":"9f…","bytes":5120,"rights":"…","origin":{"path":"images/cat.png"},"split":"train","annotations":{"scene-quality":{"state":"accepted","value":"clean"}}}
```

Stale annotations, records left out by their state, records with no
annotation, invalid annotation lines, stale annotations of the other tasks
and missing files skipped by a simple freeze are counted in the run's log.
A record whose id is not one of `records.jsonl` (a file of an input
with no `records.jsonl`) gets one made as `import` makes them.

A frozen dataset's run records the SHA-256 of each task's line file as it
read it; see [Build states](#build-states).

Example, `datasets/scene-photos.json` and `datasets/scene-photos-v1.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "dataset",
  "title": "Scene photos",
  "run": {
    "step": "import",
    "settings": {"source": "data/scenes", "pattern": "**/*.png", "rights": "Photographed by us; free to use."}
  }
}
```

```json
{
  "format": "tuldok_definition_v1",
  "kind": "dataset",
  "title": "Scene photos v1, frozen",
  "run": {
    "step": "freeze",
    "inputs": {"records": "datasets/scene-photos"},
    "annotations": ["annotations/scene-quality"],
    "settings": {"seed": 7, "shares": {"train": 8, "validation": 1, "test": 1}}
  }
}
```

**`generate`** makes a dataset by asking a model that the machine's Pumas
endpoint serves (see [The Pumas endpoint](#the-pumas-endpoint)): one request
per item, over HTTP, the endpoint's address given by the build and never
written in the folder. Its run takes no input, or one, `"inputs": {"prompts":
"datasets/<name>"}`, and no `annotations`. Settings:

| Setting | Required | Rule |
| --- | --- | --- |
| `make` | yes | `text` or `image` |
| `model` | yes | the served model's alias: 1 to 256 bytes, no control characters, no spaces around it |
| `profile` | no | the profile it is served with, 1 to 128 of `A-Z a-z 0-9 . _ -`; needed when the endpoint serves the model with more than one |
| `prompt` | yes | 1 to 16,000 characters: the request, with `{n}` (the item's number from 1) and, with an input, `{text}` (the prompting record's text); `{{` and `}}` are literal braces |
| `count` | without an input | how many to make, 1 to 100,000; not with an input |
| `per` | no | with an input only: how many for each of its text records, 1 to 1,000, default 1 |
| `seed` | no | 0 to 4,294,967,295; item `n` is asked with `seed + n − 1` when the capability takes a seed (it advertises a `seed` bound and its options kind has one: `image_generation`) |
| `options` | no | at most 32 options of the capability, numbers: `max_tokens`, `temperature`, `top_p` for text, `width` and `height` (both required) for images; each must be advertised with a bound by the endpoint and within it, and `seed` is not one |
| `rights` | yes | 1 to 1,000 characters: what may be done with what is made |

Before anything is asked the step reads what the endpoint serves
(`GET /v1/served-models`) and fails, saying why, when the model or profile is
not served, no capability of it is available to make the output (`text`, or
`png_base64` for an image) from a text, an option is not one the capability
takes or is outside its advertised bounds, or a prompt (`input_characters`) or
a seed is. The capability is the first of the model's available ones that
makes the output, in the endpoint's order. A request refused before the
provider took it (outcome `not_admitted`) is asked again after 1 s and after 2
s more; a third refusal, or any other failure, fails the step with the item's
number and the endpoint's reason. What was made stays in the failed run's
directory and is no product. With an input, one request is made for each text
record of its product (inline, or a UTF-8 file of at most 64 KiB) times `per`,
in the product's order; records of other kinds are skipped and counted. An
input shown through a `view` is refused.

Its product holds `records.jsonl` and, for images and texts too long for one
line, the files under `files/`:

```
{"id":"g000001","kind":"text","text":"Waves fold over.","sha256":"…","bytes":16,"rights":"…","origin":{"generated":{"model":"writer","profile":"writer-cpu","capability":"chat_generation","prompt":"Write line 1 of a short poem.","seed":null,"options":{"max_tokens":64},"input":null}}}
{"id":"g000001","kind":"image","path":"files/g000001.png","sha256":"…","bytes":5120,"rights":"…","origin":{"generated":{"model":"painter","profile":"painter-gpu","capability":"image_generation","prompt":"A picture of a red ball, number 1.","seed":100,"options":{"width":64,"height":32},"input":"subjects.txt__1"}}}
```

`seed` is the seed the item was made with (for an image, the one the endpoint
reports), null when the capability took none; `input` is the prompting
record's id, or null. A generated dataset is built again only when its
definition or its input changes; a model need not give the same content
again, and annotations that no longer fit are then stale. Its run keeps the
endpoint's address and reported version (`endpoint` of `run`; see
[The run directory](#the-run-directory));
on a machine with no endpoint set, a plan shows it `blocked`.

Example, `datasets/poem-lines.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "dataset",
  "title": "Poem lines",
  "run": {
    "step": "generate",
    "settings": {"make": "text", "model": "writer", "prompt": "Write line {n} of a short poem.", "count": 3,
                 "seed": 5, "options": {"max_tokens": 64, "temperature": 0.7},
                 "rights": "Made by a model; anything may be done with it."}
  }
}
```

**`embed`** writes embeddings of its input's records (see
[A dataset's embeddings](#a-datasets-embeddings)) by asking the embedder the
machine's Pumas endpoint serves. Its run takes one input, `"inputs":
{"records": "datasets/<name>"}`, and no `annotations`. Every setting is
optional:

| Setting | Rule |
| --- | --- |
| `model`, `profile` | the served alias (and its profile) to embed with. Without one, the machine's `embedding_model` (see [The project directory on this machine](#the-project-directory-on-this-machine)); without that, **EmbeddingGemma 2**: the served model whose alias or model id holds `embeddinggemma-2` (ignoring case), `unsloth/embeddinggemma-2-GGUF` first. When none is served the step fails naming the embedders the endpoint does serve; another model is never chosen in its stead |
| `prefix` | at most 1,000 characters put before each text; default the machine's `embedding_prefix`, else `task: clustering \| query: ` |
| `dimensions` | 1 to 4,096, asked as `{"kind": "embeddings", "dimensions": d}` (Pumas truncates and renormalises); checked against an advertised bound |
| `name` | the set's name, 1 to 64 of `a-z 0-9 . _ -`; default the input's name |
| `batch` | records a request carries, 1 to 256, default 32, at most the advertised `input_count` (and `image_count`, 4 when none, for images) |

Texts (inline, or UTF-8 files of at most 64 KiB) are asked by
`text_embedding` with `{"kind": "text_batch", "texts": [...]}`; PNG and JPEG
images of at most 8 MiB by `multimodal_embedding` with `{"kind":
"content_batch", "items": [{"parts": [{"kind": "image", ...}]}]}`; other
records are not embedded and are said so in the index's `notes`. The
answer must hold one finite vector per item, all of one length. Before
anything is asked the step reads what the endpoint serves and fails when the
model is not served, cannot embed any kind the input holds, or `dimensions`
is past its bound. A request refused before the provider took it is asked
again after 1 s and 2 s; anything else fails the step with the batch's first
record. Every batch answered is kept in the run's output as it comes; when
the dataset's last run failed, the next build takes the rows that run was
answered, asked with the same input run, model, prefix and dimensions, and
asks only for the rest. Its product holds only `embeddings/<name>.npy` and
`.json`, `source` naming the input and its run, `model` what answered
(`name`, `model_id`, `profile`, `capability`, `dimensions_asked`,
`named_by`: `definition`, `setting` or `default`, `via: "pumas"`). Like a
`generate`, its run keeps the endpoint it asked, and a plan on a machine with
no endpoint shows it `blocked`.

**`select`** takes some of its input's records: `"inputs": {"records":
"datasets/<name>"}` and `"settings": {"records": [ids]}` (1 to 20,000
different ids). Its product holds exactly those records in the input's
order, each line as the input has it (its `split` and `annotations` kept),
its file linked under `files/`, its hash added when the input has none. An
id the input does not have fails the step. A selection on the map becomes
such a dataset. Distinct source files that would map to the same output
path get separate addresses. When grouping sources for evaluation, apply
`freeze` with `records` and `group_by` to the full dataset so the grouping
can include links through unselected records.

##### `annotate`: an annotation set made by an annotator

A dataset whose run is `"step": "annotate"` makes an **annotation set**: the
annotations of one annotator (a project's script, or a model behind the
Pumas endpoint) for one task, beside the task's own annotations in Git. Its
run takes one input, `"inputs": {"records": "datasets/<name>"}`, the task's
dataset, and `"annotations": ["annotations/<task>"]`. Unlike the other steps
it may have `command`, `environment` and `env`: the command is the project's
annotator, run in its environment from the code snapshot. Exactly one of
`run.command` and `settings.pumas`. Settings:

| Setting | Required | Rule |
| --- | --- | --- |
| `by` | yes | `{"kind": "model", "script" or "person", "name": 1 to 200 characters, "version"?}`: what makes the annotations |
| `pumas` | no | `{"model", "profile"?, "instruction"?}`: ask this model of the machine's Pumas endpoint instead of a command; for `text`, `class` and `tags` as a suggestion is asked, for `boxes` and `polygons` on images as a JSON list asked of a vision model |
| `limit` | no | at most this many records, 1 to 1,000,000 |
| `options` | no | an object of at most 8 KiB, given to the command as `TULDOK_ANNOTATE_OPTIONS` |

**The command's contract.** It runs with these variables: `TULDOK_RECORDS`
(the input product), `TULDOK_TODO` (a file of the input's record lines still
to annotate, their paths made absolute), `TULDOK_TASK` (the task's
definition), `TULDOK_ANNOTATIONS` (the file to append lines to),
`TULDOK_FILES` (the directory for sidecars) and `TULDOK_ANNOTATE_OPTIONS`.
It appends one line per record, `{"record", "value", "confidence"?,
"note"?}`, in any order, writes the sidecars its values name under
`TULDOK_FILES`, and may print progress lines. When it ends with status 0 the
step keeps the last valid line of each record of the input, drops and counts
the rest, and writes the product:

```
annotator.json      {"format": "tuldok_annotator_v1", "task", "by": {"kind", "name", "version"?, "settings"}, "records", "made", "at"}
annotations.jsonl   {"record", "sha256", "value", "confidence"?, "note"?} per record, sorted by record
files/              the sidecars the lines name
```

`by.settings` is the run's settings without `by`. A run of the same
definition that failed or was cancelled is resumed by the next build: its
valid lines (and sidecars) whose records are unchanged are kept, and only the
other records are given to the command (or asked of the model).

The sets of a task (the kept set, `annotations/<task>.jsonl`, and every
annotate's product for it) are compared on the Annotate tab (Review): their
agreement per pair and per record, the most disputed records, each drawn
over the record, and a decision (keep one set's annotation, keep two sets'
together, or reject them) kept as an unsaved edit of `annotations/<task>.jsonl`
whose `from` names the set, its run and what made it; a kept sidecar is
copied into `annotations/<task>/` by Save.

### `model`

A model is an architecture. It produces nothing by itself; recipes train it.

| Field | Required | Rule |
| --- | --- | --- |
| `entry` | no | non-empty string naming the code entry point, for example `surrogate.models:DivergenceFreeStepper` |
| `config` | no | object, free content; not together with `config_file` |
| `config_file` | no | code path |
| `sources` | no | at most 64 code paths |

Example, `models/divergence-free-stepper.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "model",
  "title": "Divergence-free U-Net stepper",
  "entry": "surrogate.models:DivergenceFreeStepper",
  "sources": ["surrogate/models/stepper.py", "surrogate/models/unet3d.py"]
}
```

### `recipe`

A recipe trains a model; its product is weights.

| Field | Required | Rule |
| --- | --- | --- |
| `run` | unless `earlier_work.rebuild` is `no` | see the `run` block |
| `model` | no | reference to `models/` |
| `group` | no | the `id` of one of the project's `groups` in `tuldok.json`: the section of the map it is shown in |
| `change` | no | `training-policy`, `architecture`, `refinement`, `component` or `sweep-trial`: the kind of change this model makes |
| `derived_from` | no | reference to another recipe in `recipes/`: the model this one was branched from. Never the recipe itself, and following `derived_from` never comes back to where it started |
| `compared_with` | no | at most 50 objects, each `recipe` (reference to another recipe, each once in the list), `explanation` (1 to 2,000 characters) and `excerpt` (optional, at most 2,000 characters); no other field |
| `serve` | no | how Tuldok serves the model: `module_file` (a code path of a `.py` file, required), `function` (default `predict`), `load`, `backend` (`local`, the default and only one), `environment` (default `run.environment`; one of the two is required), `idle_minutes` (1 to 1,440), `start_seconds` (1 to 3,600), `request_seconds` (0.1 to 600), `gpu`, `example` (an object); see [Serving a model](#serving-a-model). Not an input: it never makes the model out of date |
| `sweep` | no | a trial of a sweep (see [`sweep`](#sweep)): `definition` (reference to `sweeps/`), `trial` (its number, 1 or more) and `values` (the settings it was given, by path, at most 16); written by Tuldok when it runs the sweep |
| `generations` | no | only `"mixed"`: it trains on data of more than one generation on purpose (see [Data generations](#data-generations)); a branch and a sweep's trial carry it |

The label `short`, when a recipe has it, is the text of its node on the map
(at most 16 characters are shown). `derived_from` and `compared_with` say how
recipes relate on the map; they are not inputs, so building never follows
them, and a comparison may run both ways.

Example, `recipes/pilot-dense-k1.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "recipe",
  "title": "Pilot stepper on sinusoidal scenes, one output per pass",
  "model": "models/divergence-free-stepper",
  "run": {
    "command": ["python", "-m", "surrogate.train", "{settings}", "{output}", "--device", "cuda"],
    "environment": "environments/cuda-torch",
    "settings_file": "surrogate/configs/pilot-dense-k1.json",
    "inputs": {"training": "datasets/sinusoidal-v1"},
    "env": {"SURROGATE_DATA": "{inputs.training}"},
    "outputs": {
      "weights": {"path": "model.pt", "role": "weights"},
      "log": {"path": "log.jsonl", "role": "log"}
    },
    "resources": {"gpu": true},
    "sources": ["surrogate/train.py", "surrogate/models"]
  }
}
```

### `step`

A step is any other command whose output something needs, such as building a
solver.

| Field | Required | Rule |
| --- | --- | --- |
| `run` | unless `earlier_work.rebuild` is `no` | see the `run` block |
| `generation` | no | the data generation of what it makes (a solver, a source), 1 to 64 characters of `a-z`, `0-9`, `.`, `_` and `-`, not `mixed`; without it, its inputs' (see [Data generations](#data-generations)) |

Example, `steps/reference-solver.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "step",
  "title": "Rheon reference solver probe",
  "run": {
    "command": ["cargo", "build", "--release", "--locked", "--manifest-path", "probes/reference/Cargo.toml"],
    "env": {"CARGO_TARGET_DIR": "{output}"},
    "outputs": {"probe": {"path": "release/rheon-reference-probe", "role": "file"}},
    "sources": ["probes/reference/Cargo.toml", "probes/reference/Cargo.lock", "probes/reference/src"]
  }
}
```

### `benchmark`

A benchmark measures **subjects** (the things being compared, usually trained
recipes) on **cases** (usually one split of a dataset) and reports **metrics**.
Its command runs once per subject.

| Field | Required | Rule |
| --- | --- | --- |
| `run` | unless `earlier_work.rebuild` is `no` | see the `run` block; `outputs` must declare exactly one output with role `results` |
| `metrics` | yes | 1 to 64 objects, see below |
| `subjects` | yes | 0 to 1,000 objects, see below |
| `cases` | no | `{"dataset"?: reference to datasets/, "split"?: non-empty string, "count"?: integer ≥ 0}` |
| `summary` | no | `{"group_by"?: up to 8 distinct ids, "statistics"?: distinct names from mean, median, p10, p90, min, max}` |
| `assessment` | no | [Tolerances and objectives](#tolerances-and-objectives). Requires at least one subject and a positive `cases.count`. |
| `generation` | no | the data generation its cases come from, 1 to 64 characters of `a-z`, `0-9`, `.`, `_` and `-`, not `mixed`; without it, its cases' data's (see [Data generations](#data-generations)) |
| `generations` | no | only `"mixed"`: its subjects may come from different data generations |

A metric is `{"id", "title", "units"?, "better"}`: `id` matches
`^[a-z][a-z0-9_]{0,63}$` and is unique in the benchmark; `title` is 1 to 200
characters; `units` is any string; `better` is `lower`, `higher` or `none`.

A subject is `{"name", "title"?, "recipe"?, "argument"?}`: `name` follows the name
rule and is unique in the benchmark; `title` is 1 to 200 characters; `recipe` is a
reference to `recipes/`; `argument` is the string that replaces `{subject}`.
Omitting `argument` uses the subject name. An explicit `""` passes an empty
string. Line breaks within an argument stay in that argument. The only
placeholder an argument may hold is `{recipe}`, the path of that recipe's
product, and only when the subject has a `recipe`.

`summary.group_by` names the dimensions the summary is split by, written with the
metric id pattern. `summary.statistics` says which statistics every summary row
with measured values must fill; without it, all six.

Example, `benchmarks/dense-development-240.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "benchmark",
  "title": "Sinusoidal development scenes, 240-output rollouts",
  "run": {
    "command": ["python", "-m", "surrogate.bench", "run", "--suite", "dense-development-240", "--subject", "{subject}", "--output", "{output}/result.json"],
    "environment": "environments/cuda-torch",
    "inputs": {"cases": "datasets/sinusoidal-v1"},
    "env": {"SURROGATE_DATA": "{inputs.cases}"},
    "outputs": {"results": {"path": "result.json", "role": "results"}},
    "sources": ["surrogate/bench"]
  },
  "metrics": [
    {"id": "velocity_error_final", "title": "Final velocity error", "units": "ratio", "better": "lower"},
    {"id": "time_per_output_ms", "title": "Time per output", "units": "ms", "better": "lower"}
  ],
  "subjects": [
    {"name": "persistence", "title": "No change: the error any model must beat", "argument": "persistence"},
    {"name": "pilot-dense-k1", "recipe": "recipes/pilot-dense-k1", "argument": "checkpoint:{recipe}/model.pt"}
  ],
  "cases": {"dataset": "datasets/sinusoidal-v1", "split": "development", "count": 8},
  "summary": {"group_by": ["cells_per_metre"]}
}
```

### `environment`

An environment says which Python and packages a command needs. Commands whose
first word is `python` name one.

| Field | Required | Rule |
| --- | --- | --- |
| `python` | yes | `3.<minor>`, for example `3.12` |
| `device` | yes | `cpu` or `cuda` |
| `packages` | yes | Up to 64 entries, package name to exact version. An empty object is valid only on CPU without `install`. Names match `^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$`; versions match `^[0-9A-Za-z][0-9A-Za-z.+!_-]*$`, so `2.8.0+cpu` is allowed and `>=2.8` is not |
| `install` | no | `{"requirements": <code path>, "index_urls"?: up to 4 https:// URLs}` |

`earlier_work` is not allowed here.

For a program that needs only Python, explicitly declare `"packages": {}`
on CPU without an install recipe. The desktop's **Required packages**
field accepts `stdlib`. This still checks Python major and minor.
It declares no third-party versions and does not restrict imports.
Older clients requiring a package entry will refuse these definitions.
Use a compatible reader or keep the script standalone. Existing
definitions with package pins require no migration.

Example, `environments/lab-cpu.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "environment",
  "title": "Lab CPU environment",
  "python": "3.12",
  "device": "cpu",
  "packages": {"numpy": "2.3.5", "torch": "2.8.0+cpu"},
  "install": {
    "requirements": "tuldok/requirements-cpu.lock",
    "index_urls": ["https://download.pytorch.org/whl/cpu"]
  }
}
```

### `chart`

A chart is drawn from one benchmark's summary.

| Field | Required | Rule |
| --- | --- | --- |
| `benchmark` | yes | reference to `benchmarks/` |
| `form` | yes | `ranking`, `tradeoff`, `progression` or `comparison` |
| `metric` | yes | a metric id of that benchmark |
| `metric_x` | when `form` is `tradeoff`; otherwise not allowed | a metric id of that benchmark |
| `statistic` | no | `mean`, `median`, `p10`, `p90`, `min` or `max`; default `median` |
| `subjects` | no | distinct subject names of that benchmark; default all |
| `group` | no | one of that benchmark's `summary.group_by` |

`earlier_work` is not allowed here.

Example, `charts/final-velocity-ranking.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "chart",
  "title": "Final velocity error by subject",
  "benchmark": "benchmarks/dense-development-240",
  "form": "ranking",
  "metric": "velocity_error_final",
  "group": "cells_per_metre"
}
```

### `annotation`

An annotation task says what is recorded about the records of one dataset
(see [Looking inside a product](#looking-inside-a-product) for records). Its
annotations are the lines of `annotations/<name>.jsonl` beside it. A task is
never built: it has no `run`, no product, and the state `none`. Planning a task
plans its dataset in its place.

| Field | Required | Rule |
| --- | --- | --- |
| `dataset` | yes | reference to `datasets/` |
| `task` | yes | `review`, `class`, `tags`, `text`, `boxes`, `spans`, `segments`, `polygons`, `mask`, `depth`, `keypoints`, `ranking`, `timeseries`, `track`, `points` or `box3d` |
| `vocabulary` | for every task but `review`, `text` and `depth`, which allow none | 1 to 500 different **terms**, each 1 to 200 characters without control characters; for `ranking`, the candidates ranked |
| `keypoints` | for `keypoints` only, required | 1 to 100 different names: the points of one instance, in the order its values list them |
| `skeleton` | for `keypoints` only | pairs of those names, joined when drawn |
| `sigma` | for `keypoints` only | a number above 0: the spread of the agreement measure (OKS); default 0.1 |
| `units` | for `depth` only, required | the units of the depth values, 1 to 40 characters, such as `m` |
| `mask` | for `mask` only | `semantic` (a pixel's value is its class) or `instance` (each value is one object); default `semantic` |

`earlier_work` is not allowed here. `card` is where the guide for the people
and agents who annotate is written.

What an annotation's `value` is, by task, and which records it may describe:

| Task | `value` | Records of kind |
| --- | --- | --- |
| `review` | always null; the state is the decision | any but `file` |
| `class` | one term | any but `file` |
| `tags` | a list of different terms, possibly empty | any but `file` |
| `text` | a string of at most 64 KiB in UTF-8: a caption, a transcript, a summary | any but `file` |
| `boxes` | a list of `{"term", "x", "y", "w", "h"}`, numbers in pixels of the image; `x` and `y` at least 0, `w` and `h` above 0, the box inside the image | `image` |
| `spans` | a list of `{"term", "start", "end"}`, whole numbers of characters (code points) of the text; 0 ≤ `start` < `end` ≤ the text's length | `text` |
| `segments` | a list of `{"term", "start", "end"}` with an optional `"text"` (a string of at most 64 KiB), numbers of seconds; 0 ≤ `start` < `end` ≤ the sound's length | `audio` |

| `polygons` | a list of `{"term", "points": [[x, y], …]}`: 3 to 10,000 points in pixels, inside the image | `image` |
| `mask` | `{"file": <sidecar .png>, "classes"}` or `{"rle": [[value, count], …], "classes"}`: `classes` maps a pixel value (`"1"` to `"65535"`) to a term, 0 is nothing; `rle` gives the pixels row by row from the top left and covers the image | `image` |
| `depth` | `{"file": <sidecar .npy>}`: a 2-D array (height, width) of float32, float64 or uint16 in the task's units; 0 and non-finite values are no depth | `image` |
| `keypoints` | a list of `{"term", "points"}`, one point per name of the task's `keypoints`: `[x, y]`, `[x, y, v]` (v 0, 1 or 2) or null | `image` |
| `ranking` | a list of different terms, best first | any but `file` |
| `timeseries` | a list of `{"term", "start", "end"}`, 0 ≤ `start` < `end`: seconds of a sound, or positions along the first axis of an array | `audio`, `array` |
| `track` | a list of `{"track", "term", "frames": [{"frame", "x", "y", "w", "h"}, …]}`: `track` an id of 1 to 64 characters, once per annotation; frames whole numbers increasing, below the array's first axis; boxes inside its frames | `array` |
| `points` | a list of `{"term", "indices": [i, …]}` (indices increasing, below the cloud's point count), or `{"file": <sidecar .npy>, "classes"}`, a 1-D array of one whole number per point (0: no object) | `pointcloud` |
| `box3d` | a list of `{"term", "center": [x, y, z], "size": [l, w, h], "yaw"}`, sizes above 0, `yaw` in radians about z | `pointcloud` |

An item of a list value, and an object value, may also carry `"confidence"`, a
number from 0 to 1. A list holds at most 1,000 items, and an item no other key. The value may be
null in any state but `accepted`. The record's kind, an image's size, a text's
length and a sound's length are known only from the dataset's product, so the
folder check cannot apply those rules; Tuldok applies them when an annotation
is made.

Example, `annotations/scene-quality.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "annotation",
  "title": "Scene quality",
  "card": "notes/annotating/scene-quality.md",
  "dataset": "datasets/sinusoidal-v1",
  "task": "class",
  "vocabulary": ["clean", "noisy", "broken"]
}
```

#### The annotations file

`annotations/<name>.jsonl` holds the annotations of task `<name>`, one JSON
object per line, one line per record. A record with no line is not annotated.
The keys, in this order:

| Key | Required | Rule |
| --- | --- | --- |
| `record` | yes | the record's id: 1 to 600 characters, no control characters; each record once |
| `sha256` | yes | the SHA-256 of the record's content when it was annotated (64 lowercase hexadecimal characters), or null |
| `state` | yes | `draft`, `accepted`, `needs-work` or `rejected` |
| `value` | yes | as the task says, or null |
| `note` | no | a string of at most 4,000 characters |
| `by` | yes | `owner`, or `agent:` followed by 1 to 80 characters (the agent credential's name, cut) |
| `at` | yes | a real UTC time, `YYYY-MM-DDTHH:MM:SSZ` |
| `from` | no | an object of at most 2 KiB, written compact, saying what suggested the value; kept as it is |

The file is written in one exact form, so that Git shows one changed line per
changed annotation:

- lines sorted by `record`, comparing the bytes of its UTF-8;
- each line written compact (`,` and `:` with no spaces), with characters
  other than ASCII written as themselves rather than as `\u` escapes, the keys
  in the order above and the keys of an item in the order `track`, `frame`,
  `term`, `x`, `y`, `w`, `h`, `start`, `end`, `text`, `points`, `indices`,
  `center`, `size`, `yaw`, `frames`, `confidence` (an object value: `file`,
  `rle`, `classes`, `confidence`; `classes` by number);
- each line ending with `\n`, the last one included.

A file with no line left is deleted when it is saved. The JSON rules above
apply to each line: no repeated key, no `NaN` or `Infinity`, and no escaped
half of a surrogate pair.

The check reads every line. A line that is not such an object, a value the task
does not allow, a record that an earlier line has, and a line whose record
does not sort after the one above it are errors; a term outside the
vocabulary is a warning, so that a term can be removed from a vocabulary
while annotations still use it. Each problem names its line (`line <n>`): the
first 20 of a file, then one problem counting the rest. A file of annotations
is not checked while its task has errors.

Example, `annotations/scene-quality.jsonl`:

```
{"record":"scene-0001","sha256":"9f2c0e5d1b8a7f6e5d4c3b2a19087f6e5d4c3b2a19087f6e5d4c3b2a19087f6e","state":"accepted","value":"clean","by":"owner","at":"2026-11-13T10:02:11Z"}
{"record":"scene-0002","sha256":null,"state":"rejected","value":null,"note":"blurry","by":"owner","at":"2026-11-13T10:02:40Z"}
{"record":"scene-0003","sha256":null,"state":"draft","value":"noisy","by":"agent:helper","at":"2026-11-13T10:05:02Z"}
```

#### Sidecars

A `mask`, `depth` or `points` value naming a `file` names a **sidecar** in
`annotations/<name>/`, beside the task: a file named by the first 16
hexadecimal characters of its SHA-256 and `.png` or `.npy` (so a name never
changes meaning and a file is never rewritten). The directory holds such
files only. A mask PNG is 8- or 16-bit greyscale, not interlaced, of the
image's size; an `.npy` is a C-order array of floats or whole numbers, never
pickled. The check reports a directory with no task, and a line naming a
sidecar that is not there, as errors, and a sidecar no line names as a
warning; Save removes those of a task it writes. Each is at most 64 MiB.

### `sweep`

A sweep searches the settings of one recipe on this machine, trial after
trial (docs/plans/training-and-curation/spec-t7.md). Each trial is a recipe
Tuldok writes, derived from the varied one; a sweep is built by asking for a
build of it alone, and one approval covers its whole budget.

| Field | Required | Rule |
| --- | --- | --- |
| `recipe` | yes | reference to `recipes/`: the recipe whose `run.settings` it varies. That recipe has `run.command` and its settings written in it (not `settings_file`) |
| `parameters` | yes | 1 to 16 objects: `path`, a dotted path into `run.settings` (a part of digits indexes a list; every part but the last exists in the recipe as an object or a list), and either `values` (1 to 64 distinct numbers, texts, booleans or null) or a range `low` < `high` with `scale` (`linear`, the default, or `log`, then `low` > 0), `integer` (whole numbers) and `count` (2 to 64 points, for a grid). Each path once |
| `strategy` | yes | Use `grid` with a `count` for each range and at most 100,000 points, `random` with a `seed`, or `halving` with `seed`, `metric`, `better`, `min` and optional `unit`, `factor`, `observation`. |
| `objectives` | yes | one or two objects with distinct `metric` (a series the trials log in `training/metrics.jsonl`, or `time` or `step`, the last logged), `better` (`lower` or `higher`), `take` (`last`, the default, or `best`) and an optional `title` |
| `budget` | yes | `trials` (1 to 1,000), optional `minutes` (above 0, at most 10,080) and `concurrency` (only 1: trials run one after another) |

A grid with more points than `budget.trials` is a warning: the first in order
are run. The edge from a sweep to its recipe has the role `varies`, and a
trial's edge to its sweep the role `sweep`; like `derived`, building never
follows them.

**A trial** is `recipes/<sweep name>-<NNN>` (then `-2`, `-3`, … when that name
holds something else; a trial is never overwritten), with the recipe's `run`
and its values set in `run.settings`, `derived_from` the recipe, `change`
`sweep-trial`, the label `short` `T<n>` and the `sweep` field. It is kept as
an unsaved edit and saved like any other. A trial of the same sweep with the
same text that is built already is reused, not run again.

**Early stopping with successive halving.** Randomly drawn trials
reach comparison points (rungs) at `min × factor^k`, starting at
`k = 0` for up to 32 rungs. The factor ranges from 2 to 8 and
defaults to 3. Use `unit: "step"` (default) for whole training steps
or `unit: "time"` for elapsed seconds from the log.

- Omit `observation` or choose `"latest"` to keep the original rule.
  Use the latest finite score at or before the first log line reaching
  or crossing each threshold. A single score can count at several
  rungs. With sparse logging, trials may have measured that score at
  different steps. A rung with no score contributes nothing.
- Choose `"exact"` for step-based validation. Log the metric at
  the scheduled step before advancing. The first finite value at that
  step counts, including on a separate validation line. Passing the
  step or ending there without a finite score skips the comparison.
  Later lines cannot reopen it. Log steps in order. Time-based sweeps
  require `"latest"`. Older versions reject the new field, so omit
  it for projects that must remain readable there.

Each score joins the earlier scores for that rung in this sweep run.
With `n` scores including this one, continue until `n` reaches the
factor. Then request cancellation when at least `ceil(n / factor)`
scores are strictly better. Ties at the cutoff continue. This is a
sequential search and trial order matters. Use validation metrics
here, reserve final evaluation for later and compare scientific
claims at matched budgets. A pruned fit has done less work.

Reusing a completed trial consumes one trial slot and launches no
trainer. Its log contributes under the new run's approved rule, up
to and including the first decision to stop. The prior product,
its original run and earlier sweep history stay intact. Previously
saved runs with no recorded comparisons for reused fits stay that way.

**Check the cutoff against completed trials.** In Sweeps or
`tu sweep project NAME --run RUN_ID`, look beside the best completed
score. A warning identifies a top completed trial that fell outside
a recorded cutoff. For example, on [fresh plume validation scenes](../plans/single-computer-ai-research/g13-cutoff-review.md)
an early cutoff rejected the eventual winner in three of four
replays with the winner second. With the winner first, none of the
four winners faced a cutoff. Check how many competed before drawing
conclusions from zero rejections.

A completed trial can have a recorded rejection when its scores
are replayed under a new rule or when it finishes before cancellation.
Use the recorded objective and order. A shorter first rung can be
a poor guide to the final ranking. Keep test scores out of the
search and validate proposed policies on separate data.

Example, `sweeps/lr-width.json`:

```json
{
  "format": "tuldok_definition_v1",
  "kind": "sweep",
  "title": "Learning rate and width",
  "recipe": "recipes/pilot-dense-k1",
  "parameters": [
    {"path": "training.learning_rate", "low": 0.0001, "high": 0.01, "scale": "log"},
    {"path": "model.width", "values": [16, 32, 64]}
  ],
  "strategy": {"kind": "halving", "seed": 7, "metric": "val/loss", "better": "lower", "min": 200, "factor": 3, "observation": "exact"},
  "objectives": [{"metric": "val/loss", "take": "best", "better": "lower"}, {"metric": "time", "better": "lower"}],
  "budget": {"trials": 24, "minutes": 120}
}
```

## Results files

`results/<name>.csv` is the summary of benchmark `benchmarks/<name>.json`, which
must exist. One row summarises the values of one metric for one subject, either
over all cases or over one group of them.

- UTF-8, `\n` line ends (a `\r` is an error), CSV quoting as in RFC 4180, no
  empty lines. The file should end with a line end; a missing one is a warning.
- The header starts with
  `subject,metric,group,count,unavailable,mean,median,p10,p90,min,max,commit,produced`
  and may end with one additional column, `producer`. Every row has the
  same number of cells as the header.

| Column | Rule |
| --- | --- |
| `subject` | a subject name of the benchmark |
| `metric` | a metric id of the benchmark |
| `group` | empty for all cases, or `key=value` pairs joined by `;`, keys distinct, sorted, and each in the benchmark's `summary.group_by`; a value may not contain `;`, `=` or a line break |
| `count` | integer ≥ 0, digits only |
| `unavailable` | integer ≥ 0, digits only |
| `mean`, `median`, `p10`, `p90`, `min`, `max` | a decimal number matching `-?[0-9]+(\.[0-9]+)?([eE][-+]?[0-9]+)?`, or empty. All six are empty when `count` is 0. When `count` is above 0, each statistic in the benchmark's `summary.statistics` (all six by default) is filled; the others may be empty |
| `commit` | 40 lowercase hexadecimal characters (the Git commit of the code that measured), or empty |
| `produced` | a real date `YYYY-MM-DD` or time `YYYY-MM-DDTHH:MM:SSZ` |
| `producer` | original recipe reference or `-` for a control, optionally followed by `@v1:` and a SHA-256 digest in lowercase hex. Empty means unknown. All rows for a subject agree |

Tuldok saves the producer from each managed run's actual inputs. The
digest covers the measured subject, its recipe and argument, the run
definition, cases, metric identities, units and summary settings. It
ignores sibling subjects, display titles, metric ranking direction,
estimates and assessment policy. The same execution projection determines
whether a local run is current. Recipients withhold incompatible scores
from charts, recipe details, comparisons and assessments.
Managed measurements append a second digest after a colon. This digest
binds the saved dependency captures for the benchmark and the specific
products it used, including upstream execution settings, scripts, models,
environments, imported bytes and frozen annotations. It excludes local
paths to products and local run identifiers. A recipient checks those
inputs in the proposed snapshot before attributing results. Missing
snapshots and private sources that require local approval withhold that
attribution. Opening a chart never authorizes reading an external source.

A manually declared first digest identifies a benchmark subject. The
producer alone cannot certify that the recipe was reproduced. A managed
comparison checks the input digest against a verified run as well as
checking case coverage, counts and numerical tolerances.
On upgrade, linked local measurements with an intact observation hash
can recover both digests from the original run definitions, input links,
dependency captures and product records. Tuldok checks these against
the selected chain during planning and publication. Missing or
inconsistent evidence requires review and a rebuild of the affected
subjects and any stale inputs. Existing observations and products stay
in the run history. Opening a project starts no jobs.
Each consumer checks its own input references, selected outputs and run
identifiers. A freeze checks its task list, expected annotation filenames,
blob identifiers and SHA-256 records. For a managed freeze the task file
at the run's original commit must have the recorded Git blob ID and
SHA-256. A recorded absence must agree with that commit too. Tuldok
verifies the bytes against the Git object ID and can reuse their computed
digest while the object is available. A digest supplied by a run cannot
populate this cache. The same check applies when restoring a measurement
on upgrade. An inaccessible original or a mismatch requires recovery,
even if the recorded identifiers agree with today's file. Recovery starts
at the freeze and continues through its dependents.

Existing 13-column files and earlier files with a plain recipe or `-`
require no conversion. A summary without a digest remains readable as
history under its original subject name.
Charts, SVGs and reports flag missing evidence and omit the recipe link.
The map, recipe details and statistical comparisons require an identified
producer. When checking a managed reproduction against a historical
publication, the benchmark at each row's cited Git revision must establish
the original subject and execution settings. Tuldok reads the cited project
and traverses only the inputs of that subject. It captures the declared
sources from the original Git archive, including substitutions, links and
code selection. The resulting input digest must match the new managed run.

If subject identity is established but the original inputs are different
or cannot be checked, the assessment shows numerical comparisons and reports
reproduction as unavailable. A historical citation alone cannot establish
private endpoint settings or authorize reading external data. An unknown
subject or changed producer precludes a comparison. Reproduction requires
both input agreement and matching statistics. Historical dependencies
must pass the same execution checks as current definitions. When a
cited step lacks a required setting, assessment identifies the file
and field. A matching subject digest without the measured input digest
can support a numerical comparison alone.

Rows are unique on (`subject`, `metric`, `group`) and sorted by those three
compared as plain strings, so `cells_per_metre=16` comes before
`cells_per_metre=8`.

**Statistics.** For one subject, metric and group, take the measured values in
ascending order, v₀ … vₙ₋₁. `count` is n; `unavailable` is how many values could
not be measured. `mean` is the arithmetic mean, `min` is v₀ and `max` is vₙ₋₁.
`median`, `p10` and `p90` are the value at position p × (n − 1) for p = 0.5, 0.1
and 0.9, interpolating linearly between the two closest values when the position
is not whole. For 0.12, 0.15, 0.2, 0.31, `p10` is at position 0.3:
0.12 + 0.3 × (0.15 − 0.12) = 0.129. Numbers are written as Python's
`repr(float)` writes them. `tuldok_project.results.summarise` computes them.

Example, `results/dense-development-240.csv`:

```csv
subject,metric,group,count,unavailable,mean,median,p10,p90,min,max,commit,produced
persistence,time_per_output_ms,,0,8,,,,,,,,2026-11-09
persistence,velocity_error_final,cells_per_metre=8,4,0,0.9875,0.975,0.915,1.07,0.9,1.1,,2026-11-09
pilot-dense-k1,time_per_output_ms,,8,0,43.825,43.8,40.76,46.99,40.2,47.9,4f1c0e9a7b2d3c5e6f708192a3b4c5d6e7f80912,2026-11-09T14:30:00Z
pilot-dense-k1,velocity_error_final,cells_per_metre=16,4,0,0.2625,0.235,0.192,0.355,0.18,0.4,4f1c0e9a7b2d3c5e6f708192a3b4c5d6e7f80912,2026-11-09T14:30:00Z
pilot-dense-k1,velocity_error_final,cells_per_metre=8,4,0,0.195,0.175,0.129,0.277,0.12,0.31,4f1c0e9a7b2d3c5e6f708192a3b4c5d6e7f80912,2026-11-09T14:30:00Z
```

## Rules across files

1. Every reference names an existing definition in a directory its field accepts.
2. Every `{"from", "output"}` input names an output that the definition it comes
   from declares in `run.outputs`.
3. Definitions may not use each other in a cycle. A definition uses another
   through these fields:

   | Field | Role of the use |
   | --- | --- |
   | an entry of `run.inputs` | `input:<key>` |
   | `run.environment` | `environment` |
   | a recipe's `model` | `model` |
   | a benchmark subject's `recipe` | `subject:<subject name>` |
   | a benchmark's `cases.dataset` | `cases` |
   | a chart's `benchmark` | `benchmark` |
   | an annotation task's `dataset` | `dataset` |

   Two more fields of a recipe are edges with a role, shown in a definition's
   uses and used-by, but are not uses in this sense: they may run both ways,
   carry no state, and the plan and the build order do not follow them.

   | Field | Role of the edge |
   | --- | --- |
   | a recipe's `derived_from` | `derived` |
   | a recipe's `compared_with[].recipe` | `compared` |

4. A chart's `metric`, `metric_x`, `subjects` and `group` exist in its benchmark.
5. Code paths exist under the code root (see the `run` block).
6. Every results file has its benchmark and follows the rules above. Every
   file of annotations has its task and follows the rules of its task.
7. A recipe's `group` is a group of `tuldok.json`; a group's `parent` is another
   group and no group is its own ancestor; a recipe is never derived from or
   compared with itself; following `derived_from` never comes back to where it
   started; `map.chart` is a chart of the form `progression`.
8. Data generations do not mix unless a recipe or benchmark says so; see
   [Data generations](#data-generations).

### Data generations

A **data generation** names the source a project's data comes from: the
solver, simulator, sensor or corpus release that made it (`rheon-reference-v1`,
`rheon-v2`). It keeps data of one generation for the models of that generation,
and says so when they cross. The label is opt-in: a folder that writes none
checks as before, and nothing without a generation is reported.

- A dataset or step may declare `generation`. One that declares none takes the
  generation of its **data inputs**: the entries of `run.inputs` that name a
  dataset or a step, whatever made it (`freeze`, `select`, `embed`, `annotate`,
  `import` with dataset inputs, or the project's own command). Inputs without a
  generation do not decide it; a dataset or step none of whose inputs has one has
  none.
- **Warning:** a dataset, step, recipe or benchmark that has a generation
  (declared, inherited or `mixed`) and takes a data input that has none ("takes
  unlabelled data <reference>; label it with the generation it comes from"). An
  input without a generation because its own inputs disagree is not named (it
  has its error). A project that labels nothing gets no such warning.
- **Error:** a dataset or step whose data inputs have more than one generation
  (the message names each input and its generation), and one whose declared
  generation differs from an input's. Data has no escape: declaring one does
  not settle inputs that disagree.
- A recipe's generation is computed: that of its data inputs. **Error:** a
  recipe whose data inputs have more than one generation ("mixes data
  generations"), unless it declares `"generations": "mixed"`, a deliberate
  cross-generation experiment, which is then a **warning**; its generation is
  then `mixed`. A recipe input (a model to start from) is not data: a recipe
  derived from, or fine-tuned from, a model of another generation is fine, and
  the Map shows it.
- A benchmark's generation is its declared `generation`, else that of its cases'
  data (`cases.dataset` and the data inputs of its run). Its cases' data is
  checked against the declaration as a dataset's inputs are (**error**).
  **Warning:** its subjects' recipes have more than one generation (`mixed`
  counts as one), unless it declares `"generations": "mixed"`.
- The reads of the database copy add `generation` where there is one: to a
  model of `map`, to a dataset, step, recipe or benchmark of `definition`, and
  to its row of `definitions`.

## Checking a folder

From the Tuldok repository:

```sh
.venv/bin/python -m tuldok_project check FOLDER [--no-code] [--json]
```

`FOLDER` is the directory that holds `tuldok.json`. `--no-code` skips looking
into the code root: the code root and code paths are not required to exist, but
paths are still checked for normal form. `--json` prints one JSON object instead
of text.

The exit status is 0 when there are no errors (warnings allowed), 1 when there is
at least one error, and 2 for a usage error such as an unknown option.

Every problem is reported; the check does not stop at the first. A problem has a
severity (`error` or `warning`), the file's path relative to the project folder,
a JSON pointer to the field (empty for a problem with the whole file; `line <n>`
in a results file or a file of annotations), and one sentence. Text output prints one line per problem,
with the parts separated by two spaces and `-` for an empty pointer, sorted by
path and pointer, then a count:

```
error  recipes/pilot-dense-k1.json  /run/inputs/training  datasets/sinusoidal-v2 does not exist; add datasets/sinusoidal-v2.json or fix the reference.
warning  results/dense-development-240.csv  -  The results file does not end with a line end.
1 error, 1 warning in /home/me/lab/projects/surrogate-lab
```

With `--json` the object is `{"folder", "ok", "errors", "warnings", "problems"}`,
each problem being `{"severity", "path", "pointer", "message"}`.

These are warnings; every other problem is an error:

- a code path that does not exist, in a definition with `earlier_work`;
- a results file without a final line end;
- a results file that is not checked because its benchmark has errors;
- in a file of annotations: a term that is not in the task's vocabulary (one
  warning per term, saying how many annotations use it and on which lines), a
  blank line, a line not written in the exact form below, a missing final line
  end, and a file with no lines;
- a file of annotations that is not checked because its task has errors.

One mistake is reported once. A reference into the wrong directory is reported by
the field's own rule and not again as a missing definition, and a chart is not
compared with a benchmark that has errors of its own.

## Working with the database copy

Tuldok keeps a working copy of a project folder in Postgres: the exact text of
every definition, the uses between them, and edits that are not yet written back
to the folder. Each project has its own schema, `project_<id>`, named after the
`id` in `tuldok.json`. These commands work on that copy:

```sh
.venv/bin/python -m tuldok_project COMMAND FOLDER [options]
```

| Command | Does |
| --- | --- |
| `open` | Imports the folder into the database, or attaches to the copy when no definition file changed. Prints the number of definitions of each kind and in each state, and how long opening took. |
| `list [--kind K]` | Prints each definition's reference, state and title, one per line. `--kind` keeps one kind. |
| `show REFERENCE` | Prints a definition's reference, title, kind and state, what it uses and what uses it (each with its role), then the definition's text. |
| `graph [--order]` | Prints every definition with its kind and state, then every use as `from  role  to`. `--order` instead prints the build order: each definition after everything it uses, with its state. |
| `status` | Lists definitions edited or removed in the database and not yet saved, and definition files added, changed or missing on disk since the last import; and per annotation task, how many records have unsaved annotations, and the annotation files changed on disk. |
| `set REFERENCE FILE` | Replaces or adds the definition at `REFERENCE` with the text of `FILE`, in the database only. The text is checked on its own and against the rest of the project; an edit with any error is refused and changes nothing. |
| `remove REFERENCE` | Removes the definition in the database only. It is refused while another definition uses it, or while it is the chart `tuldok.json` names in `map.chart`. |
| `revert REFERENCE` | Undoes the unsaved edit or the removal of a definition, in the database only: the file in the folder takes its place again. A definition the folder has no file for is dropped instead (refused while another definition uses it). A file that no longer checks is refused, and a definition with neither an unsaved edit nor a removal has nothing to revert (exit status 1). |
| `branch RECIPE --title TITLE [--name NAME] [--change KIND] [--description TEXT] [--keep]` | Prints a new recipe branched from `RECIPE` (a bare name or `recipes/<name>`), as the operation `draft_branch` writes it: its reference, its problems in the form `check` prints them, and its text. Nothing is stored, unless `--keep` is given and the text has no error: then it is kept as an unsaved edit, as `set` keeps one. With `--keep` and an error, exit status 1. Here `--keep` keeps the branch; `branch` takes no `--keep` or `--discard` for a conflict. |
| `map` | Prints the project's map: per group in order, its title, how many models (recipes) it has and how many of each kind of change, then the models in no group and the totals, then how many lines (`derived_from`, and recipes used as inputs by recipes) and comparisons there are, and the track. Reads the database only, never a results file, values file or note. |
| `save` | Writes every unsaved definition to its file and deletes the files of removed ones, and writes the annotation file of each task with unsaved annotations. It writes nothing when one of those files changed on disk since it was imported, and names them. |
| `forget` | Drops the project's copy from the database, including unsaved edits. The folder is not touched. |

`note FOLDER PATH` prints one file under the folder's `notes/` directory,
`PATH` being relative to `notes/` (for example `fits/early-fit.md`). Like
`check`, it needs no database: it reads the folder on disk, refusing a path
not in normal form, a link anywhere on the way, a file that is not regular,
larger than 1 MiB or not UTF-8 (exit status 1).

Every command except `forget` opens the project first, which imports anything
that changed on disk, so `list`, `show`, `graph` and `status` always describe the
folder as it is now plus the unsaved edits. Opening runs the same check as
`check`; a folder with errors is not imported and the database is left as it was.

A state is worked out from the definitions, never stored in a file:

| State | When |
| --- | --- |
| `cannot-rebuild` | its `earlier_work.rebuild` is `no`, or something it uses through an input, directly or further up, is `cannot-rebuild` |
| `needs-work` | not `cannot-rebuild`, and its `earlier_work.rebuild` is `needs-work` or something it uses through an input is `needs-work` |
| `not-built` | any other dataset, recipe, benchmark or step |
| `running`, `built`, `out-of-date`, `failed` | a dataset, recipe, benchmark or step, by what was built on this machine (see [Build states](#build-states)) |
| `not-set-up`, `ready`, `failing` | an environment, by what this machine records for it (see [Environments](#environments)) |
| `none` | a model or a chart |

Options:

| Option | Commands | Meaning |
| --- | --- | --- |
| `--database-url URL` | all but `check` and `note` | The Postgres database. Without it, the `TULDOK_DATABASE_URL` environment variable is used; with neither, the command stops with exit status 2. |
| `--json` | `open`, `list`, `show`, `graph`, `map`, `status`, `revert`, `branch`, `save`, `results`, `values`, `import-values`, `chart`, `plan`, `environments`, `connect`, `check-environment`, `set-up`, `runs`, `run`, `progress`, `cancel`, `stop`, `products`, `estimate` | Print one JSON document with the same content as the text. |
| `--rebind` | all that open | The copy is bound to the folder it was first opened from. Opening the same project from another path is refused unless `--rebind` is given, which binds the copy to the new path. |
| `--keep` | all that open but `branch` | Where a file changed on disk and the same definition has unsaved edits, keep the edits; the changed file becomes the version that `save` replaces. |
| `--discard` | all that open but `branch` | Where a file changed on disk and the same definition has unsaved edits, drop the edits and take the file. |

Without `--keep` or `--discard`, such a conflict is refused and names the
definitions concerned.

An open project holds a lock in the database, so one command at a time works on
a project. Each command releases the lock before it exits. A command started
while the project is open elsewhere is refused.

The exit status is 0 when the command did its work, 1 when it was refused (the
folder has errors, an edit is not valid, a definition is in use or missing, a
conflict, a file changed on disk, the project is open elsewhere) or the database
failed, and 2 for a usage error, including a missing database setting or a `set`
file that cannot be read. A refusal is printed on standard error as one sentence,
followed by any problems in the same form `check` prints them:

```
datasets/waves cannot be set; see the problems.
error  datasets/waves.json  /title  Add the required field 'title'.
```

## Results in the database

When a project is opened, every results file is imported into the database copy
as summary rows, one row per line of the file. Each summary row has an origin:

| Origin | Where the row comes from |
| --- | --- |
| `file` | the line of `results/<benchmark>.csv` |
| `values` | computed from per-case values imported on this machine (see [Values files](#values-files)), with the statistics of [Results files](#results-files) |

For one benchmark and subject, when the database holds per-case values, all of
that subject's summary rows are computed from them and have origin `values`;
otherwise they come from the results file. The computed rows are one row with an
empty group over all of the subject's values of a metric, and one row for each
single group key and value (`cells_per_metre=8`) over the values that carry it.
There are no rows for combinations of keys.

Opening notices a results file that is new, changed or gone, the same way it
notices a changed definition file, and replaces that benchmark's `file` rows
with the file's lines, except for subjects that have values here.

`save` preserves [assessed summaries](#tolerances-and-objectives) unless
explicitly selected for publication. For other benchmarks it writes
`results/<benchmark>.csv` from the summary rows of each benchmark
whose rows differ from the file, and removes the file of a benchmark that has no
rows left. Like definitions, it writes nothing when a results file changed on
disk since it was imported. `status` lists `results unsaved` (benchmarks whose
rows differ from their file) and `results changed on disk`. Removing a benchmark
removes its summary rows and values; removing a subject from a benchmark removes
that subject's rows. Prior runs remain in history. Saving checks the final
CSV whenever either the benchmark or the CSV changes, including when
an edit makes another statistic mandatory and the CSV bytes stay identical. If retaining a published
or stale summary would leave a CSV incompatible with an edited benchmark,
save refuses before writing either file. Rebuild the remaining subjects
or branch the benchmark before saving.

Charts and the report read only these rows. A copy of the folder with its
`results/` files draws every chart; no run directory or values file is needed.

## Annotations in the database

Annotations are edited in the database copy and written to the folder by
`save`, as definitions are. The copy holds one row per task and record: the
line's fields as they now are, the line as it is in `annotations/<name>.jsonl`
(or nothing, for an annotation made here and not yet saved), and whether the
row is unsaved. An annotation removed here and not yet saved keeps its row,
with no fields, until `save`.

**Opening** notices an annotation file that is new, changed or gone. Its size
and time are compared with those recorded at the last import or save, and
only a file whose size or time differs is read and its SHA-256 compared; a
file with the same content and a new time is not imported again. A changed
file is read line by line: each record whose line changed takes the file's
line. Where the record also has an unsaved annotation here, the project does
not open: the refusal is `conflict` and names `annotations/<name>.jsonl`, and
opening again with `--keep` (or `resolve_conflict` `keep`) keeps the
annotations here, the file's lines becoming the saved ones, while `--discard`
takes the file's lines. An annotation file that is gone forgets the saved
lines; an annotation with an unsaved change here stays, unsaved. A task
removed from the folder while it has unsaved annotations here is a
conflict too; it can only be discarded. A line holding the character U+0000
cannot be kept in the database and refuses the open `invalid`.

**`save`** writes, whole, the file of each task that has an unsaved row, from
all its annotations in the exact form of [The annotations file](#the-annotations-file)
(by a temporary file and a rename), and deletes it when the task has no
annotation left; it also deletes the file of a removed task. It writes nothing
when such a file changed on disk since it was imported, and names it
(`changed-on-disk`). After a save no annotation is unsaved, and each row's
saved line is the line written.

**`status`** gains `annotations_unsaved`, a list of `{task, records}` (the
task's reference and how many of its records have an unsaved change), and
`annotations_changed`, the paths of the annotation files added, changed or
removed on disk since the last import or save, by size and time. Neither reads
nor writes an annotation file.

A task with annotations cannot be removed (`in-use`, saying how many); remove
or revert its annotations first.

**The hash of a record's content** ties an annotation to what it describes:
SHA-256 of the record's file, of an archive member's bytes once decompressed,
or of the UTF-8 of an inline `text`. A record list may give it as `sha256`.
Otherwise Tuldok computes it when the record is first annotated, or first
looked at for an annotation, and keeps it for that run and record; a run's
product never changes, so it is computed once. A record over 1 GiB is not
hashed: its annotations carry null and are tied by id alone.

**Stale.** An annotation is stale when its dataset's current product has no
record of its id, or has one whose hash differs from the annotation's (an
annotation or a record without a hash is never stale by content). It is
worked out when asked, never stored, and only the records that have
annotations are hashed to find it. When the dataset has no product, nothing
is stale (`stale` is null). Stale annotations are kept, counted and shown;
Tuldok never drops one.

**Invalid.** An annotation is invalid when its value is not one the task as it
now is allows (its `task` or `vocabulary` changed since it was made). Each row
remembers the task it was last checked against, so counting reads no value
until the task changes.

## Values files

A benchmark run writes one values file per benchmark and subject: the measured
value of every case and metric. Values files are not part of the project folder;
they stay on the machine that ran the benchmark, and `import-values` brings them
into the database copy. Format `tuldok_results_v1`, strict JSON as in
[JSON rules](#json-rules), at most 64 MiB:

| Field | Rule |
| --- | --- |
| `format` | exactly `tuldok_results_v1` |
| `benchmark` | the name of a benchmark of the project |
| `subject` | one of that benchmark's subject names |
| `producer` | optional producer token as defined for the summary CSV. Missing or unqualified tokens carry historical measurements. A declaration alone does not establish a managed run |
| `commit` | 40 lowercase hexadecimal characters, or empty |
| `produced` | a date `YYYY-MM-DD` or a time `YYYY-MM-DDTHH:MM:SSZ` |
| `values` | a list of at least one value |

Each value:

| Field | Required | Rule |
| --- | --- | --- |
| `case` | yes | 1 to 200 characters |
| `metric` | yes | a metric id of the benchmark |
| `value` | yes | a finite number, or `null` for a value that was not measured |
| `reason` | when `value` is `null`; otherwise not allowed | 1 to 400 characters: why there is no value |
| `group` | no | an object whose keys are in the benchmark's `summary.group_by`; each value a string, number or boolean, without `;`, `=` or a line break |

Group values are stored as text: strings as written, `true` and `false`, and
numbers as Python's `repr` writes them (`8` stays `8`, `8.0` stays `8.0`).
(`case`, `metric`, `group`) is unique within a file. Unknown fields are refused.

Example, `rollout-stepper-k1.json`:

```json
{
  "format": "tuldok_results_v1",
  "benchmark": "rollout",
  "subject": "stepper-k1",
  "commit": "0123456789abcdef0123456789abcdef01234567",
  "produced": "2026-11-10",
  "values": [
    {"case": "scene-01", "metric": "rmse", "value": 0.25, "group": {"horizon": 1}},
    {"case": "scene-01", "metric": "rmse", "value": 1.0, "group": {"horizon": 8}},
    {"case": "scene-01", "metric": "seconds", "value": 1.0},
    {"case": "scene-02", "metric": "rmse", "value": 0.5, "group": {"horizon": 1}},
    {"case": "scene-02", "metric": "rmse", "value": null, "reason": "diverged before step 8", "group": {"horizon": 8}},
    {"case": "scene-02", "metric": "seconds", "value": 1.5}
  ]
}
```

## Reading results

| Command | Does |
| --- | --- |
| `results [BENCHMARK] [--subject S] [--metric M] [--group G]` | Without a benchmark, one line per benchmark: subjects with results, subjects with values on this machine, summary rows by origin, and whether the rows differ from the results file. With a benchmark, its summary rows; `--group` keeps the rows of one group key, and `--group ''` the rows over all cases. |
| `values BENCHMARK --subject S [--metric M] [--limit N]` | The per-case values held on this machine for one subject, at most `N` (default 200), or a sentence saying there are none. |
| `import-values FILE...` | Imports values files. Every file is checked first; if any has a problem, the problems are printed and nothing is imported. Each file replaces its subject's values and summary rows in one step. |

`BENCHMARK` is a benchmark's name (`rollout`) or its reference
(`benchmarks/rollout`). Anything else is a usage error. Example, with the values
file above:

```
$ .venv/bin/python -m tuldok_project import-values FOLDER rollout-stepper-k1.json
imported  benchmarks/rollout  stepper-k1  6 values  4 summary rows
$ .venv/bin/python -m tuldok_project results FOLDER benchmarks/rollout --subject stepper-k1
subject     metric   group      count  unavailable  mean    median  p10    p90    min   max  produced    origin
stepper-k1  rmse     -          3      1            0.5833  0.5     0.3    0.9    0.25  1    2026-11-10  values
stepper-k1  rmse     horizon=1  2      0            0.375   0.375   0.275  0.475  0.25  0.5  2026-11-10  values
stepper-k1  rmse     horizon=8  1      1            1       1       1      1      1     1    2026-11-10  values
stepper-k1  seconds  -          2      0            1.25    1.25    1.05   1.45   1     1.5  2026-11-10  values
$ .venv/bin/python -m tuldok_project values FOLDER rollout --subject stepper-k1 --metric rmse
case      metric  group      value
scene-01  rmse    horizon=1  0.25
scene-01  rmse    horizon=8  1.0
scene-02  rmse    horizon=1  0.5
scene-02  rmse    horizon=8  none (diverged before step 8)
```

A refused import prints each problem on standard error in the form `check`
uses and exits with status 1:

```
error  bad.json  /values/0/reason  A null value needs a reason of 1 to 400 characters.
Nothing was imported: 1 problem in the values files.
```

### Choose the unit before requesting intervals

For a served project, use `project.intervals` (MCP `project_intervals`).
Version 2 accepts the original benchmark-only request and labels the
case rows. It also accepts a paired comparison of two groups of current
subjects. The same operation works through `Project.call("intervals", ...)`.

| Research question | Unit | What varies |
| --- | --- | --- |
| How much do these local measurements vary for each subject? | `case-row` or omit | Numeric case and group rows within each subject |
| Does the change improve performance across training seeds on these cases? | `fit` | Matched training seed pairs on one fixed panel |
| Do two evaluation arguments differ when applied to the same weights? | `within-fit` | Independent fits with both arguments evaluated per fit |
| What if we also draw new independent cases? | `fit-case` | Seed pairs and whole cases |
| What if readings share a scene or source? | `fit-source` | Seed pairs and whole sources, with `group_by` required |

For example, the retained JEPA command study compared two training
strategies on the same 64 cases. This request gives each of the 12
paired seeds one vote.

```json
{
  "benchmark": "test",
  "metric": "sharp_response",
  "baseline_prefix": "rotated-",
  "candidate_prefix": "paired-",
  "unit": "fit",
  "interval_method": "paired-t"
}
```

The prefixes select all matching subjects. Pairing uses integer seeds
in recorded training settings. Subject names and ordering cannot
establish a pair. Check the metric direction before interpreting the
candidate minus baseline difference. The example gave −0.003316 for a
lower-is-better error. Its 95% interval from −0.007890 to +0.001258
includes zero. The sign remains uncertain.

Read `status`, `units`, `pair_count`, `case_counts`, `issues` and
`warnings` together. `estimated` supplies an interval, `descriptive`
retains only a point estimate and `incomplete` withholds both.
Independence is assumed. Check for shared training history and for
repeated readings of the same case or source. Missing subjects, damaged
products, overlapping prefixes and different seed sets can refuse the
request before estimation. Keep the original question when investigating
a refusal.

The default paired method is bootstrap. Use `paired-t` only for `fit`
or `within-fit` with its stated distributional assumptions. For
`fit-source`, give the grouping keys in order from outermost to
innermost, for example `"group_by": ["scene"]`. Omit grouping for
`fit-case`.

To inspect the runs, revisions, seed matches, missing examples and
training lineage, repeat the selection with `detail` set to `full`
and `expected_report_sha256` set to the summary's `report_sha256`.
The service verifies current products again. A different report causes
a stale refusal. The digest identifies the complete analysis, without
proving a hypothesis or freezing future work.

Version 1 serves only the original case query. If a server lacks paired
analysis, a local researcher with the project can use the equivalent
command below. Keep the recorded design and analysis unit unchanged.

```sh
tu uncertainty project sharp_response --pair-seeds test rotated- paired- \
    --unit fit --interval-method paired-t --json
```

### Interpreting case intervals

The Benchmarks and Compare tabs resample local numeric observations
within each subject and metric. Read these as exploratory intervals
conditional on the runs shown. A measurement key is the combination
of case ID and group. Null values are omitted. Check their reasons
with `tu values` before interpreting results. If a model diverges on
the hardest examples, the surviving cases can make it look better.

For each statistic, the 95% percentile interval uses 2,000 resamples
with replacement (seed 20261119). At least two values are required.
The tradeoff frontier compares neighbors separately on each axis.

| Shared measured keys | How the difference interval is calculated |
| --- | --- |
| Two or more | Draw the same keys on both sides from the intersection. Subtract the second statistic from the first within each draw. The tooltip shows omitted unmatched measurements when both counts are available. |
| One | Comparison unavailable. Earlier versions treated the two overlapping samples as independent. |
| Zero | Resample the two sets separately when both have at least two measurements. This assumes independent samples. |

A missing interval on either axis leaves separation unknown. A dashed
ring means both comparisons were available and at least one interval
included zero. Chart coordinates can use more observations than the
paired difference. For example, five measured cases on one side and
four on the other with two matching keys leave five observations outside
the paired calculation.

Use the study design to identify independent units. Several horizons of
one trajectory, repeated readings of one timing session and evaluations
of one fitted model can be correlated. Matching IDs alone cannot verify
pairing or independence. These intervals do not estimate variation
between fits from a single fit or correct for selecting winners across
multiple comparisons.

### Two or three training settings varied together

Does changing the teacher help only when the predictor also changes?
Use a benchmark with all four combinations of two settings for each
training seed. Compare the complete current products without running
any project commands.

```sh
tu factorial project test sharp_density \
    --factor teacher local frame --factor predictor local frame
```

```python
from tuldok_project import v1

result = v1.factorial('project', 'test', 'sharp_density',
                      [('teacher', 'local', 'frame'), ('predictor', 'local', 'frame')])
print(result['effects']['interaction'])
```

Each factor names a top-level recipe setting, its starting level and
its changed level. Use distinct lowercase identifiers other
than `seed`. Give each setting two distinct values of the same type.
The CLI reads plain labels or JSON strings, finite numbers or booleans.
Quote a numeric-looking string as `'"1"'`. Numeric tokens must match
the recorded spelling. Only the selected levels are reported.

Use 2–32 independent integer seeds for two factors or 2–16 for three.
Every subject needs its own
committed fit. All subjects must have the same remaining design,
including revision, recipe command, environment, inputs and evaluation
argument. Continued or shared training histories, missing combinations,
repeated cells, stale results, nulls and mismatched case or group keys
stop the analysis. A duplicate cell names both subjects. If their
other recorded designs differ, compare the remaining recipe settings,
inputs and execution evidence. For example, use separate benchmarks
for two sampling streams crossed with the same initialization seeds.
Keep one subject per seed and factor combination in each benchmark.
Declare the benchmark case count to detect cases
missing from all runs. Check group completeness against your study
design. Omitted readings common to every fit are invisible to pairing.
The combined limits are 64 MiB and 200,000 selected measurement rows.

In `--json` output (`tuldok_factorial_v1`), `cells` lists the means
in order of unchanged, first only, second only and both. Each entry in
`seeds` includes those four means and the corresponding run and fit
evidence in the same order. The first effect averages the first
setting's change over the second setting's two levels. The second
effect does the converse. The interaction subtracts `first_at_before`
from `first_at_after`. Positive means the first change increased the
metric more, or decreased it less, after the second change.

To check whether a third setting changes the interaction, include all
eight combinations per seed. For example, does changing the training
geometry affect the gap between objectives when the amount of material
is held fixed?

```sh
tu factorial project test sharp_change --factor objective direct jepa \
    --factor geometry wide narrow --factor amount wide narrow
```

The first four cells use the original amount. The last four repeat the
same order with the changed amount. The report gives 13 contrasts.

* `first`, `second` and `third` average each change over the other settings.
* `first_second_at_before` measures the change in the JEPA minus direct
  gap as geometry goes from wide to narrow at the original amount.
  `first_second_at_after` repeats this at the changed amount.
  `first_second` is their average. The `first_third` and `second_third`
  families use the same rule with the remaining setting held fixed.
* `interaction` subtracts `first_second_at_before` from
  `first_second_at_after`. Use this interval to assess a difference
  between the two effects. Comparing which intervals include zero
  does not test that difference.

Contrasts use individual matched readings. Average readings within
each case, then cases equally within each seed. Each seed contributes
one contrast to each estimate. The 95% paired t intervals assume
independent, roughly normal seed contrasts conditional on these cases.
They are pointwise, without multiple comparison adjustment. A constant
contrast has a mean and a null interval. Predeclare the primary test.
Verify that your trainer uses all settings as intended and preserves
the planned sample order and compute budget. A matched design cannot
verify these properties of arbitrary code.

### Repeated settings and evaluation groups within each seed

Did the same change help with both sample orders? When each seed
covers two sampling streams, keep the streams separate. A second
readout of a fitted model can also change the conclusion. Use
`--group-by` to show each readout separately on the same cases.

```sh
tu factorial project test sharp \
  --factor weights 227 233 --factor moments 227 233 --factor head 227 233 \
  --block stream 227 233 --group-by method
```

```python
report = v1.factorial(
    'project', 'test', 'sharp',
    [('weights', 227, 233), ('moments', 227, 233), ('head', 227, 233)],
    block=('stream', 227, 233), group_by='method')
for block in report['blocks']:
    for group in block['groups']:
        print(block['seed'], block['level'], group['label'], group['effects']['third'])
```

Here `third` measures the mean change from switching head donor
across all four weight and moment combinations. A negative change
improves a lower-is-better error. To ask about the head at the
starting weight and moment levels only, use `cells[4] - cells[0]`.
These questions can give different answers.

Either option selects a descriptive report. The text table shows
main effects and the interaction of all factors for each row. Python
and `--json` return `tuldok_factorial_blocks_v1` with no pooling or
intervals. The usual fit, panel and design checks still apply.

* `block` names one more binary setting distinct from the factors
  and seed. Use the same level syntax as a factor. Both levels must
  have all combinations for every seed. The limit of 128 total fits
  allows 2–16 seeds with two factors or 2–8 with three.
* `group_by` names one evaluation group field with 1–16 observed
  printable labels. Every reading needs a label. All labels must
  cover identical cases and remaining groups. A label absent from
  every fit cannot be detected. Check the returned labels against
  your protocol.
* Each `blocks` entry gives the seed, block level and fit evidence in
  cell order. The recorded fit cell includes the block as the highest
  bit. Within each entry, `groups` gives one row per observed label,
  its reading count per fit, cell means and effects in metric units.
  Each row starts cell numbering at zero with the first factor varying
  fastest. Evidence applies to every group in the same block.
  Without a block, `level` is null. Without a group field, `label`
  is null and readings are averaged within each case.

### Calibration sample sensitivity

Does the model ranking depend on which examples calibrated the
readout? Fit each sample on the training split, freeze its parameters
and record the family IDs with the weights. Evaluate every readout
on the same held-out cases. For instance, include `calibration` and
`future` in the benchmark's `summary.group_by`. Give each observation
a group like `{"calibration":"north","future":"turn"}`.

Choose the sample list in advance. Use one case ID per evaluation
family and one pair of benchmark runs per training seed. Replace
the placeholders with IDs or unambiguous prefixes.

```sh
tu sample-sensitivity project error --field calibration --samples north south \
    --pair A3 B3 --pair A7 B7 --pair A11 B11
```

Python accepts `v1.sample_sensitivity(directory, metric, pairs,
field="calibration", samples=["north", "south"])`. The report
(`tuldok_sample_sensitivity_v1`) is also available with `--json`.
The metric must declare which direction is better. Supply 2 to 64
distinct sample labels as strings of 1 to 128 printable characters
without surrounding whitespace. Use the stored text for numbers
and booleans. The benchmark must declare a case count.

For each case, Tuldok requires the same remaining reading labels across
all samples, runs and seeds. Unknown samples, missing counterparts and
nulls stop the comparison. The count check cannot detect substituted
cases or a reading absent everywhere. Check the original membership,
sample overlap and separation from test families yourself.

- `samples` lists the candidate minus baseline differences. Each
  `by_pair` follows the order of `comparison.pairs`. Average repeat
  readings within a case before weighting cases, samples and fit
  pairs equally. `ranking_reversal` means both models won at least
  once by unrounded means. Inspect effect sizes as well as signs.
- `comparison` is the [paired fit analysis](#paired-experimental-units)
  conditional on these fixed samples and cases. The 95% paired t
  interval uses one mean per training pair with the usual independence
  and normality assumptions. Shared training or insufficient evidence
  can leave descriptive results only. `--require-interval` then exits 3.
- `rms` describes variation of the paired differences in metric units.
  After removing the grand mean, measure the root mean square of the
  fit, sample and case means. Remove these effects before measuring
  the pair interactions. The remaining variation is the three-way
  interaction. The seven squared terms sum to the mean squared
  deviation across the complete grid. A large fit × sample term
  means the same sample affects some seed pairs more than others.
  These are descriptive quantities. They do not estimate variation
  on new panels or adjust for model selection.

### Paired experimental units

For current evaluations, select two groups by the beginnings of
their subject names. In the paired wave example, `wave-0-` selects
the baseline and `wave-1-` selects the candidate.

```bash
tu uncertainty project error --unit fit --pair-seeds held-out wave-0- wave-1-
```

```python
from tuldok_project import v1

pairs = v1.pair_seeds("held-out", "wave-0-", "wave-1-")
report = v1.uncertainty("project", "error", pairs, unit="fit")
```

Both prefixes are literal and must select nonempty, disjoint groups.
Only the selected subjects enter this comparison. Tuldok checks
that every selected evaluation is built and current. It matches the
integer `seed` from each recorded recipe, regardless of how you name
or order the subjects. Both groups must cover the same seeds exactly
once. A missing result, skipped subject or ambiguous seed stops the
comparison. Existing checks for shared fits, differing experiments
and incomplete observations still apply.

The selector resolves when you call `uncertainty`. Check the printed
subjects and seeds against the planned study. Save `--json` to keep
the resolved run IDs in numerical seed order. Use explicit pairs for
historical runs or to repeat that selection after new builds.

**Which seeds improved on both metrics?** Add `--tradeoff` to a paired
comparison to see two changes on each matched pair. For example, in
the plume study we compared density error and the error in front
strength inferred from one location.

```bash
tu uncertainty project sharp_density --unit fit --pair-seeds test latent- joint- \
    --tradeoff sharp_center --interval-method paired-t --require-interval
```

```python
pairs = v1.pair_seeds("test", "latent-", "joint-")
report = v1.uncertainty("project", "sharp_density", pairs, unit="fit",
                        tradeoff="sharp_center", interval_method="paired-t")
print(report["tradeoff"]["counts"])
```

Explicit `--pair` IDs work too. Both metrics must declare a better
direction and cover identical cases and reading labels in every run.
The reader checks both outcomes together under the same combined size
limits. A missing or null reading, repeated seed or inconsistent
design stops the comparison. Use separate single-metric reports to
inspect missing values. With `--unit fit`, compare separate fits.
With `--unit within-fit`, both evaluations in each pair must use the
same recorded fit. Check the arguments really use the intended weights.
Training history cannot overlap across pairs. Both options support
grouping. Matrix selection, secondary matrix outcomes and condition
changes remain separate.

**Is the gain large enough while protecting another outcome?**
Specify both margins before examining results. Here both metrics are
fractional errors. Require more than one percentage point of density
improvement and less than half a point of front degradation.

```bash
tu uncertainty project sharp_density --unit within-fit --pair-seeds test raw-jepa- joint-jepa- \
    --tradeoff sharp_front --interval-method paired-t --require-margins 0.010 0.005
```

In Python pass `margins=(0.010, 0.005)` to `v1.uncertainty` with the
same options. Each margin is finite, nonnegative and in that metric's
units. Tuldok uses each metric's better direction. The lower bound on
primary improvement must exceed the minimum and the upper bound on
secondary loss must be below the maximum. Equality fails. These are
endpoints of separate two-sided 95% paired t intervals across independent
seeds on a fixed panel. The method assumes normally distributed changes.
It makes no adjustment for choosing among multiple comparisons.

Read `tradeoff.margins.status` in JSON. The CLI returns success for
`met` and exits 3 for `not_met` or `unavailable` (either interval is
missing, for example with zero variance). Invalid inputs remain errors.
Exact direction counts can reflect tiny rounding differences. Use
meaningful margins when deciding whether a change matters.

The primary report retains its own status, interval and estimate.
The optional `tradeoff` object includes the other metric, its estimate,
interval and issues. Each entry in `rows` gives the seed and the two
candidate-minus-baseline changes as `primary` and `other` in their
own units. The `outcome` combines their directions in that order.
For instance, `better_worse` means the first improved and the second
regressed. An exact zero is `tied`. The `counts` object includes all
observed outcomes across all seeds. Check `truncated` for rows hidden
by `--limit`. The two sets of interval bounds apply individually.
Direction counts describe these fits. They cannot establish a joint
benefit. With `--require-interval`, either missing interval gives
exit status 3.

**How do I compare several treatments on the same benchmark?**
Write one JSON file with the prefixes to pair and outcomes to read.
For instance, save this as `comparisons.json` for the JEPA conservation
study. It asks four questions, two per treatment.

```json
{
  "benchmark": "test",
  "contrasts": [["raw-jepa-", "joint-jepa-"], ["raw-jepa-", "mass-jepa-"]],
  "outcomes": [["sharp_density", "sharp_front"], ["ordinary_density", "ordinary_front"]]
}
```

```bash
tu uncertainty project --comparisons comparisons.json --unit within-fit --interval-method paired-t
```

The first prefix selects the baseline. The second selects the candidate.
Each outcome has a primary metric and optionally a second metric to check
as a tradeoff. Use `--unit fit` for separate fits. Each contrast matches
its own complete recorded seed sets just like `--pair-seeds`. Selection
resolves on every call. Save the JSON result to keep the exact run IDs.
See the [full 42-comparison selection](../../examples/plume-jepa/conservation-comparisons.json)
and [measured costs](../plans/single-computer-ai-research/a19-comparison-sets.md).

```python
import json
from pathlib import Path
from tuldok_project import v1

design = json.loads(Path("comparisons.json").read_text())
result = v1.uncertainty("project", comparisons=design, unit="within-fit",
                        interval_method="paired-t")
for report in result["reports"]:
    pair = report["pairs"][0]
    first = result["evidence"][pair["baseline_index"]]
    print(first["subject"], report["benchmark"]["metric"]["id"], report["estimate"])
```

The local CLI accepts a regular file or `-` for standard input.
Use `--json` for compact `tuldok_uncertainty_set_v1`. The response
contains the selection, a warning, an evidence array and reports in
contrast order with outcomes in file order for each contrast. To recover
one ordinary report, set its `format` to the top-level `report_format`.
In each pair, replace `baseline_index` and `candidate_index` with
`baseline` and `candidate` holding the respective evidence objects at
those zero-based indices. Keep the remaining fields including coverage,
warnings and missing examples. Indices are local to this response.

The complete selection allows up to 64 reports, eight distinct metrics,
128 current subjects, 200,000 selected measurement rows and 64 MiB of
result files. Each evaluation counts once toward the input limits.
All evaluations must have the same benchmark revision, evaluator,
environment and data. An invalid selection or damaged product stops the
whole read. For missing observations the ordinary single-outcome and
tradeoff rules still apply. Use separate calls for historical runs,
matrix designs, changes or additive components.

`--require-interval` and `--require-margins` apply across all reports.
Any miss gives exit 3 after printing the results. Margins require two
metrics in **every** outcome, paired t intervals and common thresholds
that make sense for each metric's units. Comparison intervals are
pointwise. Overlapping reports reuse evidence. Only the sharp raw versus
joint JEPA comparison had predeclared thresholds in the original study.

**What contributed to the change in a total?** Record each additive
part as another benchmark metric with the same units, cases and group
labels. For example, a spatial error can be divided among a uniform
offset, a contrast error and the remaining pattern. With two readouts
of each frozen fit, compare their error contributions in one pass.

```bash
tu uncertainty project sharp_field --unit within-fit --interval-method paired-t \
    --pair-seeds test raw-jepa- both-jepa- \
    --component sharp_field_offset --component sharp_field_contrast --component sharp_field_residual
```

```python
from tuldok_project import v1

pairs = v1.pair_seeds("test", "raw-jepa-", "both-jepa-")
report = v1.uncertainty("project", "sharp_field", pairs, unit="within-fit",
                        interval_method="paired-t", components=[
                            "sharp_field_offset", "sharp_field_contrast", "sharp_field_residual"])
for part in report["components"]:
    print(part["metric"]["id"], part["estimate"]["difference"])
```

Select two to eight separate parts, excluding the total itself. Use
explicit run pairs or paired seed groups. Leave out matrix selection,
secondary matrix outcomes and tradeoff. Each reading must be present
and finite. Signed contributions may cancel. Tuldok checks the sum
on both sides of every reading, each paired difference and the overall
change (relative tolerance 1e-12, absolute 1e-14). Keep unrounded
observations and consistent units. The same byte and row limits cover
all selected metrics together.

The optional JSON `components` list preserves argument order and
reports each metric, estimate, interval, issues and examples. The
parent report supplies the common run records, units, weighting and
truncation flag. Grouping, condition changes and the interval method
apply to each part as well as the total. Each interval is pointwise.
Do not add interval endpoints or infer a mechanism from the sum alone.
The total keeps its own status. With `--require-interval` a missing
interval for any part or the total gives exit status 3.

Use `tu uncertainty` to compare means at a replication level chosen
before looking at the results. Supply **benchmark run IDs**, in
baseline then candidate order. Use `tu runs project benchmarks/NAME`
to find them. The [paired wave example](../../examples/paired-waves/README.md)
prepares all eight fits and resolves their IDs for you.

```bash
tu uncertainty project error --unit fit --pair A3 B3 --pair A7 B7 --pair A11 B11
tu uncertainty project error --unit fit --interval-method paired-t --pair A3 B3 --pair A7 B7 --pair A11 B11
tu uncertainty project error --unit fit-case --pair A3 B3 --pair A7 B7 --pair A11 B11
tu uncertainty project rmse --unit fit-source --group-by family --group-by trajectory --pair A3 B3 --pair A7 B7
tu uncertainty project rmse --unit source --group-by family --group-by trajectory --pair A B
tu uncertainty project time_ms --unit session --group-by session --pair A B
tu uncertainty project error --unit case --pair A B --json --require-interval
```

Replace the placeholders with full run IDs or unambiguous prefixes
of at least six characters. In Python, provide a sequence of pairs.

```python
from tuldok_project import v1

report = v1.uncertainty("project", "rmse", [(control, candidate)],
                        unit="source", group_by=["family", "trajectory"])
if report["interval"] is None:
    print(report["issues"])
else:
    print(report["estimate"]["difference"], report["interval"])
print(report["warnings"])
```

**Did a candidate meet the training rate floor?** For positive
higher-is-better rates such as tokens per second, set the inclusive
candidate / baseline floor and the expected session count together.
Here we expect three paired rounds and require at least 90% of
baseline. This option adds a descriptive check to one fixed run
pair. It does not change the command's exit status for a missed floor.

```bash
tu uncertainty project tokens_per_second --unit session --group-by round --pair A B --rate-floor 0.90 3
```

```python
report = v1.uncertainty("project", "tokens_per_second", [(control, candidate)],
                        unit="session", group_by=["round"], rate_floor=(0.90, 3))
rates = report["rates"]
print(rates["median_ratio"], rates["median_met"], rates["all_met"])
```

The first group key identifies a session. Give both runs the same
work, case IDs and session labels. Average repeated readings within
each case, then average siblings equally at each nested level. Divide
the median candidate session rate by the median baseline session
rate. Separately check each matched session. A median can pass even
when a session misses. `higher_median` tests strict improvement.

`rates.examples` lists the lowest ratios first. `--limit` only limits
the examples. Counts include every complete session. Missing, null or
unmatched readings exclude their whole session from this check. A
partial session or an unexpected number of sessions withholds the
median, estimate and interval. In that case `all_met` is false for an
observed miss and null otherwise. Check the original records for
sessions or readings omitted by both sides. A matching count cannot
identify a substitution. Supply 1 to 20,000 expected sessions.

**Did the candidate save at least 10% of the time?** For positive
lower-is-better measurements such as seconds, use a cost ceiling.
With three paired rounds, require the candidate median to be at most
90% of the baseline median. Compare times directly. Taking reciprocals
before calculating medians can change the answer for even panel sizes.

```bash
tu uncertainty project seconds --unit session --group-by round --pair A B --cost-ceiling 0.90 3
```

```python
report = v1.uncertainty("project", "seconds", [(control, candidate)],
                        unit="session", group_by=["round"], cost_ceiling=(0.90, 3))
costs = report["costs"]
print(costs["median_ratio"], costs["median_met"], costs["all_met"])
```

A ratio equal to the ceiling passes. `lower_median` checks for a
strict reduction. `above` counts sessions over the ceiling and
`examples` shows the highest ratios first. The same matching,
missing-data and exit rules apply as for rates. Choose one bound
per request. With either bound, a missed threshold is a result.

The bootstrap interval is for the mean paired difference. The
rate and cost checks describe observed work only. Check startup and time to
the first result independently. See the [GPU measurements](../research/studies.md#what-does-the-90-threshold-mean).

**Did waiting change the outcome?** Record elapsed and calling thread
CPU durations around the same operation, in matching positive units.
Use a case ID for each workload, one group for the timing session and
a second group for the repeat within that session. Preserve the order
of methods as an extra group on each observation if known. Each
method should have the same order label for a given repeat.

For six repetitions of each case and one measured session, require
at least a 5% elapsed time saving and compare that decision with
the CPU clock.

```bash
tu uncertainty project elapsed --unit session --pair A B \
  --group-by session --group-by repeat --thread-time thread 6 --cost-ceiling 0.95 1
```

```python
report = v1.uncertainty("project", "elapsed", [(control, candidate)],
    unit="session", group_by=["session", "repeat"],
    thread_time=("thread", 6), cost_ceiling=(0.95, 1))
print(report["costs"]["median_met"], report["clocks"]["thread_costs"]["median_met"])
```

**This option changes the weighting to `sum_of_case_medians`.**
Choose it in advance for a fixed workload. Within each session take
the median across repetitions separately for each case, method and
clock. Sum the case medians. Compare the two methods' totals on each
clock. The primary estimate and any interval use elapsed totals, with
one vote per session. One session gives descriptive results only.
A repetition, a controller and the second clock add no sessions.
Without `--thread-time` the usual nested averages still apply.

Supply one explicit pair, two lower-is-better metrics with identical
nonempty units, a declared positive `cases.count`, both group keys in
order and the number of repeats. All four series must have identical
case and group keys. The same cases and repeat IDs must appear in
every session. Null, absent, duplicate or nonpositive readings and
partial sessions fail this analysis. An unexpected number of complete
sessions withholds both median decisions. Counts alone cannot detect
a consistent substitution. Both metrics share the usual study limits.

`clocks.disagreements` counts sessions where only one clock met the
ceiling. `clocks.examples` ranks cases by the absolute change in the
gap between median elapsed and median thread duration. Each side's
`largest_gap` identifies the single repetition with the largest
elapsed minus thread duration, including all its labels. This observed
difference can include waits, scheduling and work elsewhere. It cannot
identify a cause or estimate device time. The two medians can come
from different readings. No outliers are removed.

**Does the gap between models change under a shift?** Measure each
case under both conditions. For example, give each observation a
`domain` group value of `ordinary` or `sharp`. Keep the case ID and
any other labels, such as the command sequence, identical across
conditions. Include `domain` in the benchmark's `summary.group_by`.

```bash
tu uncertainty project error --unit fit --change domain ordinary sharp \
    --pair A3 B3 --pair A7 B7 --pair A11 B11 --interval-method paired-t
```

In Python pass `change=("domain", "ordinary", "sharp")`. On each
side Tuldok subtracts ordinary error from sharp error before averaging.
If the baseline error rises by 0.08 and the candidate error rises by
0.14, the difference is +0.06. For a lower-is-better metric this
means the candidate lost more ground. Compare the original errors too.
The candidate could still have lower error in both conditions.

The table shows the baseline mean, candidate mean and candidate minus
baseline for each condition. Look for a sign change in the last
column to spot a reversal in the mean ranking. The interval below
the table applies to the change in that gap. It does not establish
which model wins under either condition alone.

In JSON, `condition_estimates.before` and `condition_estimates.after`
use the same fields as `estimate`. They use the same complete pairs
and nested weights as the change. When measurements are incomplete
both `condition_estimates` and `estimate` are null. The changes use
unrounded differences within each case.

The report records `condition_change` in subtraction order with
`before` and `after` labels. The contrast is
`candidate_change_minus_baseline_change`. Counts and missing examples
refer to changes matched by case and all remaining labels. A missing
or null counterpart blocks the estimate even when both models lack
it. Tuldok rejects unlabeled readings, third conditions and using
the change key in `--group-by`. It cannot detect a combination absent
everywhere without a declared count or an external panel check.
Keep the same independent units as for the original comparison.
With `--matrix` this is a secondary check on verified results. It
leaves the primary interval and model selection unchanged.
Combine it with `--secondary-metric` to compare changes on another
outcome. That outcome must record both conditions for each reading.
An aggregate across the two conditions cannot establish the change.

To see whether any one seed determines the ranking, add
`--omit-one-fit` to a single fit-level comparison. For example, in
the plume studies run

```sh
tu uncertainty project sharp --pair-seeds test direct- jepa- \
    --unit fit --change method magnitude density --omit-one-fit
```

The optional `fit_sensitivity` field contains `difference` for a
single comparison or `before`, `after` and `change` for two conditions.
Each reports the full `mean`, counts of negative, zero and positive
fit differences (`lower`, `tied`, `higher`) and all `omissions` even
with `--limit 1`. Rows contain the omitted `seed`, its `difference`,
the `remaining_mean` and the `effect` on the sign. A reversal crosses
zero, a tie reaches zero and `break_tie` leaves zero. Everything else
is `unchanged`. Signs use unrounded values. Check the size of the
change against a meaningful tolerance for your metric.

Use `fit`, `within-fit`, `fit-case` or `fit-source`. Omit one whole
pair at a time and keep the observed panel and nested weights fixed
even for a crossed interval. The subsets overlap. These descriptive
means supply no additional independent evidence and leave the interval
unchanged. If the report has issues, `fit_sensitivity` is null. A
verified matrix arm is supported. Comparison sets, component breakdowns
and joint tradeoffs require separate analyses.

| Unit | What varies | What stays fixed |
| --- | --- | --- |
| `fit` | One matched pair of fits per seed. Repeat `--pair`. | The evaluation panel and each side's training design apart from seed |
| `within-fit` | One independently trained fit per seed, evaluated twice | The evaluation panel and each side's evaluation argument |
| `fit-case` | Paired training seeds and a shared sample of independent case IDs | Training data, training designs and evaluation protocol |
| `fit-source` | Paired training seeds and a shared sample of outer source groups | Training data, training designs, protocol and observations within each sampled source |
| `case` | Distinct case IDs. Each case gets one vote across all its readings. | One pair of evaluated subjects |
| `source` | The first named source group, such as patient, speaker or simulation family | One pair of subjects, with all nested observations kept together |
| `session` | The first named group identifying distinct paired hardware sessions | One pair of subjects measured in those sessions |

For sources and sessions, declare the group keys in benchmark
`summary.group_by` and write the corresponding `group` labels on
every observation. Repeat `--group-by` in outermost-to-innermost order.
For example, label each timing row with `{"session":"machine-a-day-1",
"pass":3}` and group by `session` alone. The two sides need matched
session, case and pass identifiers. Four hundred timed passes from
one session remain one unit. Distinct sessions must reflect your
experimental design. The tool cannot establish independence from a label.

For `source` and `fit-source`, each case ID must follow one path through
the selected groups. If `scene-22` appears under both family A and family B,
the report names a conflicting case and withholds inference. Check the
source labels and original records before rebuilding. Use globally unique
case IDs for distinct records that share a local identifier. Keep the
same case ID for repeated readings of one record and put the pass number
in a separate group outside the source path. For `session`, a case may
be measured again in another session.

The checker pairs the exact combination of case ID and all group labels
for the chosen metric. It averages readings within each case, cases
within each innermost group and child groups within each parent. Each
sibling receives equal weight. In the family example, each trajectory
counts equally within its family, then each family counts equally.
For `fit` and `within-fit`, optional grouping fields control the weighting of the fixed
case panel inside each seed. Use `case` without grouping fields.

The estimate is the mean **candidate minus baseline** difference across
outer units, with original metric direction and units preserved. Negative
favors the candidate for a lower-is-better error metric. By default, each of 2,000
bootstrap draws samples entire paired units with replacement at the
original unit count. The 95% interval uses the 2.5 and 97.5 percentiles
of the drawn mean differences, linear interpolation and seed 20261119.
The single-axis choices describe one source of variation at a time.
For example, `fit` conditions on exactly the observed panel.
See the [cluster bootstrap discussion](https://pmc.ncbi.nlm.nih.gov/articles/PMC7148287/)
for why repeated measurements travel together and
[Agarwal et al.](https://proceedings.neurips.cc/paper/2021/hash/f514cec81cb148559cf475e7426eed5e-Abstract.html)
for the hazards of comparing models with few runs.

For a **fixed** evaluation panel and 2–64 matched seed pairs, consider
`--unit fit --interval-method paired-t` or pass `unit="fit", interval_method="paired-t"`
to `v1.uncertainty`. Choose this method in advance if independent,
identically distributed normal differences across seeds are plausible.
The [paired t interval](https://www.itl.nist.gov/div898/handbook/prc/section3/prc311.htm)
uses the mean of the per-seed differences plus or minus the 97.5th
percentile of Student's t with n − 1 degrees of freedom times their
sample standard deviation divided by √n. Here n counts seed pairs.
The same within-panel weights apply. With skewed differences, coverage
can fall well below 95% even for 32 pairs. See the
[fixed-panel simulations](../plans/single-computer-ai-research/plan.md#w6-verification).

The same fixed-panel calculation works for `within-fit`. Each
difference comes from two evaluations of a single fit. For example,
suppose every seeded recipe saves two linear readouts of the same
model. In one benchmark define two subjects per seed, both referring
to that seed's recipe. Give the first subject the argument
`{recipe}/full.safetensors` and the second
`{recipe}/affine.safetensors`. Supply the two benchmark runs for
each seed in that order.

```bash
tu uncertainty project endpoint --unit within-fit --interval-method paired-t \
    --pair FULL71 AFFINE71 --pair FULL83 AFFINE83 --pair FULL97 AFFINE97
```

Use `unit="within-fit"` with explicit pairs in Python. This unit
requires the same recorded fit and training history within each pair,
different arguments for its two subjects, consistent arguments across
seeds on each side and disjoint training histories between pairs.
Check `shared_training_runs` and verify which weights the evaluator
actually used. Tuldok can check the recorded arguments and lineage.
It cannot tell if the script used two independently trained networks
inside a single recipe. See the [frozen JEPA study](../plans/single-computer-ai-research/plan.md#w14-results).

The report records `interval_method = "paired-t"`. An available
interval has `method = "paired_t"`, `degrees_of_freedom` and
`standard_error`. With zero spread, the report is descriptive and
`interval` is null. Other units support only the default `bootstrap`.

Choose `fit-case` when the question covers new fits and new independent
examples. For windows from simulations, use `fit-source` with the
independent simulation family first. Each case must have exactly one
path through the named groups. Use globally meaningful source IDs.
For either choice every pair must cover the same complete panel. Each
axis needs at least two units. The two samples must be independent of
one another, with exchangeable units within each axis. A handpicked
challenge set may be better treated as fixed.

For each draw, resample paired seeds in numeric seed order and panel
units in lexicographic ID order, independently with replacement.
Every drawn seed uses the **same** drawn panel on both sides. Average
the paired differences at their intersections. For this paired design
see [The MultiBERTs, section 3](https://arxiv.org/abs/2106.16163)
and for the two-axis resampling scheme see
[Owen's pigeonhole bootstrap](https://arxiv.org/abs/0712.1111).
The report uses `interval.method = "paired_crossed_percentile"`.
`units` and `examples` refer to the fit pairs. `axes` gives `fits`,
`panel_unit` and `panel_units` for the complete panel. Incomplete
panels have zero usable counts. Four fits evaluated on 400 cases
provide four fit pairs and 400 cases, never 1,600 independent fits.

Treat 95% as nominal. Few fits can give intervals that are too narrow,
even with many cases. Variation specific to each seed and case together
can give intervals that are too wide. See the
[simulation results](../plans/single-computer-ai-research/plan.md#w5-coverage-check).

The `tuldok_uncertainty_v1` report records each benchmark product digest,
subject, recipe fit, recorded seed and upstream training IDs. It checks
original results against the saved definition and product digest.
All evaluation runs must share the benchmark revision, definition,
recorded environment, settings and non-recipe input runs. Scratch,
mixed-generation and adopted evaluations are unsupported. Historical
runs remain usable if their products and input history are available.
No project code runs during analysis.

For `fit`, `within-fit`, `fit-case` and `fit-source`, use a top-level integer `seed` in each recipe's JSON settings.
Pair seeds exactly and use each seed once. The design check compares
recipe revision, model, run block excluding settings and settings-file
path, settings apart from seed, input run bindings, recorded environment
and evaluator subject argument within each side. Explicit run pairs
withhold fit intervals for continued fits. A matrix may verify
checkpoint ancestry under the recovery policy below. Training history
shared across pairs or inconsistent designs always disable fit intervals.
Only `within-fit` allows sharing inside a pair. This
check cannot establish how a script used a seed, what untracked files it
read or whether two sessions on a shared machine were independent.

To check sensitivity to the interval method after a recovery, give
the original matrix design and one non-control arm. For a fixed panel
with a fit bootstrap as the primary analysis, run

```bash
tu uncertainty project energy --matrix design.json --arm gate --unit fit --interval-method paired-t
tu uncertainty project energy --matrix design.json --arm gate --unit fit --interval-method paired-t --final
```

In Python, load the design object and call
`v1.uncertainty("project", "energy", matrix_design=design, arm="gate", unit="fit", interval_method="paired-t", final=True)`.
Omit `final` for validation. Keep the declared metric, unit and group
order. The matrix supplies every seed pair. Do not pass individual
run IDs. This rechecks the current products, including every required
checkpoint attempt. The final panel also requires the selected fits
and disjoint evaluation cases. Resolve any incomplete or descriptive
primary comparison first.

This check leaves the saved design and products alone. Report the
declared interval alongside the secondary result. The JSON `matrix`
field includes the design identity, arm, stage, primary analysis and
`primary_interval`. On the final panel, check `matrix.selection.same_runs`
and the warnings before interpreting a replay.

To check an additional outcome, keep the primary metric in its usual
position and supply a second metric declared by the benchmark. For
example, a forecast study might measure both the error of each future
and the error in the difference between futures.

```bash
tu uncertainty project endpoint --matrix design.json --arm jepa --final \
    --unit fit --interval-method paired-t --secondary-metric response
```

Python accepts `secondary_metric="response"` with `matrix_design` and
`arm`. Each saved result file supplies both outcomes. The second
outcome must cover the same cases under the same declared group path
in every fit. It may have a different number of readings per case.
Both metrics count toward the selected row limit. Missing values or
unmatched readings within the second outcome still prevent an interval.

The top-level estimate, interval and coverage now describe the second
outcome. The JSON `matrix` object retains `primary_metric`,
`primary_estimate` and `primary_interval`. The check leaves the original
selection and design unchanged. Treat this as exploratory. Intervals
have no adjustment for testing multiple outcomes.

| Status | Interpretation |
| --- | --- |
| `estimated` | At least two units and the requested checks passed. Review warnings, particularly with few units or no observed variation. |
| `descriptive` | A mean difference is available. See `issues` for why the interval is withheld. |
| `incomplete` | Null or unmatched rows, differing fit panels, ambiguous nested source paths in `source` or `fit-source` or a case-count mismatch. Both estimate and interval are withheld. |

The declared `cases.count`, when present, applies to distinct case IDs
except in session mode. Data omitted from both sides cannot always be
detected. Check `pairs` for missing examples and reasons. `examples`
shows outer-unit means. A fit unit is a zero-based index into `pairs`.
`--limit` (default 20, range 1–1,000) limits displayed examples only.
Maximum input is 64 pairs, 64 MiB of distinct results files, 200,000
selected rows across both sides counting reused rows and 20,000 outer
units per axis. Exceeding a bound or failing integrity checks refuses the request.
The CLI normally exits 0 for a completed analysis. With
`--require-interval` it returns 3 if the report has no interval.
Python raises `v1.Error` on refusal. No status implies a winner,
independent replication or a correction for multiple comparisons.

## Matched seed and ablation matrices

Use `tu matrix` when the alternatives and compute budget are known
before training. Start with the [CPU walkthrough](../../examples/ablation-matrix/)
or adapt its [design file](../../examples/ablation-matrix/design.json).
The command prepares ordinary recipes and benchmark subjects. Only
the existing build command starts project code.

```bash
tu matrix project design.json
tu matrix project design.json --save REVIEW_ID
# Inspect and commit the generated files.
tu matrix project design.json --plan
tu build project benchmarks/curves-validation
tu matrix project design.json --report --json
tu status project
# After reviewing all pending edits, save and commit the validation results.
tu save project
tu matrix project design.json --finalist relu
tu matrix project design.json --finalist relu --save NEW_REVIEW_ID
# Inspect and commit the final panel.
tu matrix project design.json --finalist relu --plan
tu build project benchmarks/curves-final
tu matrix project design.json --finalist relu --report
```

```python
import json
from pathlib import Path
from tuldok_project import v1

design = json.loads(Path("design.json").read_bytes())
preview = v1.matrix("project", design)
# After review, use v1.matrix("project", design, save=preview["review"]).
# After committing, check the design and inspect pending work.
work = v1.matrix("project", design, plan=True)
# After building, use v1.matrix("project", design, report=True).
# For the test panel add finalist="relu" to each of those calls.
```

After editing an existing study, run `tu matrix project design.json --plan`
before spending compute. It compares the saved panel and generated
recipes with the exact expansion of the current design. If the recorded
identity differs, check the design, recipe and benchmark templates and
the settings file. Restore the original definitions or generate the
revised study under a new name. The validation check can run before
any training. Planning the final panel also requires a complete
validation comparison and the saved selection. Check the notes for
changed validation runs.

A successful check returns the usual committed build plan and review.
Use `--save-review FILE` with `--plan` to keep that selection in a
new private file outside Git, then `tu build project --review FILE`
to recheck it and confirm. The build review covers the selected
dependencies. It does not attach the supplied design file or certify
future scores. Repeat the matrix check after a design edit. Keep
using `--report` to check the completed products. A plain `tu plan`
can still plan custom builds without a design.

If a report stops with `not-ready` during its build check, look at
the first unfinished dependency it names. For example, a changed
dataset can make every fit and the benchmark out of date. Check the
saved output against a verified backup before deciding to rebuild.
Use `tu plan project benchmarks/curves-validation` to see the other
affected steps. Requesting the report starts no training.

### Design and budget

`tuldok_matrix_v1` takes a JSON object, at most 1 MiB. Use a file or
`-` on the CLI. Supply all fields in the example except `final`,
which is optional. Use finite JSON scalars in edits, canonical numeric
literals and decimal strings for large integer FLOP counts.

- `name` and each distinct arm name start with a lowercase letter
  followed by lowercase letters, digits, underscores or hyphens,
  up to 32 characters total. Use 2–64 distinct nonnegative integer
  `seeds` through 2^53 − 1. Choose 2–8 `arms` with at most 128 fits
  and 8 MiB of expanded recipes in total. Put the control first.
- On **Map**, open a variant and follow **Compared with** to the control
  for its seed. Select a control to see every variant paired with it.
  The explanation lists planned measured steps and the setting paths
  that differ after applying each arm's edits. Long lists end in an
  ellipsis. Check the design and recipe settings for exact values.
  Each recipe keeps the source template as its design parent. A
  comparison adds no training input and implies no weight transfer.
- `recipe` references a saved recipe that receives `{settings}` with
  a top-level integer `seed`. A regular JSON `settings_file` under the
  code root is copied inline. **Review the settings for secrets before
  saving.** `step_path` is the existing integer timed step count.
  Each arm supplies `settings` with up to 32 edits to existing scalar
  fields. Dotted paths may index lists, for example `blocks.0.width`.
  Seeds and step counts are reserved. Use distinct configurations.
- Give every arm a positive `flops_per_step` and optionally a
  nonnegative `warmup_steps` (default zero). Use one `convention` and
  positive per-fit `ceiling_flops`. The largest common multiple of the
  update costs under the ceiling must leave at least one timed update
  per arm after warmup. The trainer must perform warmup separately,
  then publish a [work measurement](../../examples/work-budget/)
  for the timed steps with `TrainingCost.variant` equal to the arm
  name. Match workload, unit, precision, timing, input runs, training
  revision, recorded environment, device and CUDA mask. The recorded
  `OMP_NUM_THREADS`, `MKL_NUM_THREADS` and `OPENBLAS_NUM_THREADS` must
  also agree across fits, including whether each was set. Declare them
  in `run.env` for repeatability. Equal declarations cannot verify how a
  trainer or native library used the threads. Keep reported
  units, batch size, context and schedule cadence fixed within each arm.
- `validation` and optional `final` reference saved benchmarks with
  `cases.split` of `validation` and `test` respectively. Declare positive
  case counts, globally distinct case IDs across panels, identical
  metrics including `metric`, and distinct commands or evaluator inputs.
  Use single-generation templates without assessment rules. The
  evaluator must receive `{subject}`, `{subject.name}` and
  `{benchmark.name}`. `argument` contains one `{recipe}` placeholder.
  Generated panels replace template subjects. Empty subjects on the
  templates help avoid accidental evaluation during other builds.
- Before saving, Tuldok checks each panel against the 200,000-row
  analysis limit per comparison, including when you omit `uncertainty`.
  Each comparison needs at least twice the case count times the number
  of seeds. For example, four seeds allow at most 25,000 cases per
  panel with one reading per case on each side. Repeated measurements
  also count. The reader checks actual rows and the combined 64 MiB
  file limit when generating the report. You can still inspect an
  earlier validation report if only the reserved final panel is too large.
- Optional `uncertainty` applies to every arm and both panels. Omit it
  to keep the original fixed-panel fit analysis, or specify
  `{"unit":"fit-case"}` for independent cases. For grouped observations
  use e.g. `{"unit":"fit-source","group_by":["family","trajectory"]}`.
  Declare these fields in both templates' `summary.group_by`. Keep the
  two panels' outer source IDs disjoint for `fit-source`. To keep the
  families fixed and use the same weighting, choose `"unit":"fit"`
  with the group list. For a fixed panel, specify
  `{"unit":"fit","interval_method":"paired-t"}` to use the paired t
  interval for validation and final scoring. The analysis choice enters the review ID and
  saved benchmark. Changing it requires another design. Use
  `tu uncertainty` on the original run IDs for exploratory analyses.

### Interrupted training in a matrix

By default every fit must be uninterrupted. To compare the **updates
retained in each model**, set `"recovery": "effective-updates"` in the
design before preview. This choice enters the saved benchmark and review.
It cannot be added to an existing comparison after seeing the results.
Use the default when total compute spent must match. Recovery can
consume more compute, and different failure rates can bias the result.

Use the global update count for checkpoint steps, including warmup.
For unscheduled work pass `window=meter.summary()` to
`CheckpointWriter.save` after warmup. Measure from the start of this attempt's timed
updates through the saved step. Restore with the usual reviewed
continuation, start a new meter with zero warmup and publish only this
command's window. Each segment needs a fixed training cost and at least
one measured update.

To time checkpoint writes, use one `PhaseSchedule` called `checkpoint`
with `skip_last=True` and a fixed interval and retention policy.
Set `offset` to the number of updates completed before the timed window
modulo the interval. In the first attempt this counts warmup. Continuation
from a scheduled save starts on a boundary and uses zero offset. Supply
the number of remaining timed updates as `measured_steps`. After each
measured step, before starting any due write, take a detached prefix.

```python
if meter.due('checkpoint'):
    prefix = meter.checkpoint_window()
    with meter.phase('checkpoint') as phase:
        item = writer.save(step, write_state, window=prefix)
        phase.retain_total(item.size)  # keep_last=1
```

The prefix covers all timed updates and earlier writes in this attempt.
The pending write has no measured duration or size yet. It contributes
to command time and, on success, the next prefix or final work report.
Continue using `meter.publish()` at command completion. Other scheduled
phases cannot be combined across interrupted attempts. An ordinary
budget forecast still describes a single command.

For a [planned stop](#stopping-at-a-safe-training-boundary) check the
request before the usual scheduled write. Wait for at least one measured
update and leave the final update to normal completion. Here `step`
counts completed updates including warmup and `first` is the count
before this attempt's timed work.

```python
if first < step < total and stop.requested():
    item = writer.save(step, write_state, window=meter.stop_window(step))
    log.checkpoint(step, item.path, loss=loss)
    stop.finish(item)
```

If a scheduled write starts without a pending request, check again
after the checkpoint phase closes. When `first < step < total` and
`stop.requested()` is now true, call `stop.finish(item)` with that
published checkpoint before starting the next update. Reuse its
original prefix. A second write could collide with the occupied step.

At a scheduled boundary this records the ordinary prefix. Between
boundaries the prefix includes the global stop step. The pending
write has no duration in either prefix. A stop at step 739 with saves
every 600 updates gives the resumed meter an offset of 139, zero
warmup and its next scheduled save at 1,200 if training continues
beyond that step. The checkpoint and matrix readers check this offset
against the actual selected step. Keep the same interval and retention.

The runner checks the staged payload, identity and restoration receipt.
It retains the selected measurement under `restoration.checkpoint_work`.
The matrix checks up to 64 attempts per fit, exact update boundaries,
the same recipe, commit, inputs, runtime, thread settings, timing,
precision, batch, units per step and cost convention. Missing evidence
prevents comparison. A failed comparison leaves the model available.
Every attempt enters the shared-training check. These checks rely on
the trainer for the meaning of an update and the restored state.

In the report, `fits[subject].seconds` and `window` always describe the
successful command. On a recovered fit, `recovery.steps` and `units`
sum retained timed work and `recovery.training` includes warmup once.
`recovery.attempts` lists each run, retained steps, command seconds and
any checkpoint restored at its start. `attempt_seconds` sums command time,
including repeated work. `logged_step_gap` sums logged updates beyond the
selected checkpoints, or is null when a log is missing. This can miss
unlogged work. Neither elapsed time nor the log proves actual FLOPs.
Single-run projections continue to use the original measured window.

### Review and interpretation

Editors with inspection access can use **Prepare a paired study** on
**Benchmarks**. The read-only `project.preview_matrix` v1 operation
takes the original UTF-8 `design_text` (up to 1 MiB). It returns a
`tuldok_matrix_draft_v1` review with the source recipe and evaluator,
overridden setting paths, fit plans, estimates, proposed references
and warnings. Setting values stay out of the preview. To stage the
definitions, call `project.keep_matrix` v1 with the same arguments
and the returned `review` digest. This requires edit access. The
server expands the design again and rejects a changed review. A
successful call creates unsaved definitions. Saving files, committing
and approving a build remain separate actions.

For designs with a final evaluator, a validation report includes
`has_final: true`. After saving validation results, editors can
**Choose a finalist** in a complete report if the final benchmark
does not yet exist. Pass the non-control arm name as `finalist` to
both operations. The browser compares the preview's `validation_runs`
with the checked report before offering to keep the final benchmark.
The review binds those results even if the scores repeat on new runs.

On **Benchmarks**, **Compare paired seeds** appears for generated
validation and final benchmarks with seed-labelled subjects. Use the
original design file, such as `design.json`. **Check results** sends
its contents to the project server under the current inspection
credential. The panel uses all subjects and the design's metric and
analysis, independent of table filters and the statistic selector.
Changing files or the finalist clears the result. Recheck after edits.
Older servers can use the CLI report below.

The read-only `project.matrix_report` v1 operation takes a bare
`benchmark` name such as `curves-validation` and `design_text` containing
the original UTF-8 JSON (up to 1 MiB). Pass `finalist` only for a final
benchmark. Preserving JSON as text avoids rounding settings in the
browser. No server file path, save token or execution option is accepted.
The `tuldok_matrix_panel_v1` response includes the checked design hash
in `matrix`, name, stage, target, metric, control, finalist, seeds,
estimated training and per-fit FLOP strings, warnings, completion flag,
comparisons, regressions and evaluation run IDs. A final report includes
`selection` and verifies validation before returning just the test panel.
Use the CLI or Python for full fit windows and nested validation evidence.

**How much does one seed matter?** In **Compare paired seeds**, expand
**Omit one seed pair**. Each row shows the candidate minus control
difference for that seed and the mean of the other pairs. The panel
and its case or source weighting stay fixed. The range shows the
smallest and largest of these means. It has no confidence level.
Keep the full estimate and interval, including any unusual seeds.
With two seeds, each omission leaves only one pair.

For an estimated comparison, `comparisons[arm].seed_sensitivity` gives
`lower`, `tied` and `higher` counts of candidate scores relative to the
control. Read the metric direction before interpreting those counts.
Each entry of `omissions` gives `seed`, `difference`, `remaining_mean`
and `effect` in design order. The effect compares signs before display
rounding. `reversal` crosses zero, `tie` lands on zero, `break_tie`
leaves zero and `unchanged` keeps the same sign, including two zeros.
The field is absent from incomplete and descriptive comparisons and
can be absent from older reports. It has no effect on selection,
approval or the primary analysis.

**How many fresh pairs could narrow the interval?** Open **Plan a
fresh comparison** in a validation report. Enter the margin on one
side of the mean difference in metric units. For example, use 0.02
for a total width of 0.04 nats per byte. The command line equivalent is

```sh
tu matrix project design.json --report --target-half-width 0.02
```

In Python use `v1.matrix("project", design, report=True, target_half_width=0.02)`.
Each validation report includes `followup[arm]` with either a `reason`
or the pilot sample standard deviation `pilot_sd` and a `grid` by
fresh pair count. With a positive finite target, `half_width_plan`
and `cautious_half_width_plan` give the first qualifying rows or null
if out of reach. The command's exit status still describes the original
comparison. Planning never changes it, selects a finalist or starts a fit.

Both scenarios describe a separate two-sided 95% paired t interval,
even if the pilot used a bootstrap. Fix one contrast, the validation
panel and its weighting. Assume independent, identically distributed
normal seed differences across both studies. Use new seeds, predeclare
the count and keep the pilot out of the new estimate. Few seeds make
these assumptions hard to check. Missing or shared fits, zero spread
and crossed inference cannot supply a plan. Final reports omit planning.

* **Same spread** uses the pilot SD as the future sample SD. For n
  new pairs, `half_width` is that SD times the 97.5th percentile of
  Student's t with n−1 degrees of freedom divided by √n.
* **Cautious** allows for uncertainty in both SDs. Let d be the pilot
  pair count minus one, f = n−1 and Q(p,k) the chi-square quantile
  at probability p with k degrees of freedom. Multiply the first
  margin by √(d/Q(0.05,d)) to use a one-sided 95% upper bound on
  population SD, then by √(Q(0.95,f)/f) for the upper 95th percentile
  of the future sample SD relative to population SD.

Under these assumptions, in repeated studies the chance of both
scheduling and missing the cautious target is at most 10% by the
union bound. This includes pilots that cannot schedule. Conditioning
on scheduling, selecting among arms, skew or stopping early can change
the risk. Neither scenario estimates power or promises a decisive result.

Each row prices two complete fits per seed using the pilot's effective
training cost. `training_flops` is an integer string. Allow extra work
for retries and evaluation. The grid respects 64 pairs and 200,000
metric rows at the observed panel size. Check file sizes, available
storage, wall time and any separate final panel before scheduling.

In a report, each regression example can include `group_count` and
`groups`. The latter contains the first 16 full measurement keys of at
most 1,024 UTF-8 bytes each in the first control's file order. The empty
string selects an ungrouped measurement. All groups still contribute to
the displayed case and seed means. The workspace shows the available
count when some keys are omitted. Older reports without keys still
display the ranking. Previews and saved review IDs exclude these keys.

A report with repeated readings and a directional metric can include
`regressions[arm].group_losses`. `repeated` counts case and seed pairs
with multiple measurement keys. `mixed` counts those with at least one
strict improvement and one strict regression. `hidden` counts the mixed
pairs whose mean tied or improved on that seed. These are descriptive
counts. The same case can occur on several seeds.

The five largest losses from distinct mixed pairs appear in `examples`.
For each pair, `difference` is the signed candidate minus control change
on its worst reading. `mean` averages changes over all its `readings`.
Equal losses use case ID, numeric seed and sorted group labels in that
order. These keys cover all readings, including ones outside the ordinary
16-key menu. A `group` over 1,024 UTF-8 bytes is null in this report and
cannot be opened here. Ties alone never establish opposite directions.
Neither these counts nor navigation fields enter the review ID.

For **Inspect pair**, the workspace takes the selected seed's candidate
and baseline from `comparisons[arm].pairs`, confirms the run IDs against
`runs` and passes both to `inspect_cases` with the case ID and exact
`case_group`. A changed or damaged producer requires a fresh report.
The opened scores and optional traces belong to that group alone.
Changing seed or group discards the prior selection. Reopening the same
selection in an unchanged report displays the previously checked evidence.

Preview checks all generated names and definitions together, rolling
back the edits. Saving verifies the review ID and creates new files.
Resolve pending edits and unsaved benchmark summaries first. Existing
names are reserved. Keep the design, templates and generated definitions
in Git. For another design, choose a fresh name. Review the execution
plan separately, including the code, data and resource requests.

The `tuldok_matrix_review_v1` report verifies current, committed
products, recorded fit seeds and training windows. Newly generated
validation panels record the pairing in the panel description and
each variant's `compared_with`. Earlier panels remain readable in
their original format. Keep the generated files together. Removing
a comparison or substituting a different control in a reviewed recipe
invalidates the report. Preview unsaved designs again after upgrading
to obtain a review ID for the new definitions.

Each entry of
`comparisons` uses the paired fit procedure above with the same
control. Its input bounds apply per contrast. `regressions` counts
worsening cases and shows the five largest mean regressions with
signed candidate-minus-control differences in seed order. It averages
repeated rows within case and seed first. Without a direction or
estimate this field for the arm is null. Use `pairs` for exact
benchmark and fit IDs. To inspect the current subject rows, use
`tu values project curves-validation --subject curves-wide-s3 --metric mae`.

In a report, `regressions[arm].seed_agreement` counts cases strictly
worse on every observed seed (`worse_every_seed`) and cases with both
an improvement and a regression (`mixed`). A tie alone contributes to
neither direction. Of the mixed cases, `hidden` counts those with
a tied or better mean. Its `examples` list shows up to five of these
cases, ordered by the largest single-seed regression, then case ID.
Each keeps the usual differences and measurement groups. The zero-based
`worst_index` selects the first most adverse difference in design seed
order. These are descriptive counts on the fixed panel. They have no
confidence level and do not estimate the chance of another regression.
Preview and save omit this diagnostic so the review stays unchanged.

A missing measurement or inconsistent lineage can withhold an interval.
A completed report without all intervals exits 3. A refused report,
for instance a mismatched training cost, exits 1. `complete` describes
the evidence checks. It says nothing about improvement. These intervals
share controls and have no multiple-comparison or selection correction.
FLOPs are trainer estimates and do not equalize exposure, memory or time.

Only select a finalist after full validation. A dedicated test benchmark
pairs it with the control on the same fits. The saved description pins a
digest of the original validation run IDs. The final report includes all
current validation contrasts and flags a changed run set, including on
clean replay, in `selection.same_runs`. Keep the original report outside
the project when comparing replays. Overlapping case IDs block the final
report. Different IDs cannot prove independent data. Audit the splits,
seed use and access to test data in arbitrary scripts separately. Git
edits and independent build commands remain under the researcher's control.

## Charts and the report

| Command | Does |
| --- | --- |
| `chart CHART [--svg FILE] [--theme light\|dark]` | Prints the chart's data as text, or as JSON with `--json`. With `--svg`, also writes the drawing to `FILE`. |
| `report --output FILE [--theme light\|dark]` | Writes one HTML page of the project to `FILE`. |

`CHART` is a chart's name (`rollout-ranking`) or its reference
(`charts/rollout-ranking`). `--theme` picks the light or the dark colours;
the default is light.

A chart is answered from the summary rows in the database and the definitions,
never from a file. It uses the chart's `statistic` (default `median`) of each
subject's rows for its `metric`, over all cases, or with `group` set one panel
per value of that group key, ordered as numbers when every value is a number and
as text otherwise. The subjects are the chart's `subjects`, or every subject of
the benchmark. A subject with no row, with a row whose `count` is 0, or whose
row lacks the statistic is not drawn; it is listed as missing, and the drawing
says how many are missing and names them.

"Best" follows the metric's `better`: `lower` and `none` put the lowest value
first, `higher` the highest.

| Form | What it shows |
| --- | --- |
| `ranking` | One horizontal bar per subject, best at the top, each labelled with the subject's title and its value. Ties are ordered by subject name. The drawing grows with the number of subjects. |
| `tradeoff` | One point per subject at (`metric_x`, `metric`). A subject lacking either value is missing. The frontier is the set of subjects that no other subject is at least as good as on both metrics and better than on one; a step line joins them, and they carry labels where labels fit without overlapping. |
| `progression` | The subjects in the order they were trained: by the `trained_at` label of the subject's recipe, earliest first, then the subjects without one by name. A step line shows the best value so far, and the subjects that set a new best carry labels where they fit. |
| `comparison` | A table of numbers: one row per subject, one column per metric of the benchmark, the best value in each column marked. Rows follow the chart's `subjects`, or the ranking of `metric` when the chart has none. A subject with no value for any metric is missing. |

An axis is logarithmic when all its values are positive and the largest is at
least 100 times the smallest; otherwise it is linear (bars always start at
zero). Axes carry the metric's title and units, and numbers show three
significant digits, very small and very large ones as `2.43e-6`. A chart with
no values says so in place of the plot.

The drawing is one SVG document with no scripts and no links, the same bytes
for the same data. Every bar, point and number carries the subject's full title
and its value as a tooltip; long subject titles are cut with an ellipsis.

Example:

```
$ .venv/bin/python -m tuldok_project chart FOLDER rollout-ranking --svg ranking.svg
chart      charts/rollout-ranking  ranking
title      Rollout error by subject
benchmark  benchmarks/rollout
metric     rmse: median Rollout RMSE (m/s), lower is better
group      horizon

horizon = 1
rank  subject     value   count
1     stepper-k2  0.3125  4
2     stepper-k1  0.375   2
3     early-fit   0.625   4

horizon = 8
rank  subject     value  count
1     stepper-k1  1      1
2     stepper-k2  1.25   4

1 of 3 subjects has no value: early-fit.
Wrote ranking.svg (6091 bytes).
```

With `--json`, `chart` prints one object:

| Field | Meaning |
| --- | --- |
| `chart`, `title`, `description`, `form`, `benchmark`, `statistic`, `group` | from the chart definition; `group` is null without one |
| `metric`, `metric_x` | `{"id", "title", "units", "better"}`; `metric_x` is null except for a `tradeoff` |
| `subject_count` | how many subjects the chart covers |
| `series` | all forms but `comparison`: one entry per group value (one entry with group `""` without a group), each `{"group", "points", "missing"}` |
| `metrics`, `rows` | `comparison` only: every metric of the benchmark, and one row per subject `{"subject", "title", "recipe", "group", "values"}`, `values` mapping each metric id to its number or null |
| `missing` | the names of the subjects not drawn, in the chart's subject order; with a group, those missing in any panel |

A point is `{"subject", "title", "recipe", "value", "count", "unavailable",
"produced"}`, where `recipe` is the subject's recipe reference or null. A
`tradeoff` point adds `x` and `frontier`; a `progression` point adds `position`
(from 0), `best_so_far` and `trained_at`.

The report page, from `report`, reads top to bottom: the project's name, folder
and id; how many definitions there are of each kind and in each state, and how
many benchmarks have results; every chart with its title, a one-line note on
what it shows and how many subjects are missing, and its drawing; the results
overview; then the definitions of each kind with their states, each kind in a
closed section that opens on a click. The page is one file with its style
embedded and its charts drawn inline, no scripts and no links, so it can be
sent or opened anywhere.

```
$ .venv/bin/python -m tuldok_project report FOLDER --output report.html --theme dark
Wrote report.html (4 charts, 24626 bytes).
```

## Planning a build

A plan says what has to be built on this machine to have one or more
definitions, in what order, and what stands in the way. Making a plan runs
no project code. It reads the database copy, verifies products and tracked
inputs, and asks Git about changes (see [Build states](#build-states)). The figures in a plan are the ones each
definition declares in `run.resources`, and beside them the ones its estimate
command printed when `estimate` last ran it (see [Estimates](#estimates)).

The browser plan shows command arguments, Python version, package pins,
device and declared CPU threads, memory, disk and time. Check the interpreter
again on **Train** after changing installed packages. The free space shown
for the product store is a current reading. It cannot reserve capacity or
predict additional scratch, snapshot or tool cache use. Thread and memory
declarations are advisory. Watch free space, log tails and reported progress
on a running step. Open its request to cancel the remaining work. For a failed
step inspect standard error, commit corrections and choose **Review a fresh
plan** on the request. Recheck targets and scratch mode before submitting.
Completed products are checked for reuse. A cancelled step leaves no product.

| Command | Does |
| --- | --- |
| `plan TARGET... [--all] [--scratch]` | Prints the plan for the named definitions. `--all` plans every dataset, recipe, step and benchmark, together with any `TARGET` given. |
| `plan --eligible` | Plans the same project scope, excluding blocked targets and consumers of blocked inputs. The notes list exclusions. |

`TARGET` is a reference such as `recipes/stepper-k2`. A plan that cannot be
built is still a plan: the exit status is 0 whether or not it can be built.
A target that is not a definition of the project exits with status 1 and the
message `There is no definition datasets/nothing.` Omitting both a target and a
project scope is a usage error, status 2.

Use **Train → Plan all** to review every target and the causes of any blocks.
Use **Plan eligible targets** or `build --eligible` to proceed with only the
eligible set. This still includes steps needing environment setup and may
include costly GPU work. Check estimates and external inputs before approving.
Eligibility describes the dependency graph and cannot guarantee runtime success.
For the `plan` and `request_build` operations, pass `eligible: true` with an
empty `targets` array and omit `every`. The request records the exact list at
submission. A later change in eligibility cannot expand an approved request.

### Which definitions are in a plan

Starting from the targets, the plan follows these uses, again and again:

| Use | Followed |
| --- | --- |
| `input:<name>` | yes |
| `environment` | yes |
| `subject:<name>` | only when the subject's recipe is not blocked |
| `model`, `cases` | no; nothing is built for them |
| `benchmark` | a chart target is replaced by its benchmark |

A model or a chart is never a step. A model target adds nothing to the plan and
a sentence saying that a model is not built, only the recipes that train it.

Nothing is followed out of a blocked step: what it would use is not work anyone
can do. Its causes are still found over the whole graph and reported with it,
but they are not steps unless they are targets themselves. A skipped subject's
recipe is named under the benchmark's subjects and is not a step either. So a
plan lists every step that can and must be done, and each blocked target once.

### Steps and their actions

The steps are in build order, each after everything it uses (ties broken by
reference), numbered from 1. Each step has one action:

| Action | For |
| --- | --- |
| `set-up` | an environment in state `not-set-up`, or `failing` (the text says its last check failed) |
| `ready` | an environment in state `ready`; it is not counted as something to set up |
| `build` | a dataset, recipe, step or benchmark in state `not-built`, `out-of-date`, `failed` or `running` (the text says why under the step; `build` refuses a step that is running) |
| `built` | a dataset, recipe, step or benchmark in state `built`; it is not counted as work |
| `blocked` | a definition in state `cannot-rebuild` or `needs-work`, a benchmark with no subject to run, and a `generate` dataset to be built on a machine with no Pumas endpoint set |

A blocked step is explained by its causes: the definitions whose own
`earlier_work.rebuild` is `no` or `needs-work`, among the step itself and
everything it reaches through inputs, directly or further up. A definition
that is blocked only because of what it uses is not a cause. At most five
causes are listed, nearest first (fewest inputs away, then by reference), with
a count of the rest.

A benchmark runs once per subject that needs work. The plan lists only those
subjects in `run`. A subject whose recipe is blocked is skipped with the reason.
The benchmark is
`build` when at least one subject would run. It is never blocked because one of
its subjects is; when no subject would run, it is `blocked` with no cause of
its own.

A `generate` held by the missing endpoint is its own cause, with `rebuild`
`endpoint` and the reason; it is listed among `blocked_targets` whether it is
a target or not, and the plan cannot be built. The settings file is read for
this only when such a step is to be built.

The plan can be built when no target is blocked. Blocked steps are listed but
not counted in the totals.

### Totals

The totals count `build` steps only:

- how many steps there are to build, and how many of them declare `gpu: true`;
- the sum of the declared `disk_gb`, and how many build steps declare none;
- the sum of the declared `wall_hours`, and how many build steps declare none;
- when any build step has an estimate, the sum of the estimated bytes and
  seconds, and how many build steps each sum covers. These totals keep
  declared and estimated figures separate.

Each build step counts once in these totals. When a repeated
benchmark or sweep has an explicit per-command disk or time limit,
the text footer and JSON notes also sum the declared limits over
pending commands. A recipe counts once, a benchmark counts each
pending evaluation and a sweep counts the recipe's limits up to its
trial cap. The overall sweep time budget stays in the step totals.
A partial sum lists how many commands lack a declaration. A resource
with no declarations has no sum.

For example, a benchmark with 120 pending subjects declaring 0.25 GB
and 0.1666 hours each has combined limits of 30 GB and 19.992 run
hours. The sum describes limits. Parallel execution can shorten elapsed
time. Reuse or early stopping can reduce the actual work.

### Product disk check

Before requesting work, read the first plan note. It compares current
free space with a storage budget for pending work. This check can be
higher than either step total. For example, a dataset estimated at
3 GB, one fit with a 2 GB disk limit and four pending evaluations
with a 0.1 GB limit each give a budget of 5.4 GB.

Each step contributes the larger of its combined declared run limits
and its output estimate, when available. A benchmark counts its limit
once per pending subject. Its estimate covers the whole benchmark
once, even on a partial rebuild. A sweep counts the recipe limit for
each trial up to the cap. Reuse or early stopping can reduce the work.
Steps missing both figures are counted separately. The default launcher
limit does not predict output size.

The check compares bytes before rounding the display. It reserves no
space and grants no approval. Leave room for other writes, including
temporary copies, and check unknowns before starting. A reviewed build
can still run when the budget exceeds free space.

### Text output

The text is one opening sentence (how many steps there are to build, to set up
and blocked, how many environments are ready when any is, and whether the
targets can be built), then one line per step with
its number, action, GPU (`yes` for `gpu: true`, otherwise `-`: a step that
does not declare `gpu` needs none), disk and time as declared (`?` when not
declared) and its reference. Under a step are what it uses (each input by name,
with the named output in brackets), the environment it runs in, a benchmark's
subjects, and for a blocked step what blocks it. Then come the causes of each
blocked target with their reasons, and the totals last.

Buildable steps display command templates as argument arrays. Use JSON
for exact spacing. Free space is advisory. These examples omit command
templates and live notes for brevity.

### Train independent CPU recipes together

Try `tu build project benchmarks/validation --recipe-jobs 2` for a
multi-seed study. Start with two small fits. Choose 1 to 4 simultaneous
commands. The default is 1. Allow memory, threads and disk for each fit.
For example, four trainers using two threads each can use eight threads
plus their data loaders. The job count does not enforce an aggregate
memory limit. Use separate writable files, including logs, caches and
checkpoints. Keep a single job for scripts that depend on execution order.

Only adjacent custom CPU recipes needing a build can overlap. A recipe
that consumes an earlier group member's product starts a new group.
Datasets, GPU runs and other steps stay in plan order. Each run keeps
its own supervisor, approval checks, inputs, output directory and
history. If one fit fails, admitted siblings can still finish. Later
groups stop. Run `tu plan` before retrying to see what can be reused.

Combine with `--evaluation-jobs` to score the resulting fits together
after training. The two limits apply to separate groups. Use the
foreground CLI with a committed build. Scratch, sweep, checkpoint
continuation and queued builds keep a single recipe job.

### Score CPU subjects together

On systems with CPU affinity, check the plan notes before launching.
If a single pending command requests more CPU threads than the planning
process has logical CPUs, the note counts the affected launches and
names the largest request. Each pending subject and sweep trial counts
separately. Check the executor's affinity if it differs from the planner's.
Match the declared `cpu_threads` to the actual thread settings in your
command and numerical libraries. A script can override the environment.
The note leaves command settings and the review ID unchanged. It cannot
detect undeclared threads, CPU time quotas or contention from other jobs.

For an independent per-subject evaluator, try
`tu build project benchmarks/validation --evaluation-jobs 2`.
Choose 1 to 4. The default is 1. Review the plan and leave enough
memory, CPU threads and disk for every simultaneous command. For
example, two subjects using four threads each can use eight threads
at once. Limits still apply per run. Plan totals describe work and
storage across all subjects. They do not predict parallel elapsed time.

This setting applies only to the current committed local CLI build.
Keep one job for scratch builds, sweeps or commands that share writable
files or depend on execution order. Each process should write only to
its own `{output}`. With this option alone, training, other steps, GPU benchmarks and builds
requested through the workspace keep their existing order. A CPU
evaluation can still use a previously trained GPU model.

Tuldok groups pending subjects in definition order within a single
benchmark. Commands can start or finish in either order within a
group. Each retains its own run ID, supervisor, input checks, output
and logs. A failure or cancellation stops the next group. Already
admitted siblings can finish and publish valid results. To stop the
active group use Ctrl+C. To cancel just one run use its run ID.
Review `tu plan` before retrying. Completed subjects can be reused.

### Edit during a committed build

Each command starts only on the clean, approved revision. If you
edit or commit while it runs, the next command may need a new plan.

A custom dataset, step, recipe or benchmark with a command and nonempty
`run.sources` can finish across unrelated edits. For example, you can edit,
stage and commit an evaluator while training runs, or draft a new model
while a benchmark scores the current one. Tuldok checks the original archive,
the current dependency evidence and all inputs before accepting the
output. The result still cites the commit you approved. A changed
source or helper blocks acceptance. Declare every dependency the
command needs. [Scope and checks](../decisions/project-finished-commands.md).

Each benchmark subject runs separately. If you change an unrelated
tracked script during the first subject, its scores can still be saved.
Review the remaining subjects in a fresh plan before continuing.

If an unrelated draft is invalid at completion, Tuldok can still
record the running command and close its request. It checks the
selected inputs before accepting any output. Repair the folder
before inspecting the result or starting another command. Review a
fresh plan, including which steps finished and which still need work.
A build can stop after a successful step. An older run already marked
unknown needs a reviewed rebuild.

Keep the checkout fixed for other kinds of work or to let a multi-step
build finish unattended. For parallel edits, in a second terminal from
the repository root, use a new path and branch per experiment.

```bash
git worktree add -b experiment/trial-b ../trial-b HEAD
```

Edit and commit in that worktree. Keep the original workspace connected
to the running build. Opening another copy of the same project ID in
that database can move its binding. Review the branch diff once the
build ends. Integrate the intended changes in Git, reopen and plan again.
Never transfer approval from the old plan to changed inputs.

```
$ .venv/bin/python -m tuldok_project plan FOLDER recipes/stepper-k2
4 steps to build, 1 to set up, 0 blocked: recipes/stepper-k2 can be built.

#  action  gpu  disk    time   reference
1  set-up  -    -       -      environments/lab-cpu
2  build   -    ?       0.1 h  steps/solver
                                 in environments/lab-cpu
3  build   -    ?       ?      datasets/waves
                                 solver: steps/solver (binary)
                                 in environments/lab-cpu
4  build   -    0.1 GB  0.5 h  recipes/stepper-k1
                                 training: datasets/waves
                                 in environments/lab-cpu
5  build   -    ?       ?      recipes/stepper-k2
                                 start: recipes/stepper-k1 (weights)
                                 training: datasets/waves
                                 in environments/lab-cpu

To build: 4 steps, 0 on a GPU.
Disk: 0.1 GB declared; 3 of 4 declare none.
Time: 0.6 h declared; 2 of 4 declare none.
Totals use declared figures only.
$ .venv/bin/python -m tuldok_project plan FOLDER recipes/early-fit
0 steps to build, 0 to set up, 1 blocked: recipes/early-fit cannot be built.

#  action   gpu  disk  time  reference
1  blocked  -    ?     ?     recipes/early-fit
                               blocked: its own label is rebuild no

recipes/early-fit cannot be built:
  no  recipes/early-fit
    Trained by the earlier study harness; its command and training data were
    not recorded.

Nothing would be built, so there are no totals.
```

### JSON output

With `--json`, `plan` prints one object:

| Field | Meaning |
| --- | --- |
| `targets` | the references planned, in the order given, with each chart replaced by its benchmark and repeats left out |
| `every` | true with `--all` |
| `buildable` | true when no target is blocked |
| `blocked_targets` | the targets that are blocked |
| `counts` | the number of steps of each action: `{"build", "set-up", "blocked", "ready", "built"}` |
| `gpu_steps` | how many build steps declare `gpu: true` |
| `disk_gb`, `disk_unknown` | the sum of the declared `disk_gb` over build steps, and how many build steps declare none |
| `wall_hours`, `wall_unknown` | the same for `wall_hours` |
| `estimated_disk_gb`, `estimated_disk_steps` | the sum of the estimated `disk_bytes` over build steps, in units of 10^9 bytes, and how many build steps have one |
| `estimated_wall_hours`, `estimated_wall_steps` | the same for the estimated `wall_seconds`, in hours |
| `notes` | target explanations, live capacity, checkout and exploratory reuse guidance |
| `review` | digest of the review material for a served build request. Live capacity is excluded |
| `recover` | present and true for an explicit recovery plan |
| `steps` | the steps in order |

Each step:

| Field | Meaning |
| --- | --- |
| `number` | its place in the order, from 1 |
| `reference`, `kind`, `title`, `state` | from the definition; the state as `list` shows it |
| `action` | `build`, `set-up`, `blocked`, `ready` or `built` |
| `command`, `environment` | from `run`, placeholders not filled in; null when absent |
| `inputs` | each input name to `{"reference", "output"}`; `output` is null for a whole product |
| `limits` | For a build action, [launcher thresholds](#limits) per command, including defaults. `wall_seconds` is a number and `disk_bytes` is an integer. Applies separately to each benchmark subject and sweep trial. A recipe with a scheduled stop includes `checkpoint_before_timeout_seconds`. |
| `trial_resources` | For a sweep to build, the recipe declarations behind each trial’s limits. The sweep’s overall time budget stays in `resources`. |
| `resources` | `gpu`, `cpu_threads`, `memory_gb`, `wall_hours`, `disk_gb` as declared; null when not declared (a null `gpu` means no GPU is needed). The optional checkpoint margin appears only when set. |
| `estimate` | the stored estimate, `{"disk_bytes", "wall_seconds", "items", "measured_at"}` with null for a figure the command did not print, while the measured definition, inputs and estimator code agree, otherwise null |
| `reasons` | why a `build` step is out of date, failed or running; empty otherwise |
| `scratch` | true when the step's current product was made by a scratch run |
| `blocked_by` | for a blocked step, up to five causes, each `{"reference", "rebuild", "reason"}`; empty otherwise |
| `blocked_by_more` | how many more causes there are |
| `subjects` | For benchmarks, `run` lists subject names to run and `skipped` lists objects with `name`, `recipe` and `reason`. A partial build also sets `reuses_scratch` to true when it keeps an existing scratch evaluation. |

After a successful benchmark build that reuses scratch or adopted
products, the CLI suggests saving a private copy and previewing a
recovery plan. Recovery can repeat training. Preview with
`tu plan PROJECT benchmarks/NAME --recover` before deciding whether
to rebuild for a verified handoff. Neither previewing the plan nor
saving a copy changes which products are current.

## Environments

An `environment` definition says what an interpreter must be: a Python
version, a device and exact package versions. Which interpreter fulfils it is
a fact about one machine, so it is never written to the folder. Tuldok records
it in the project's database schema, in the table `environments`, one row per
environment that has an interpreter on this machine:

| Column | Content |
| --- | --- |
| `name` | the environment's name, as in `environments/<name>` |
| `interpreter` | the absolute path of the Python executable, exactly as it was given |
| `origin` | `connected` (an existing interpreter was named) or `installed` (Tuldok installed it) |
| `recorded_at` | when the interpreter was recorded |
| `checked_at` | when it was last checked; null before the first check |
| `ok` | whether the last check passed |
| `found` | what the last check saw: the Python version, each package's installed version (null when not installed), the interpreter's own path, and for a `cuda` check what the selected backend reports |
| `problems` | the sentences saying why the last check failed; empty when it passed |

Removing an environment definition, or deleting its file, drops its row. The
row never deletes an installed directory.

Environments that Tuldok installs live in the project's local home,
`<project directory>/<project id>/`, where the project directory is the one
[the setting](#the-project-directory-on-this-machine) names. An installed environment is the directory
`<local home>/environments/<name>/`, with its log beside it as
`<local home>/environments/<name>.log`. The local home is made the first time
something is installed.

### States

| State | When |
| --- | --- |
| `not-set-up` | no interpreter is recorded for the environment on this machine |
| `ready` | its last check passed |
| `failing` | its last check did not pass |

Opening a project compares a previous passing probe against today's declared
requirements without executing the interpreter. A mismatch is failing until
the requirements match again or a new check succeeds. Run `check-environment`
after changing installed packages. Each build checks the environments it needs.

### The check

The check runs the recorded interpreter once, as a child process:

```
INTERPRETER -I -c PROBE '{"device": ..., "packages": {...}}'
```

The child gets an environment of `PATH=/usr/bin:/bin`, `LANG=C.UTF-8` and
`HOME` set to a new empty temporary directory, which is also its working
directory and is removed afterwards. CPU checks set `CUDA_VISIBLE_DEVICES`
to the empty string. CUDA checks inherit the variable exactly, including
an empty mask, leaving it unset if the parent has no selection. The check
has 180 seconds. Its output is captured and never shown as it is. No project
code is involved. A stored check describes that interpreter at check time.
Repeat the check after changing the device selection.

The probe reads versions with `importlib.metadata`. CPU checks stop
there. For CUDA it also receives a backend name and imports just that
backend. A `torch` pin keeps the PyTorch check, including when both
frameworks are declared. Otherwise a `jax` pin selects JAX. Use separate
environment definitions to verify each backend. The report includes
availability, the backend's CUDA version string, the first local device
name and the first line of `/proc/driver/nvidia/version` when present.
JAX reports add `backend: "jax"` under `found.cuda`. Existing PyTorch
reports retain their shape. The probe works on Python 3.10 to 3.14
and prints one JSON object.

The check passes when all of these hold:

| Rule | A failure reads |
| --- | --- |
| the Python version's major.minor is the definition's `python` | `Python is 3.11.9; the definition asks for 3.12.` |
| every package is installed | `numpy is not installed; the definition asks for 2.3.5.` |
| every package's version is exactly the definition's | `jsonschema is 4.26.0; the definition asks for 4.25.0.` |
| for device `cuda`, the packages include `torch` or `jax` | `Pin torch or jax to check the CUDA device.` |
| the selected backend reports CUDA as available | `CUDA is not available to torch.` or `CUDA is not available to jax.` |

A probe that cannot be started, takes longer than 180 seconds, exits with an
error, or prints anything other than the expected object is a failed check
with one problem saying which, followed by the first 400 characters of its
error output. A failed check is recorded like any other result.

### Connect

`connect` records an existing interpreter, with origin `connected`, and then
checks it. The interpreter is named by an absolute path to an executable
file. A symbolic link is allowed, and the path is stored as given, not
resolved, so a virtual environment's `bin/python` stays that environment's.
The record is kept whether or not the check passes, so its problems can be
read with `environments`.

### Set-up

`set-up` installs the environment its definition describes, then records it
with origin `installed` and checks it. It needs the definition's
`install.requirements`; without it, the refusal says to connect an existing
interpreter instead. The installer is `uv`: the program named by the
`TULDOK_UV` environment variable, otherwise `uv` on `PATH`; with neither, it is
refused.

These two commands run in order, with the code root as the working directory
and up to one hour each:

```
uv venv --python PYTHON TARGET
uv pip install --python TARGET/bin/python -r CODE_ROOT/REQUIREMENTS [--extra-index-url URL]... [--compile-bytecode]
```

`TARGET` is `<local home>/environments/<name>`, `PYTHON` the definition's
`python`, `REQUIREMENTS` its `install.requirements`, and there is one
`--extra-index-url` for each of its `install.index_urls`. The output of both
goes to `TARGET.log`, which is replaced each time.

| Option | Meaning |
| --- | --- |
| `--dry-run` | Prints each command on its own line as it would be run, then the target and the log path. Nothing is made and nothing is run. |
| `--replace` | A target that exists and is not empty is refused without this option; with it, the target is removed first. |
| `--compile-bytecode` | Asks uv to compile Python files in the installed packages during installation. This costs setup time and disk space and can shorten repeated starts. Omit it to keep the previous command and uv defaults. |

Compilation requires a uv version that accepts the flag. Review the
commands with `--dry-run` before installing. The flag applies only to
that installation. It leaves connected interpreters alone. Treat the
package caches as executable code and keep them private. Install package
changes in a fresh environment instead of editing cached dependencies
in place. The normal environment check still checks package versions.

When a command fails or runs out of time, the half-made target is removed,
the log is kept, nothing is recorded, and the refusal ends with the last lines
of the log. Any record the environment had before is left as it was; when
that record was the installed target that `--replace` removed, its next check
fails.

### Disconnect

`disconnect` removes the record, so the environment is `not-set-up` again. It
never deletes an installed directory; when the origin was `installed` it
prints that directory's path, to delete by hand when it is no longer needed.

### Commands

| Command | Does |
| --- | --- |
| `environments` | Prints one row per environment: reference, state, origin, when it was last checked and the interpreter; under it the versions the last check found (with what the definition asks for where they differ) and its problems, or how to set it up. A closing line says how many are ready. |
| `connect ENVIRONMENT INTERPRETER` | Records and checks an existing interpreter. Exit status 1 when the check fails. |
| `check-environment [ENVIRONMENT...]` | Checks the named environments again, or every recorded one when none is named. Exit status 1 when any fails, or when a named one is not set up. |
| `set-up ENVIRONMENT [--dry-run] [--replace] [--compile-bytecode]` | Installs, records and checks the environment, or with `--dry-run` prints what it would run. Exit status 1 when it is refused, a command fails, or the check fails. |
| `disconnect ENVIRONMENT` | Removes the record. |

An environment may be named bare (`lab-cpu`) or as a reference
(`environments/lab-cpu`). `--json` prints one JSON document for
`environments`, `connect`, `check-environment` and `set-up`; each environment
in it has the definition's `python`, `device` and `packages`, whether it has
an install section (`installable`), its `state`, and the record's columns
(null when there is no record).

In these examples `FOLDER` is a copy of the test project whose `lab-cpu`
asks for `jsonschema` and is connected to Tuldok's own `.venv/bin/python`.
Long paths are shortened: `VENV` is that `.venv`, `CODE` the code root,
`LOCAL` the project's local home and `UV` the `uv` found on `PATH`.

```
$ .venv/bin/python -m tuldok_project environments FOLDER
environment           state       origin  last check  interpreter
environments/lab-cpu  not-set-up  -       -           -
    not set up on this machine; run set-up or connect an interpreter

0 of 1 environment ready on this machine.
$ .venv/bin/python -m tuldok_project set-up FOLDER lab-cpu --dry-run
Would set up environments/lab-cpu by running, in CODE:
UV venv --python 3.12 LOCAL/environments/lab-cpu
UV pip install --python LOCAL/environments/lab-cpu/bin/python -r CODE/requirements.txt --extra-index-url https://pypi.org/simple
target  LOCAL/environments/lab-cpu
log     LOCAL/environments/lab-cpu.log
Nothing was run.
$ .venv/bin/python -m tuldok_project connect FOLDER lab-cpu VENV/bin/python
Recorded VENV/bin/python for environments/lab-cpu.
environments/lab-cpu is ready: the check passed.
  python 3.12.3 (asks 3.12)
  jsonschema 4.26.0
$ .venv/bin/python -m tuldok_project environments FOLDER
environment           state  origin     last check        interpreter
environments/lab-cpu  ready  connected  2026-11-12 00:31  VENV/bin/python
    python 3.12.3 (asks 3.12)
    jsonschema 4.26.0

1 of 1 environment ready on this machine.
```

A path with spaces or other characters the shell would split is quoted in
`--dry-run`'s commands, so a line can be pasted into a shell as it is. When
the check fails, `connect` exits with status 1 and the plan sets the
environment up again:

```
$ .venv/bin/python -m tuldok_project connect FOLDER lab-cpu VENV/bin/python
Recorded VENV/bin/python for environments/lab-cpu.
environments/lab-cpu is failing: the check found 1 problem.
  python 3.12.3 (asks 3.12)
  jsonschema 4.26.0 (asks 4.25.0)
  problem: jsonschema is 4.26.0; the definition asks for 4.25.0.
$ .venv/bin/python -m tuldok_project plan FOLDER steps/solver
1 step to build, 1 to set up, 0 blocked: steps/solver can be built.

#  action  gpu  disk  time   reference
1  set-up  -    -     -      environments/lab-cpu
                               its last check failed; see environments
2  build   -    ?     0.1 h  steps/solver
                               in environments/lab-cpu
...
```

With the environment ready, the same plan begins
`1 step to build, 0 to set up, 0 blocked, 1 ready: steps/solver can be built.`
and the environment's line has the action `ready`.

## Building

`build` runs the commands of a plan on this machine and records what they
made. What a command writes is a **product**; it stays on this machine, in the
project's local home, and is never written to the folder. Each command that is
started is a **run**, recorded in the project's database schema with its
state, its command line, the code and inputs it used and how it ended.

### What a build does

1. It makes the plan for its targets, as `plan` does, and prints it.
2. It refuses the plan, before asking anything, when a target is blocked or
   when another build is running one of its steps.
3. When something is to be built, it prepares the code the runs will see (see
   below). A tree with uncommitted changes is refused here.
4. It asks `Build this? [y/N]`, unless `--yes` is given or nothing is to be
   built. Any answer but `y` or `yes` builds nothing.
5. It records the plan, then takes the steps in order:
   - an environment that a step to build runs in is checked again, once per
     build; one that is not ready stops the build, with a message saying to
     set it up or connect an interpreter;
   - a step whose action is `built` is skipped;
   - a step whose action is `build` is run, once for each subject of a
     benchmark that would run and is not built already.
6. For each run, it fills the placeholders, records the run with state
   `running`, and runs the command. The project is closed while the command
   runs, so `list`, `plan`, `runs`, `run`, `progress` and the other commands
   work during a build; `build` waits up to a minute when another command has
   the project open.
7. When the command ends with exit status 0, every declared output must exist
   under the output directory, and a benchmark's results are imported. Then
   the output directory becomes the definition's current product (one per
   subject for a benchmark).
8. A run that does not succeed stops the build before later steps.
   With [parallel CPU evaluation](#score-cpu-subjects-together), other
   subjects admitted to the same group can finish.

A step whose command cannot even be started (a program that is not found, an
input with no current product, a settings file that cannot be read) is
recorded as a `failed` run with the reason, and its run directory is not made.

### The code a run sees

The code root must be inside a Git work tree. A run uses the commit that
`HEAD` names, and the tree is **clean** when no tracked file under the code
paths (`code_paths` in `tuldok.json`, or the whole code root) differs from that
commit, staged or not. Untracked files do not count. A tree that is not clean
is refused, naming up to ten changed files.

For a clean tree, the run sees a read-only copy of the commit, the
**snapshot**, made once with `git archive` and shared by every run at that
commit:

| Code | Snapshot directory |
| --- | --- |
| the whole repository | `<local home>/code/<commit>/` |
| a subdirectory or selected paths | `<local home>/code/<commit>-<digest>/` |

When inspecting the current revision, Tuldok reuses a verified run
snapshot if available. Otherwise it keeps one replaceable snapshot
under `<local home>/code-previews/`. Planning a different revision
can replace it. Do not rely on these paths for a running process.
A build can move a matching preview into the run cache before
confirmation. Tuldok verifies it there before use. Declining starts
no jobs. Previously cached run snapshots remain in place.

The suffix is the first 12 hexadecimal characters of SHA-256 over the sorted
code paths joined by newlines. For a subdirectory, its repository-relative
path and a NUL byte precede that list. A different code root therefore
cannot accidentally reuse another directory's partial archive.

Tuldok disables Git replacement objects for every project operation.
History lookups, comparisons, snapshots and exports use the original
commits, trees and blobs. Extraction uses a private, ref-free object repository. Only committed
attributes apply. A substituted `%H` names the archived commit and `%D` has
no decorations, regardless of local branches or remote refs. Shorthand
commit, tree and parent substitutions (`%h`, `%t`, `%p`) use full object IDs.
An unrelated object sharing a prefix cannot change their lengths. Relative and
human dates (`%ar`, `%cr`, `%ah`, `%ch`) are evaluated at the commit's
committer timestamp with UTC and the C locale. Before extracting, Tuldok
probes Git's internal `GIT_TEST_DATE_NOW` support. If the clock cannot be
controlled it refuses the extraction and reports the Git requirement.

The managed snapshot has a versioned SHA-256 receipt in the local home's
`code-integrity/` directory. Upgrading an earlier receipt extracts the archive
again once with the fixed clock and full object IDs. Changed delivered bytes invalidate their consumers.
Before reuse Tuldok checks paths, modes, links and contents. A missing receipt
or damaged tree causes a new extraction from Git, including when a hard-linked
product has damaged a cached input. This replaces only disposable code copies.
Private external sources remain the owner's responsibility.

The snapshot keeps the repository's layout, so the command's working
directory is the code root's place inside it. Bundle review checks each
runnable definition against the same archive selection without running project
code. A required source directory must contain files. A literal project script
must be present even if only its directory appears in `sources`. For Python
and PyPy commands this includes versioned or absolute interpreter names,
literal scripts following interpreter flags, local `-m` modules and their
package initializers. Local module discovery covers the working directory,
relative entries in the definition's `PYTHONPATH`, package `__main__.py`
files and literal module names containing hyphens. With `-P` or nonempty
`PYTHONSAFEPATH`, Python omits the implicit working directory. A dot or
empty component of a nonempty search path still names that directory.
`-E` ignores Python environment variables and `-I` also removes the
implicit directory. Annotator commands receive their declared search
options separately from Tuldok's launcher. A local override that changes
the module search must be declared in `run.env` for a managed build.
For a search path inside
a ZIP file the entire containing archive is an input, regardless of its
extension. The verifier reads archive member names without importing
user code. It follows package search order, so a regular package must
supply its own executable module. Namespace portions can combine across
roots. In a ZIP, a namespace portion needs its directory entry. The
presence of an unrelated archive cannot establish an entry point.
Clean builds and export review discover these files in the
committed tree before selecting paths and applying archive rules. An ignored
checkout-only initializer has no effect. Scratch builds use the working tree.
The verifier follows `env`
assignments and unset options. Review refuses ambiguous wrappers such as
`env -C` and `env -S` and unresolved local packages. It reads no project
code through an import. Declare installed modules in the environment.
Include any helpers, linked targets and inputs used through dynamic arguments in the
selection and declare them in `sources`. A settings file named by
`settings_file` is read from the snapshot too.

Each managed run keeps versioned evidence in the local database. For each
declared path, the record binds its logical name to the resolved target and
a digest of the effective paths, executable modes and delivered bytes. This
includes links through directories, selected subtrees, literal script entry
points and model sources and configuration. The same verifier checks
environment requirements and settings files. Selection changes that deliver
identical dependencies remain reusable. Tuldok excludes serving declarations
from training identity and checks them separately for inference.

Before queuing, Tuldok records the reviewed definitions, selection, commit,
local service choices and reused products. Owner approval binds private import
content. Direct builds and sweeps bind all selected external imports after
confirmation and before the first command. Queued workers retain the owner's
original digests. Each import checks the selected files at launch and before
acceptance. A direct build
checks its prepared snapshot after confirmation. At launch and before accepting
outputs the builder checks the inputs again. A change needs a fresh plan.
Exploratory variables supplied with `--env` are local execution options.
Declare scientific parameters in the project. A command must declare helpers,
dynamic entry points and relevant data. A change in an undeclared service
behind an unchanged endpoint cannot be inferred from local files.

A **scratch** run, asked for with `--scratch`, uses the code root in place,
uncommitted changes included, and is allowed outside Git. It records the
commit when there is one. Ordinary browsing retains the scratch label
without scanning working code. To check the live files explicitly, use
`plan --scratch` and pass the same environment overrides as the build.
The assessment and recovery paths still require committed evidence.

A working-file review binds each scheduled command to the selected code
root, declared sources, discoverable entry points, referenced definitions,
exact settings and local overrides. At launch and before accepting a
product, the worker compares the current inputs against that review.
The next working-file plan checks prior scratch commands against the
same evidence. It can reuse an unchanged recorder or fit even for an
assessed benchmark. A missing earlier record requires a rebuild. A
missing required source needs repair before the plan can be reviewed.
Intact outputs, recorded input runs, settings, environment requirements
and measurement links are still required. Built-in imports and annotation
steps retain their own checks. This does not verify undeclared inputs or
protect against changes reversed between checks. Keep the checkout
stable while running a command.

A working-file plan cannot be used to request a committed build or
vice versa. [Script and request details](script-v1.md#retry-with-working-files).
Earlier scratch approvals lacking the new command evidence can go stale.
Review them again after upgrading.

### The run directory

Each run has its own directory, `<local home>/runs/<run id>/`, where the run id
is 32 hexadecimal characters:

| Entry | Content |
| --- | --- |
| `output/` | what `{output}` names, made empty before the command starts; a succeeded run's `output/` is its product |
| `settings.json` | the inline `settings` as the run saw them, when the definition has them |
| `tasks.json`, `annotations/` | a freeze's tasks and the line files it read |
| `endpoint.json` | a generate's or an embed's endpoint, `{address, version}`, as it found it; kept in the run's record as `endpoint` |
| `embed.json` | what an embed is told: its input's reference and run, the machine's embedder and prefix, and the output of the last run when it failed |
| `stdout.log`, `stderr.log` | the command's standard output and error |
| `cancel` | present when cancellation was asked for |
| `outcome.json` | how the command ended, written when every process of the run is gone |

The command supervisor must exit successfully after publishing a valid
outcome. A file by itself cannot establish success. An absent, unreadable
or contradictory outcome leaves the command status `unknown`. In
particular, a full volume or quota can prevent the supervisor from
recording even the exit status. Check the run's `problem`, restore
space and inspect available checkpoints before choosing a continuation.
No product is published from an unknown outcome.

A product stays where its run wrote it. A newer product of the same definition
(and subject) becomes the current one and the earlier one is kept, no longer
current. Tuldok leaves the files on disk. Marking a saved definition
for removal hides its runs and products from listings. Before saving,
use `tu revert PROJECT REFERENCE` to restore the definition from its
file and make the records visible again. Normal checks still determine
whether the work can be reused. A known run ID can still identify a
record while removal is pending. A pending removal is no access control.

A confirmed plan records the exact local definition texts it covered.
The [version history](../decisions/project-definition-versions.md) includes
unsaved edits. Declining a plan records no versions. Permanent deletion
removes bindings for the deleted reference and releases a version when
no other binding uses it.

Saving the deletion removes the run and product records from the
database. Dropping a never-saved definition or importing a deletion
from disk also removes them. Restoring a file later cannot recreate
those records. Estimates and local environment connections still drop
when removal is requested. Reconnect an environment separately.

### The command and its environment

The command is `run.command` with its placeholders filled. When its first word
is `python`, it is the interpreter recorded for the run's environment. A first
relative word containing `/` resolves under the code root. An absolute program
path names a machine prerequisite that also has to exist on the recipient.
Any other first word is looked up on `PATH`.

The command's environment holds exactly these variables, later ones replacing
earlier ones:

1. `PATH`, `HOME`, `USER`, `LOGNAME`, `LANG`, `LC_ALL` and `TZ`, from `build`'s
   own environment where they are set;
2. `PYTHONDONTWRITEBYTECODE=1` and `PYTHONUNBUFFERED=1`;
3. `CUDA_VISIBLE_DEVICES` set to the empty string, unless the step declares
   `gpu: true`, in which case it is passed on as `build` has it (and left
   unset when `build` has none);
4. the definition's `env`, with its placeholders filled;
5. every `--env NAME=VALUE` given to `build`;
6. `TULDOK_SNAPSHOT_COMMIT`, the full Git revision of the read-only source archive.
   The builder sets this after all overrides and removes it on scratch runs.
   Commands can record this revision without a Git checkout. It identifies
   the source tree only. Settings, inputs and local products have their own identities.
7. `TULDOK_RUN_ID`, the run id. Every process the command starts inherits it,
   which is how Tuldok finds anything a run left behind.
8. `TULDOK_WORK_REPORT`, a private path for a build command's optional
   [training measurement](#measured-training-budgets). The builder reserves
   the name and omits the path from estimate commands.
9. `TULDOK_MEMORY_REPORT`, the private path for optional
   [tensor storage snapshots](#tensor-storage-by-phase). The same reservation
   and estimate exclusion apply.
10. `TULDOK_CHECKPOINT_STOP`, the run directory for a committed recipe's
    optional [checkpoint stop](#stopping-at-a-safe-training-boundary).
    No path is supplied to estimates or scratch builds. The name is reserved.

A CPU step refuses an effective `CUDA_VISIBLE_DEVICES` override other
than an empty string or `-1`. To select a device for a build with both
CPU and GPU steps, set the variable in the environment of the Tuldok
process and declare `run.resources.gpu` on the steps that use it. The
CPU steps still receive an empty mask by default. If Tuldok inherited
a mask, a GPU step must keep that exact value. A conflicting `run.env`
or `--env` value fails before launch. When the parent left it unset,
GPU steps retain their existing override behavior. This protects against
accidental overrides at launch. Project code itself has the user's permissions.

The working directory is the code root in the snapshot (or the code root
itself for a scratch run). Standard input is `/dev/null`; standard output and
error are appended to the two logs.

A [step Tuldok provides](#steps-tuldok-provides) needs no environment
definition. Its command is Tuldok's own interpreter running `-m
tuldok_project.steps <step> <run directory>/settings.json <run
directory>/output`, followed by `--code <code root>` for `import`, and by
`--records <the input's product> --tasks <run directory>/tasks.json` for
`freeze`, which also finds the line files it was given in `<run
directory>/annotations/`. Its environment is the one above without `env`,
with `PYTHONSAFEPATH=1` and `PYTHONPATH` set to Tuldok's own directory last,
so that Tuldok's code is imported and the code root's never is. A step opens
no database; it prints progress lines like any command.

### Placeholders at run time

| Placeholder | Filled with |
| --- | --- |
| `{output}` | `<run directory>/output` |
| `{settings}` | `<run directory>/settings.json` for inline `settings`; the settings file's path in the snapshot for `settings_file` |
| `{inputs.<name>}` | the input's current product directory; for `{"from", "output"}`, the path of that output inside it |
| `{subject.name}` | the subject's name |
| `{benchmark.name}` | the name after `benchmarks/` in the selected reference |
| `{subject}` | the subject's `argument`, with `{recipe}` replaced by the current product directory of the subject's recipe; the subject's name when it has no `argument` |

Use `{benchmark.name}` when the evaluator accepts its result name as
an argument. The command, estimate and environment see the same name.
The panel selector remains an ordinary argument. Keep the placeholder
in the reviewed command. Run records show the expanded arguments.
Tuldok still checks the benchmark and subject in the result file.
Older checkers reject the new placeholder. Before downgrading replace
it with the definition's own literal name and review the changed input.

Inline settings keep the JSON numbers from the definition, including
signed zero, long decimals and large integer seeds. The command, the
record of what it read and the check for reuse use the same settings.
When ordinary JSON storage would change a number, dependency evidence
also records the digest of the exact settings file. An older run that
rounded a value needs a reviewed rebuild before reuse. Its observations
stay in history. The command still chooses how to interpret those numbers.

An input or a subject's recipe with no current product fails the run before it
starts; the plan puts what it needs earlier, so this happens only when that
earlier step was not built.

### Limits

| Limit | From | Default |
| --- | --- | --- |
| wall time | `resources.wall_hours` | 24 hours |
| disk | `resources.disk_gb`, in units of 10^9 bytes, for the whole run directory | 50 GB |

An immediate cancellation observed before checkpoint staging skips
the copy. A copy already in progress can finish. The builder checks
again before launch and after verifying the inputs. The supervisor
also checks for pending requests before starting the child. A run
cancelled before launch has no command exit status. It publishes no
product. A cancellation racing the last check can still reach an
already started process. A request to save at a checkpoint uses a
separate protocol and lets the trainer finish its current update.

The supervisor normally checks wall time and the cancel file every
half second. Trials that can stop early use the shorter interval
described under [sweep inspection](#inspect-a-budgeted-search).
The supervisor shortens each wait to the remaining command time, even
when no early checkpoint was requested. It stops a command it sees
still running at the deadline. Scheduling and filesystem work can delay
that check. Recorded seconds include process startup and final cleanup,
so elapsed time alone cannot establish when the command exited.
The supervisor measures the run directory every five seconds and
once more when the command has ended. A
run past either limit, a run whose `cancel` file appears, and a run whose
`build` receives `SIGTERM` or ordinary `SIGINT` (Ctrl+C) is stopped.
See [checkpoint on interrupt](#stopping-at-a-safe-training-boundary)
for the opt-in exception. The supervisor sends `SIGTERM` to every
process of the run, up to ten seconds of grace, then `SIGKILL`. After the
command has ended, however it ended, every process of this user that still
carries the run's `TULDOK_RUN_ID` is killed; such a process does not change a
zero exit status into a failure, but the count is recorded as the run's
strays.

### The GPU lock

Managed GPU builds, CUDA checks, estimates and local serving sessions
share one slot across project homes for the same Linux account in
the same network namespace. This assumes one GPU. Tuldok reserves
an abstract Unix socket name without listening or sending data.
It also takes the exclusive lock at `<projects home>/gpu.lock` so
older clients using that home still wait. CPU commands skip both locks.

A build step declaring `gpu: true`
waits without holding the project open. The start event identifies the
attempt, including any wait. During contention, the workspace and CLI
show “Waiting for the GPU”. The optional `waiting_for_gpu: true` appears
on the run in CLI `run` and `progress` JSON and inside `run` for follow
and workspace progress readings. It clears when the wait ends. This is
independent of trainer events. Cancelling the run during the wait records
`cancelled` and prevents the command from starting. Launch checks run
again after acquiring the lock.

For builds and estimates, the command's custodian holds the same
reservation through shutdown. If the builder dies while the trainer is
still handling termination, a waiting build stays queued for the slot.
The trainer receives no lock descriptor. If the custodian also dies or
reports surviving processes, check for remaining work before starting
another job.

An estimate or serving start that needs the occupied slot fails before
launch. Wait for the other command to finish or stop the serving session
and retry. A busy CUDA interpreter check or connection also fails before
starting the probe and preserves the prior binding. A device query error
fails the check even if torch initially reported CUDA available.
A serving process holds the slot even when idle because its
model can remain resident. Older versions using another home, separate
accounts or network namespaces with distinct homes, external programs
and the desktop can still use the device. Taking the slot does not
measure free memory or driver health. Run managed builds directly.
Wrapping a build in another reservation can make it wait on itself.

### GPU memory checks

Monitoring is optional. The first adapter supports Linux with one
physical NVIDIA GPU, MIG off and readable compute process accounting.
The Tuldok interpreter must have the
[NVIDIA Python binding](https://pypi.org/project/nvidia-ml-py/) available
in isolated mode. A separate helper reads the
[NVML device queries](https://docs.nvidia.com/deploy/nvml-api/latest/api/group__nvmlDeviceQueries.html)
for memory, compute processes and device utilization. Each query round
has a two-second response deadline. No project code runs in the helper.

Set these variables on the Tuldok process. Each value is a positive
decimal integer in MiB, one to eight digits without a leading zero.
Step variables cannot disable the monitor.

| Variable | Meaning |
| --- | --- |
| `TULDOK_GPU_RESERVE_MIB` | Minimum free device memory for the desktop and other activity. Required to enable monitoring. |
| `TULDOK_GPU_LIMIT_MIB` | Optional threshold for the sum of memory attributed to this job's compute processes. Requires a reserve. |
| `TULDOK_GPU_BACKGROUND_MIB` | Optional combined allowance for small compute clients already running under your account. Requires a reserve. |

With all three unset Tuldok uses the lock alone. CPU work ignores the policy.
GPU build reviews show the policy or a warning that monitoring is off.
Changing any value invalidates the review, including queued work.
The local policy does not travel with the project.

Run `tu gpu-status` in the same shell and project home to test admission
before choosing a training command. For scripts use `tu gpu-status --json`
or `v1.gpu_status()`. This takes the GPU slot without waiting,
checks the current policy through the isolated NVML helper and releases
the lock. It can create the project home and lock file. It requires no
project or database connection. With monitoring disabled it skips the
probe. It never checks the trainer's CUDA environment or guarantees a
fit. Builds still check the policy at launch.

If other applications use GPU compute intermittently, try
`tu gpu-status --observe 90` or `v1.gpu_status(observe_seconds=90)`.
Choose 1 to 300 whole seconds. After the first pass Tuldok repeats
the same checks about every half second. It keeps the original
desktop client identities, releases the GPU slot between checks and
stops at the first refusal. A concurrent launch can take the slot.
The observer may miss a brief job between readings. Query time and
checks for transient display activity can extend the last check.
No observation reserves capacity for a future launch.

The CLI exits 0 for `passed`, 2 for invalid arguments or policy, 130 on
keyboard interruption and 3 for a refused check.
The `tuldok_gpu_status_v1` object contains `status`, a human-readable
`message`, the parsed `policy` or null and up to three `samples`.
Each reading has `total_bytes`, `free_bytes`, `utilization_pct` (null
if unavailable) and `client_bytes`, the combined memory reported for
all visible compute clients. A refusal can include measurements from
before the failure. Process names and IDs stay private. For `busy`,
wait for the current job. For `external`, check for competing work
before considering a small background allowance. For `driver` or
`timeout`, check device health before another attempt.

For a `background` refusal, `background_check` explains the reading
that exceeded the allowance. It gives `client_count`, the largest
single allocation in `largest_client_bytes` and the combined excess
in `excess_bytes`. For example, a 44 MiB client and a 646 MiB client
together exceed a 128 MiB allowance by 562 MiB. In this example the
larger client would block sharing on its own. Memory totals cannot
tell you which client was using the GPU most heavily. Wait for other
work to finish, then run `tu gpu-status` again. On older reports
without this field the split between clients is unknown.

For an `external` refusal with a driver allocation, `refused_compute`
gives `bytes` for that client and a `reason`. The cause can be `disabled`
(sharing is off), `new` (arrival after the first reading), `replaced`
(changed process start time), `owner` (another user), `unavailable`
(unverified process details) or `exited` (gone at inspection).
A new arrival blocks observation even when all clients together fit
the allowance. Wait until the GPU is quiet and check again. Use
`samples[].client_bytes` for total compute client memory. Older
responses may omit `refused_compute`. Keep the cause unknown then.

When monitoring is enabled and a duration is requested, `samples`
covers just the last check. The additional `observation` object
records `requested_seconds`, `elapsed_seconds` since the first pass
(zero if it failed), `checks_passed`, and totals across all checks.
`readings` counts valid measurements, including readings from a
refused check. `min_free_bytes` and `peak_client_bytes` are null
when there were no readings. A single check may take several readings.

When a complete reading determines admission, `memory_check` shows
whether the configured memory requirement fits. A different condition
can still block launch. Older clients can omit this object. Expect it
to be absent if the GPU slot was busy or the probe failed, even after
an earlier successful reading.

| Field | Meaning |
| --- | --- |
| `min_free_bytes` | Least free VRAM in the check or entire observation, including a refused reading |
| `required_free_bytes` | Desktop reserve plus the job limit, or just the reserve if no limit is set |
| `shortfall_bytes` | Additional free bytes needed to cover that requirement, zero if covered |
| `available_budget_mib` | Whole MiB above the reserve at the lowest reading, floored at zero |
| `exceeds_total` | The requirement exceeds the device's entire reported memory |

For example, 11,000 MiB free with an 8,192 MiB reserve leaves
2,808 MiB. A configured 6,144 MiB job would need 3,336 MiB more
free. The observed budget does not change the configured limit,
predict model usage or reserve a place on the GPU. Check `status`
and the current reading before committing to a run.

Under the lock, CUDA environment checks, GPU builds, estimates and
local GPU serving starts require free memory covering the reserve plus
any run limit. Another compute process blocks admission by default.
A monitored build or estimate checks again after validating its runtime.
While waiting to reopen the project and checking inputs, it continues
checking admission about every half second plus query time. These
readings can lower the recorded free memory minimum. Only readings
during the command count toward the run samples and trainer peaks.

If an admission query finishes after the input check, Tuldok checks
the inputs again before starting. If this happens twice, Tuldok
reports stale verification and starts no command. Check for a slow
device query or busy project before retrying. A failed GPU check
prevents launch even if an input error occurs at the same time.
GPU observation is sampled. Another program can still start between
readings. A GPU serving session retains the monitor through model
loading and prediction.

Some desktop apps hold a small compute context even when idle. To share
with them, set a background allowance such as 128 MiB. If clients are
present, admission requires readable same-user identities and low device
utilization. Up to 10% passes immediately. For an initial reading above
10% and at most 20%, the monitor takes two more readings half a second
apart. Both the average of all three readings and the last reading must
be at most 10%. A missing reading or any value above 20% blocks admission.
Memory and identity checks apply throughout. Clients must fit the allowance
**in total**. Their allocations already reduce free memory. The check
never adds their bytes back to the available budget. Each monitor tracks
process IDs and start times locally from its first sample. An absent
client loses its place. A new or replaced client, lost identity or excess
background memory stops the job. Utilization during training covers the
whole GPU and cannot distinguish which client is busy. Use exclusive
mode for timing comparisons sensitive to other activity.

During execution Tuldok checks approximately every half second for a
trainer and every second for local serving, plus query time. If memory
falls below the reserve, attributed usage exceeds the limit, another
compute job appears or a required reading fails, Tuldok asks its existing
supervisor to stop the managed job. It does not stop unrelated programs.
Attribution requires the same user and the launcher's run ID in the
process environment. Only previously admitted background clients can
remain active without that ID. A driver reading can include a trainer
that exits before the ownership check. Tuldok charges its memory to
the job for one last sample only if it observed the same job process
in the preceding sample and Linux confirms exit. Linux may release the
environment before signaling exit. After checking for outside work and
memory pressure, Tuldok waits up to 200 ms total per sample for these
exit signals. This becomes 500 ms total during requested cancellation
or when Linux shows that every pending process has the same start time
and its last thread is exiting. A leader exiting with live worker threads
does not qualify for the extra time on its own.

For a supervised command with one such process and no cancellation,
Tuldok can keep its Linux process descriptor open past that wait.
The monitor continues checking memory and other processes. It checks
the descriptor at each subsequent sample and before accepting the
outcome. If exit is still unconfirmed at the first check two seconds
after the original reading or at completion, the monitor reports
`ownership`. A cancellation or an exit flag alone cannot prove exit.
A repeated stale reading or a new unrecognized process triggers an
`external` stop.
Graphics activity affects free memory and device utilization.

For an `external` stop, inspect `tu run PROJECT RUN`. New run reports
show the driver allocation that triggered refusal. In JSON,
`gpu_report.refused_compute.bytes` is the size of that one allocation.
It is separate from the sampled training and background peaks. The
`reason` field distinguishes disabled sharing (`disabled`), a new client
during admission (`new`), a different user (`owner`), a changed process
start time (`replaced`), missing process details (`unavailable`), an
observed exit (`exited`) and a live process that could not be tied to
the job (`unattributed`). No client names or process IDs are retained.
An unattributed reading alone cannot identify another application.
Check current activity before scheduling another run. Increasing the
background allowance does not admit new clients during training.

These checks cannot enforce a hard allocation cap or guarantee a
responsive display. A spike between samples, a stalled driver or slow
cleanup can still disrupt the desktop. The monitor cannot diagnose a
display engine timeout. A failed CUDA launch check, a monitor stop or
a failed GPU command with a recognized CUDA out-of-memory message in
the final 8192 bytes of standard error ends the sweep or estimate batch.
Review the run and device before submitting another request.

Monitored run details, estimate items and local serving session details
can include a `gpu_report` with format `tuldok_gpu_v1`. The report records
`policy` with `reserve_mib` and nullable `limit_mib`, `total_bytes`,
`initial_free_bytes`, `min_free_bytes` across admission and execution,
`samples` during execution, `peak_compute_bytes` for observed job
processes, `peak_utilization_pct` for the whole device and a nullable
`stop` code. Peaks are sampled maxima. Null means unavailable, including
a command too short to observe. When sharing is enabled, the policy also
records `background_mib`. The separate `peak_background_bytes` includes
admission and execution. Reports omit process lists. For builds
read the final run record for the outcome and problem. A supervisor
cancellation requested by the monitor is recorded as a GPU failure.

### Results published by a benchmark

A benchmark's output with role `results` must be a values file (see
[Values files](#values-files)) for that benchmark and the subject that was
run. After the command succeeds, the file is checked and imported, replacing
that subject's values and summary rows in the database. A file that fails the
check makes the run `failed`; its problem names the first five problems, and
nothing is imported. Ordinary saves update these summaries unless the benchmark
declares an assessment.

### Published cases and local fields

Use the benchmark's `evidence` declaration to keep a bounded case summary and
its SHA-256 in the project. Put generated field archives in local storage.
For a retained case, the reader checks the original field digest in the
project first and can find a missing archive at the same relative path under
`<project home>/<project id>/retained/`. A changed file is an error. Without
an archive, the published case and its measurements remain readable.

To show rebuilt fields alongside published cases, set `evidence.local` to
`{"output":"evidence"}` for a named JSON output per subject or
`{"input":"result"}` for a named input referring to a shared report.
The report uses the declared result format, suite ID equal to the benchmark
name, subject and case IDs, metric values and hash-bound NPZ references.
The local selector resolves current managed products. Scratch and adopted
results cannot supply these fields. The UI labels the source and shows the
run and result identities. The `benchmark_evidence` operation accepts
`local: true` and requires the local report's returned digest as
`local_sha256` when requesting a component. The published `result_sha256`
remains bound to the definition. Changing the evidence selector does not
rerun the experiment.

### Inspect individual cases

In **Benchmarks**, select a point or chart table row. **Inspect cases**
shows the selected statistic and ranks its observations, worst first for
a directed metric. Unavailable rows appear last and do not contribute to
the statistic. The optional `group` argument to `inspect_cases` selects
one or more `key=value` pairs separated by semicolons. The
[filter](script-v1.md#filter-cases-by-several-conditions) requires every
pair. Measurements can have additional keys. The response includes
the group and a summary of the matching measurements. Changing metric or page keeps
the group. Choose **Show all groups** or the subject table to see all
measurements (omitted or empty group). Select a case to see its prediction.

For a single subject, use [`tu cases --show-metric`](script-v1.md#read-other-outcomes-on-the-same-cases)
to read other measurements for each ranked case and full group from
that run. To [rank each metric separately](script-v1.md#find-cases-that-rank-high-on-several-outcomes)
and see which cases appear on multiple pages, use `--also-metric`
with one subject. With a baseline, use `--rank regression` to add
separate rankings of changes.

To find where a change hurt performance, select another subject under
**Compare cases against**, then choose **Worst change first**. This
option needs a metric where lower or higher is better. The list shows
signed changes from the control across the full filtered panel. The
case heading and summary keep the selected subject's actual values.
For a loss, a change of +2 is worse. For accuracy, −2 is worse.
Unpaired cases appear last. Use **View paired cases** to see both scores
and how many pairs were missing. Choosing **Score order** or changing
the control starts again at the first page.

Each page rechecks the selected products and their inputs. For committed
runs the comparison uses the same checkout reading to check the producing
revisions and their dependencies. Editing the evaluator or a shared
training input can make results unavailable on the next page.

If a ranked page reports a failed product check, use the suggested
`tu run PROJECT RUN_ID` with your project folder to inspect the
producer. A successful training exit can coexist with changed files.
Compare the local copy with your original backup before deciding
whether to rebuild. A content mismatch identifies a run's output
tree. It cannot identify which file changed or who changed it.

The reader follows recorded run IDs back from the selected evaluation.
It names the first failed product in that order only when the current
committed input graph can be verified within 64 runs. Incomplete
history, a replaced run or an unrelated failure cannot establish that
link. Check the benchmark plan when attribution is unavailable.
A failed baseline can leave the subject's own values readable.

Service clients can request `rank="regression"` with a `baseline` in
`project.inspect_cases` versions 2 and 3. The response rows add `difference`
and `outcome`. Version 1 supports only score order and takes no `rank`
argument. For regression ranking without a selected case, version 3
accepts `also_metrics` (one to seven other directed metrics) and
`limit` (one to 50 rows per outcome). The requested metric stays at
the top level. Each extra page is keyed by metric ID in `additional`.
Check each page's rows, reason and comparison independently. The
shared offset applies to each ranking and counts cover the full filter.
In every version, use an assessment selection unchanged
when checking specific run IDs. See the [Python and CLI examples](script-v1.md#rank-current-cases).

**Code, settings and inputs** follows recorded input
run IDs to their Git revisions. Select a run for its command and logs.
For a resumed fit, expand this section on either side of a comparison.
Under **Recorded checkpoint selections**, choose a step to open the
interrupted attempt that supplied it. **Back to case** returns to the
measurement. Read selections from the latest checkpoint back to the
earliest. A confirmed restoration records the trainer's acknowledgement.
An intermediate attempt may have lost its report after selecting a
checkpoint. Its restoration is then marked `unrecorded`.

Each confirmed selection can show the time spent staging that checkpoint
and the logged step gap between it and the parent’s final observation.
The parent logged interval measures the time between those two records
in the interrupted run. The first log past the parent measures elapsed
time from the start of staging until the launcher first observed a later
step in the child. For example, when a parent logged step 26 after
saving step 24, seeing step 27 in the child shows that it passed the
parent’s logged progress. Sparse logs and polling can hide intervening
steps. Leave missing measurements unknown. The two intervals run on
different clocks and can overlap in the work they describe.

`tu cases` and `tu run FOLDER RUN_ID --lineage` show the same history.
Each selection includes the supplying run, Git commit, step and checkpoint
identity. These reads use recorded metadata. They cannot tell you whether
the files are still present or intact.

To [check the exact saves behind a score](#verify-the-selected-checkpoints-behind-a-result),
run `tu run FOLDER SCORE_RUN --verify-restores`.

A file-only summary cannot supply individual measurements. Connect the
runtime and choose **Review committed rebuild** to reconstruct them.

Recovery plans show the affected dependencies and subjects before you
request execution. The owner requests the build directly or approves an
agent request. Rebuilding creates new runs. Previous scratch runs remain
in history and adopted source files stay untouched. If a recipe is blocked,
restore its sources and address its rebuild label first. Reopen the
benchmark to inspect the resulting runs. An unchanged plan should be empty.

For the service, pass `recover: true` with explicit step or benchmark targets to
both `plan` and `request_build`. Recovery refuses scratch execution and
records this choice in the approved request. Requests without the flag
retain ordinary reuse, including exploratory work for unassessed targets.

The CLI offers the same selective rebuild. Review the scope first.

```bash
python -m tuldok_project plan FOLDER steps/trial --recover --json
python -m tuldok_project build FOLDER steps/trial --recover
```

The first command shows the jobs and review digest. The second plans
again and asks before starting. An ordinary plan may reuse a draft after
its source is committed. Recovery requests a new committed run instead.
Declining leaves the draft available. Recovery excludes scratch execution
and project-wide selection.

An evaluator can write an optional `predictions.json` in its output root.
For example, a two-checkpoint regression case could save

```json
[
  {"case":"sample-a","step":1,"target":2,"prediction":2.1,"absolute_error":0.1},
  {"case":"sample-a","step":2,"target":4,"prediction":4.5,"absolute_error":0.5}
]
```

A case can occur in several groups. Pass the row's `case` and full group
string as `case_group` to `inspect_cases`. The response identifies the row by
`selected` and `selected_group`. An absent or ambiguous selection returns a
reason with neither field set. For repeated IDs in a metric, include
`"group":"region=upper"` or the corresponding full string from the row on
each prediction, with keys sorted and pairs separated by semicolons. A
unique case still accepts predictions without a group. An unqualified
ambiguous trace is withheld even in a single chart panel.

Use numbers or printable
strings up to 512 characters for reference and prediction. Omit step for
a single prediction. Sequences require distinct nonnegative integer steps.
Include the metric ID as a numeric field to see the first recorded miss of
an absolute objective. This diagnostic applies a case limit at each sampled
step. It cannot locate an unrecorded crossing or evaluate a paired baseline
at intermediate steps. Only the declared case measurements decide objectives.
A terminal metric must equal the recorded value. No trace can alter assessment.
The read-only `inspect_cases` operation returns up to 50 rows per page and follows
up to 64 producing runs. The optional file is limited to 4 MiB and 512
points per case. Larger arrays can use retained benchmark fields.

For an exact case, pass a complete assessment example's optional
`selection` unchanged to `project.inspect_cases`. It carries benchmark,
subject, metric, case, case_group (the full string, possibly empty) and
run (32 lowercase hexadecimal digits). A relative rule also includes
baseline and baseline_run. Omit group and offset. The response contains
one row regardless of rank. Comparison counts describe just that pair.
The summary still describes the entire metric. See reason or
comparison.trace_reason for an unavailable trace. A displaced or damaged
run, including the control, gives a stale refusal. Check the comparison
again before selecting another example. A historical report can remain
readable after its producing run has been displaced.

### Tolerances and objectives

Put either or both parts of this example in the benchmark's `assessment` object.
Choose tolerances before replay and document why they are scientifically meaningful.

```json
{
  "tolerances": {"error": {"absolute": 1e-9, "relative": 0.000001}},
  "objectives": [
    {"title": "Reduce error by 10% on every case", "subject": "fit", "metric": "error",
     "baseline": "control", "at_most": 0.9}
  ]
}
```

Open **Benchmarks** or run `python -m tuldok_project assess FOLDER NAME --json`.
Each tolerance applies to every subject, group and selected statistic for its metric.
The committed `HEAD` CSV is the reference. Group keys, counts and unavailable
counts must match exactly. For each statistic the absolute difference must be
at most `max(absolute, relative * abs(published))`. Both limits are nonnegative
and relative is at most one. Use two zeros for exact matching. Each subject must
have the declared number of distinct cases for that metric with at least one
measurement. Coverage defaults to `cases.count`. For repeated trials or a subset,
put a positive integer `observations` alongside the two limits for that metric.
Give each trial its own case ID. Projects can omit the overall case count only
when every tolerance declares coverage and there are no objectives.
This compares summaries. Identity of individual cases in the CSV
is only available when the project also groups by case ID.

An objective requires a title, subject, metric and exactly one inclusive
`at_most` or `at_least` bound. With `baseline`, multiply the bound by that
other subject's value on the same case and group. Missing, ambiguous or unavailable
pairs make the objective incomplete. All cases must pass to meet it. The report
includes up to ten examples per metric or objective. A complete
single-case objective shows its measurement and target whether it
passed or missed. For multiple cases the examples list contains
only missed or unavailable cases. A met multi-case objective with
a fixed bound also returns `limiting_case`. This is the largest
measurement for a ceiling or the smallest for a floor. Ties select
the lexicographically first case ID. Its `kind` is `maximum` or
`minimum`. Its case, value, target and selection have the same
meaning as a complete example. Relative rules have case-specific
targets and do not rank passing cases by raw measurement.

Only current managed builds with measured rows linked to their producing runs
can attest reproduction. Rebuild after a manual import, an older installation
without those links, or use of scratch or adopted inputs. File-only findings
remain readable. A pending report requires more work. An unavailable comparison
needs a readable, compatible summary at HEAD. A comparison is undeclared when
there are no tolerances. With tolerances the CLI exits successfully on a match,
including a reproduced negative finding. Add `--require-objectives` to require
declared, met objectives too. With only objectives the CLI requires all to pass.

Ordinary saves preserve assessed summaries. **Write summary for Git** or
`python -m tuldok_project save FOLDER --publish-results NAME` saves edits and
writes that benchmark's candidate summary. Review the diff before committing it.
Only a commit changes the comparison baseline. A complete negative finding is
publishable. Incomplete objectives and pending measurements block publication.

### Run states

| State | Meaning |
| --- | --- |
| `queued` | recorded and not started yet |
| `running` | its command is running |
| `succeeded` | exit status 0, every declared output written, and a benchmark's results imported |
| `failed` | a non-zero exit status, a missing output, a refused results file, or a command that could not be started |
| `timed-out` | stopped at its wall-time limit |
| `over-disk` | stopped at, or ended over, its disk limit |
| `cancelled` | stopped because cancellation was asked for, with `cancel` or by a signal to `build` |
| `unknown` | how it ended is not known: its build is gone, or a process of the run could not be stopped |
| `adopted` | nothing was run: `adopt` made files made elsewhere its product (see [Adopting existing files](#adopting-existing-files)) |

If the builder disappeared before recording a command result, open
the run in Train or use `tu run project RUN`. An `unknown` run can
include an **unverified local launcher record** in its problem text.
For example, a cancelled command with signal 15 received a termination
signal. This does not identify who sent it or establish a memory or
driver problem. Check for surviving processes and review the last
published checkpoint before deciding how to continue.

This hint reads only a regular local `outcome.json` up to 64 KiB and
shows a recognized termination state, elapsed seconds and exit code
or signal. The file can be changed, removed or written later. The
hint omits free text and ignores success records. It never replaces
the stored state, updates run history, accepts a product or changes
which checkpoints can be selected.

### Build states

What was built gives datasets, recipes, steps and benchmarks four more states,
in the place of `not-built`:

| State | When |
| --- | --- |
| `running` | it has a `queued` or `running` run |
| `built` | it has a current product and nothing makes it out of date |
| `out-of-date` | it has a current product, and one of the causes below holds |
| `failed` | it has no current product, and its latest run ended `failed`, `timed-out`, `over-disk` or `unknown` |

A current product is **out of date** when:

- its output directory has disappeared, or a declared output is missing,
  inaccessible, replaced with a link or different in byte length, or the output
  tree has changed content. On completion Tuldok records a local SHA-256 digest
  covering every relative name, file or directory type and regular file's bytes,
  including files beside named outputs. Links and special files cannot become
  managed products. Tuldok checks the tree again when planning, assessing and
  resolving inputs. Older products without a digest remain on disk. Rebuild
  them or repeat adoption with `--replace` to establish a new identity.
  Targeted plans and definition checks verify only their input chains, including
  benchmark recipes. Whole-project status checks all current products. Each
  check walks the relevant trees again. Hashing streams in 1 MiB chunks.
  A process reuses a file hash only while the path, device, inode, size,
  modification time and change time match. The first 16,384 paths stay in
  memory. Additional paths use a temporary SQLite index with a 2 MiB
  page cache and a 64 MiB size limit. If full or unavailable, Tuldok
  hashes uncached files on demand and retains any usable entries. A new
  process starts cold. The index never travels with a project.
  Use a local filesystem with reliable nanosecond change times. Keep products
  immutable while in use. The cache assumes trusted storage and writers.
- the definition differs from the one its run used. Formatting, object key
  order and the display title do not affect execution. Local freshness
  checks ignore a recipe's top-level `group`, `change`, `derived_from`,
  `compared_with` and `labels`. You can record a design branch after
  training. Changing `run.inputs` still requires a new build, and the
  original run keeps its recorded definition. Benchmarks also ignore
  assessment changes, subject and metric titles, descriptions, evidence, card
  links and edits confined to other subjects. All command settings still count,
  including settings named `title`. Renaming a generated dataset sends no
  generation request. Changing its prompt makes the dataset stale.
- versioned dependency evidence is missing, incompatible or incomplete.
  Review the affected steps and approve a rebuild. Declining preserves all
  earlier products. Rebuilding retains the earlier runs in history.
- the model implementation or configuration, a task definition, the selected
  service endpoint or an effective embedder default changed. An annotation
  or embedding retry also checks the failed run's inputs and partial output
  before resuming. Workers consume a private copy of the verified partial
  tree and recheck it before launch and before accepting the result. A sweep checks the identities and status of completed
  trials and reuses intact trials when repairing a grid.
- the run's environment probe no longer meets the environment declaration,
  or the tracked requirements file changed since its commit.
- a managed subject's case values, summaries or run links differ from the
  digest taken at import. Verify them by rebuilding the affected subject.
  Historical rows stay readable. Stale managed observations cannot support
  fresh statistical comparisons, assessments or publication.
- its `settings_file` reads differently now from what the run used;
- an input, or a benchmark subject's recipe, has a different current product
  than the one the run used, or none, or is itself out of date;
- the run was not a scratch run, and one of the definition's `sources` (or a
  file under one) changed since the run's commit: in a later commit or as an
  uncommitted change to a tracked file. If Git cannot compare the commit
  or read a required annotation file, freshness is unknown. Check the checkout
  and retry the plan. Until resolved, affected products require rebuilding and
  cannot support a verified comparison or publication. An `import` from a relative `source` is
  out of date the same way when a selected file under its source changed;
- for a `freeze`, the line file of one of its tasks differs from the one its
  run read: in the commit `HEAD` names (the commit a build would use; an
  uncommitted change does not count), or in the working tree for a scratch
  product. The cause names the task and the file (`the annotations of
  annotations/scene-quality (annotations/scene-quality.jsonl) changed since
  run …`, or `are gone`). A change to the file of a task it does not read
  changes nothing.

When checking several producers against the working tree, Tuldok uses
one recorded checkout commit and one set of tracked edits for that
comparison. It reports an unavailable producer revision as unknown.
The check does not lock the files. If you edit or commit during a check,
refresh to see the new state.

A benchmark has a product per subject. It is `built` when every subject that
would run has a current product that is not out of date, and `out-of-date`
when one of them is out of date or only some have a product. When none has a
product it is `not-built`, or `failed` when its latest run ended badly. Ordinary status marks intact scratch products as `built`.
An explicit working-file plan checks their inputs for reuse. Committed
recovery and assessed builds exclude scratch evidence. A definition with a current product
is `built` or `out-of-date` even when its label would make it
`cannot-rebuild` or `needs-work`; those take precedence only when there is no
current product. A `cancelled` run never makes a definition `failed`, and a
definition with a current product keeps it. A definition whose current
product was adopted is `built` and never out of date: none of the causes above
is looked at.

In a plan, `built` is the action `built` and is not counted as work;
`out-of-date`, `failed` and `running` are `build`, and the plan says why under
the step. A step another build is running is refused by `build`.

### When a builder dies

A run is watched by a small custodian process that `build` starts for each
command. When `build` dies, even by `SIGKILL`, the custodian notices, stops
the run and kills every process that carries its run id. Its row in the
database still says `running`. The next time builds are looked at (`list`,
`plan`, `runs`, `run` and the others), a `queued` or `running` run whose build
process is no longer running on this boot becomes `unknown`. Tuldok never
restarts it automatically. Once the processes have stopped, inspect the
published checkpoints in `tu run FOLDER RUN --json`. For an interrupted
committed recipe, review a build with `--continue-from RUN STEP IDENTITY`.
A plain build starts a fresh attempt. An incomplete save is never offered.

On Linux, new runs, build requests and sweeps record the owner's PID,
boot ID and process start time in clock ticks. This lets Tuldok recognize
a reused PID and a process that has exited but whose parent has yet to
collect its exit status. The worker marks abandoned requests failed.
An abandoned sweep fails and its outstanding trials are marked stopped.
Earlier records without start times cannot distinguish PID reuse on the
same boot. If process information is unavailable, Tuldok treats a PID
that may still be live as occupied.

`stop` is for a run whose build is gone: it kills every process of this user
that carries the run's id, whatever is left after the custodian, and marks the
run `unknown` when it was still `queued` or `running`. It is refused while the
run's build is alive; use `cancel` for that.

### Commands

| Command | Does |
| --- | --- |
| `build TARGET... [--all] [--scratch] [--recover] [--yes] [--env NAME=VALUE]...` | Prints the plan, asks to proceed unless `--yes`, and runs it. Prints a line when each run starts and ends, with the run id, and a closing line. |
| `runs [REFERENCE]` | Runs in newest-first order with run ID, reference, subject, state, start, duration and revision. The final text column shows the first 12 commit characters, scratch for working files or adopted for imported products. JSON retains full run records. |
| `run RUN` | One run: its row (state, plan, code, environment, command, directory, build process, times, exit status, seconds, size, strays), what it used, its product and outputs when it made one, its last progress event and its problem. |
| `progress RUN [--follow]` | The run's state, its last progress event and the last 8 KiB of each log. `--follow` looks again every two seconds and prints what is new, until the run is no longer `queued` or `running`. |
| `cancel RUN` | Asks a `queued` or `running` run to stop by creating its `cancel` file. The build running it stops it within a second or so and records it as `cancelled`; `cancel` does not wait. |
| `stop RUN` | For a run whose build is gone: kills the processes it left and marks it `unknown`. |
| `products [REFERENCE] [--matching] [--from-plan ID] [--save-to DIRECTORY [--with-lineage]]` | Lists current products with their reference, subject, run ID, declared size, scratch flag and directory. Optionally [find an earlier evaluation](#finding-an-earlier-evaluation) or [save a local copy](#saving-current-products). |
| `products benchmarks/NAME --with-inputs [--matching] [--from-plan ID] [--save-to DIRECTORY]` | [List or save evaluations with their input products](#save-a-benchmark-with-its-inputs). |
| `products --from-run RUN [--with-inputs] [--save-to DIRECTORY [--with-lineage]]` | [List or save an exact run](#saving-an-earlier-run) and optionally its recorded inputs, even after replacement. |
| [`compare-products BEFORE AFTER`](#compare-two-saved-builds) | Verify two exports offline and locate changed paths. |
| [`verify-products DIRECTORY --layout` and `restore-products DIRECTORY --save-to NEW`](#carry-saved-products-through-git) | Retain empty directories across a Git transfer and verify the restored copy. |
| `select-products DIRECTORY (--benchmark NAME or --recipes or --run SELECTOR ...) [--with-inputs] [--recover-from COPY --expect-inventory SHA256 [--fill-missing-files]] --save-to NEW [--json]` | Copy and verify a subset of an existing export offline. |
| `select-products DIRECTORY --link-runs PROJECT HISTORY --save-to NEW [--json]` | Recover recorded inputs in a private copy of a complete v1 export. |
| `verify-products DIRECTORY [--file RUN PATH ... | --index | --trace RUN ...] [--json]` | Checks a saved copy offline. Repeat --file to check only selected run trees. Pass only the directory, with no project argument. |
| `compare-saved-cases PROJECT DIRECTORY BENCHMARK CANDIDATE BASELINE METRIC` | [Rank paired cases in saved evaluations](#compare-saved-cases-offline) with the Git checkout and no database. |
| `compare-saved-switches PROJECT DIRECTORY BENCHMARK METRIC --arms KEY BASELINE CANDIDATE --factors FIRST SECOND --anchor VALUE` | [Separate paired changes and their interaction offline](#compare-saved-switches-offline). |
| `compare-saved-seeds PROJECT DIRECTORY [BENCHMARK] --matrix DESIGN` | [Recover a validation comparison from its Git design](#recover-a-saved-matrix-comparison). |
| `compare-saved-seeds PROJECT DIRECTORY BENCHMARK (METRIC or --metrics METRIC ...) --arms KEY BASELINE CANDIDATE ...` | [Compare all arms and rank case regressions offline](#compare-saved-seeds-offline). |
| `compare-saved-conditions PROJECT DIRECTORY BENCHMARK METRIC --arms KEY BASELINE CANDIDATE --change FIELD BEFORE AFTER --split FIELD FIRST SECOND` | [Compare paired changes by group offline](#compare-saved-conditions-offline). |
| `compare-saved-weights DIRECTORY RUN PATH OTHER_RUN OTHER_PATH` | [Compare SafeTensors in saved copies](#compare-saved-weights-offline) without a database. |
| `estimate TARGET... [--all] [--scratch] [--env NAME=VALUE]...` | Runs the estimate commands of the steps the plan would build and stores what they print (see [Estimates](#estimates)). |
| `budget RUN... [--hours H] [--units N] [--actual RUN] [--repeats [--step-setting NAME]]` | Project training time, work and output size from [saved measurements](#measured-training-budgets). |

`RUN` is a run id or a prefix of at least six of its characters that no other
run's id starts with. A prefix that matches several runs is refused, and the
matching runs are listed. `run`, `progress`, `cancel` and `stop` open the
project only for a moment to find the run, waiting while a build has it open,
and read the logs with the project closed, so they work while another process
builds. `progress --follow` does not hold the project open between passes.

Options:

| Option | Commands | Meaning |
| --- | --- | --- |
| `--all` | `build`, `estimate` | every dataset, recipe, step and benchmark, together with any `TARGET` given |
| `--eligible` | `build` | all eligible targets, used alone without `TARGET` or `--all` |
| `--scratch` | `plan`, `build`, `estimate` | use working files, including uncommitted changes, and check exploratory inputs |
| `--yes` | `build` | do not ask for confirmation |
| `--env NAME=VALUE` | `plan --scratch`, `build`, `estimate` | add a variable to every command’s environment or preview its effect on reuse. Repeat for multiple variables. |
| `--follow` | `progress` | repeat until the run ends |
| `--json` | `runs`, `run`, `progress`, `cancel`, `stop`, `products`, `estimate` | print one JSON document; `progress --follow --json` prints one JSON object per line, one per pass |

Exit statuses:

| Command | 0 | 1 |
| --- | --- | --- |
| `build` | every step succeeded or was built already | refused (a blocked target, a step being built elsewhere, uncommitted changes, an environment that is not ready), not confirmed, or a run did not succeed |
| `run`, `progress`, `runs`, `products` | shown | no such run, or a prefix that matches several |
| `cancel` | the `cancel` file was made, or was there already | the run is not `queued` or `running`, or no such run |
| `stop` | nothing of the run is left running | its build is alive, a process could not be stopped, or no such run |
| `estimate` | every estimate that ran was measured | an estimate failed, or the code was refused |

Every command exits with status 2 on a usage error, such as `build` or
`estimate` without a target or an `--env` that is not `NAME=VALUE`.

#### Finding an earlier evaluation

In **Benchmarks**, open **Find a matching evaluation**, choose one
subject and metric, then select **Check saved scores**. This requires
inspect access. The result identifies the active or earlier run for that
subject and links to its training workspace record. It leaves the main
table unchanged.

Python callers can use
`project.call("matching_cases", benchmark="validation", subject="baseline", metric="error")`.
Add `from_plan=plan_id` to inspect only that plan, even outside the
recent search window. This takes a full local plan ID.
The operation returns the selection, `better`, `plan_id`, `checked`
(plans examined), `run`, `commit`, `current`, measured `count`,
`unavailable`, `mean` and up to five `rows` with `case`, `group`, `value`
and `reason`. The mean covers the whole metric. Higher-is-better scores
appear lowest first. Other scores appear highest first. Unavailable
values come last. Ties use case then group in byte order. The service
reads the verified measurements for that run in a temporary transaction.
It returns no artifact paths or execution settings.

Use `tu products PROJECT benchmarks/NAME --matching` to inspect a
previous evaluation after restoring its committed code. The command
checks up to 16 plans with successful committed evaluations for this
benchmark, newest completion first. It returns the first verified
match, which can include the current results. It runs no commands
from the project and leaves selected products and measurements intact.

One plan must cover all subjects. The historical replay checks require
ordinary commands, declared output files, unchanged execution inputs
and intact artifacts. Every upstream product must still be current.
An identical refit has a different run ID. A skipped subject, a split
panel or a scratch input cannot supply a match. The search skips
evaluations with extra environment names or changed literal environment
settings. It cannot verify inherited variables or the values behind
runtime placeholders. A lookup failure exits
nonzero. Inspect the build plan or use a saved receipt for an explicit
historical comparison. This search checks recorded evidence. It
cannot account for undeclared inputs or guarantee a deterministic rerun.

With `--json`, the result includes `plan_id`, the number of plans
`checked` and a `products` list ordered by subject. Each item contains
the saved inventory fields below plus `current`, `directory` and
`outputs`. With `--save-to`, the command copies only the matched
evaluations and returns the usual saved product inventory. Neither
form promotes the match for future builds.

Use `tu restore-evaluation PROJECT benchmarks/NAME` to make the match
current locally. This is an explicit write. The command repeats the
search under the project lock. Pass `--expect-plan ID` with the full
plan ID from the lookup to refuse any other match. It does not search
past a newer match for the requested ID.

To deliberately select an older result, find its full `plan_id` in
`tu runs PROJECT benchmarks/NAME --json`. Use the same ID at each step.

```sh
tu products PROJECT benchmarks/NAME --from-plan ID --json
tu products PROJECT benchmarks/NAME --from-plan ID --save-to NEW_DIRECTORY
tu restore-evaluation PROJECT benchmarks/NAME --from-plan ID
```

The first two commands let you inspect or export without changing
the selection. The third makes that plan current. Each checks just
the named plan against the same requirements, even beyond the newest
16 plans. A failed check never falls back to another plan.
`--from-plan` implies matching for products. Choose either
`--from-plan` or `--expect-plan` for restoration.

The selection, measurement rows and summaries change together for
all subjects in the benchmark. The command refuses to overwrite
manually imported values. A failed check rolls back the entire change.
It keeps the displaced runs and files, creates no run and changes no
Git files. Existing published results stay as they were. Ordinary
builds do not automatically restore earlier evaluations.

With `--json`, the response contains the matching inventory with
`current` set to true and a `previous` object mapping subjects to
their prior run IDs. Subjects without a prior selection are absent
from that object.

#### Save a benchmark with its inputs

Preview or save the evaluations of one named benchmark with all their
recorded input products. This can include private datasets. Review the
paths before copying or sharing an export.

```sh
tu products "$PROJECT" benchmarks/score --with-inputs --json
tu products "$PROJECT" benchmarks/score --with-inputs --save-to scores
```

The default selects the currently retained evaluations of this benchmark.
These can be incomplete or out of date. For a complete panel consistent
with committed code and current inputs, add `--matching` or select a
matching plan with `--from-plan ID`. With `--with-inputs` the JSON preview
is a list of products for all three choices. Evaluation rows precede
their dependencies. A preview does not verify the whole copy or pin a
later call. Check the saved inventory before relying on it.

Saving includes the recorded links and verifies the selected output
trees. A shared input appears once. The history limit is 64 runs per
evaluation including the evaluation itself. The operation refuses
unavailable input history and two versions of the same reference and
subject. A superseded fit or dataset must still exist under its original
run ID. To keep only the outputs with links to inputs outside the copy,
use `--with-lineage` instead of `--with-inputs`.

#### Saving an earlier run

For example, a continued fit can finish successfully while a previously
accepted fit remains current. Copy the new result and the dataset it
actually used for an independent check.

```sh
tu products "$PROJECT" --from-run "$RUN" --with-inputs --json
tu products "$PROJECT" --from-run "$RUN" --with-inputs --save-to earlier
tu verify-products earlier --trace "$RUN" --json
```

Prefer a full run ID. A unique prefix of at least six characters also
works for selection. Omit the reference, `--matching` and `--from-plan`.
The preview lists the chosen product first and skips file verification.
Saving checks the output trees as described below. Neither step runs
project code or changes the current selection.

By default only the selected product is copied (v1). Add `--with-lineage`
to record its direct input links (v2). Use `--with-inputs` for the full
recorded chain including links (v2). This requires complete committed
input history with at most 64 runs including the selected run. Two runs
for the same reference and subject cannot share an inventory. Missing
products stop the selection. A newer product cannot fill a gap.

Keep the trusted source revision separately for reevaluation. The export
contains output trees. Use a project backup to preserve interrupted
attempts and checkpoints.

#### Saving current products

`tu products PROJECT --save-to DIRECTORY` captures the same selection
as the listing at the start of the command. An optional reference after
PROJECT limits the copy to one definition across all its subjects.
Dependencies are included only if selected. Current means the recorded
product for each subject. Check the plan separately for stale definitions.

Choose a trusted local parent directory outside the project, code checkout
and product home. The new private directory must not exist. Tuldok closes
the project before copying the complete output trees, including undeclared
files and empty directories. Budget disk space accordingly. Links and special
files are refused. Tuldok checks the copy against the recorded digest of
each run and installs `products.json` last. Keep the destination private
and free of other writers. If copying stops, inspect any incomplete
directory and retry with a fresh name.

If moving a copy through Git, keep a separate archive of the complete
export. Git omits empty directories. Those paths contribute to the
recorded output digest. Restore the complete tree before running
`tu verify-products DIRECTORY` on the receiving machine.

Each run has one directory named with its 32-character hexadecimal ID.
By default the UTF-8 JSON inventory (up to 16 MiB) has `format` equal to
`tuldok_saved_products_v1`, `project_id` and a nonempty `products` array.
Each row records `run_id`, `reference`, `subject` (empty outside a benchmark),
`commit` (empty when unavailable), `scratch`, `adopted` and the output tree's
`content_sha256`. A scratch commit cannot identify uncommitted edits.

`tu verify-products DIRECTORY --index` creates a private offline page
at `DIRECTORY.html` beside a fully verified copy. Choose a trusted parent
that supports hard links and keep the copy stable throughout verification.
The command leaves any existing page in place and fails if the name is
taken. The page lists even hidden files and links to run directories.
It records the check at creation time. Recheck after moving or editing.
The page accepts up to 50,000 regular files and 8 MiB of combined relative
path bytes. Omit `--index` to verify larger copies. The option preserves
the inventory and the output of `--json`.

`tu verify-products DIRECTORY` checks the inventory, directory membership
and every run's content after relocation. Protect the inventory separately
if you need to detect changes to both it and the files. Both commands
return the inventory with `--json` on success (exit 0). Empty selections,
missing digests, damaged files and copy failures exit 1. No files are
published. Git history, the database, earlier runs, runtime environments
and files outside the selected output trees require separate backups.
This copy cannot register a run or resume a checkpoint on its own.
You can [compare saved weights offline](#compare-saved-weights-offline).
To use them in a different project, [adopt selected saved files](#reuse-saved-outputs).

#### Diagnose an incomplete transfer

Run `tu verify-products study --diagnose` on a stable private copy
with a trusted products.json. Add `--json` for the
[Python report fields](script-v1.md#diagnose-a-saved-export).
The command reads every declared run, even if one is missing.
If you retained the original SHA-256 of `products.json`, supply it
with `--expect-inventory "$SHA256"`. A mismatch exits 1 before any
tree is checked. A matching digest pins the inventory only. Check
the exit status and each reported tree and input chain.

A file can change while verification waits for other files to finish
hashing. If the initiating file changes during that wait, its tree can
appear as `unreadable` and dependent inputs as `incomplete`. Finish the
transfer, then check the stable copy again. If the new content differs
from the inventory, the repeat check reports `changed`. Verification
does not lock the export against external edits.

For example, a benchmark can have verified output and incomplete
inputs. Follow **Check input runs** by exact ID until you find a
missing, unreadable or changed tree. If an ID is outside this copy,
locate the original export containing that run. If inputs are
unavailable, check whether the export included `--with-lineage`.
Scratch and adopted products have no recorded chain.

Exit 0 means all trees and recorded chains checked out. Exit 3
returns the findings for damage, gaps or unexpected entries.
Invalid inventory or detected inventory or membership changes
during the check exit 1 without a report. Keep a separate trusted
inventory digest. A changed inventory can misrepresent the data.
The command leaves files untouched. Recheck a fresh transfer before
using it.

#### Reuse unchanged bytes from a damaged copy

If a trusted complete export is available as a directory, rsync can
reuse matching blocks when a large model file differs by a few bytes.
Use two stable, private local directories containing ordinary files.
Set `intact` and `damaged` to their absolute paths. Set `scratch` to a
private parent outside both directories with room for a full copy.
Keep the original inventory digest in `SHA256` separately.

```bash
set -eu
stage=$(mktemp -d "$scratch/transfer.XXXXXXXX")
rsync --recursive --times --checksum --no-whole-file --stats \
  --copy-dest="$damaged" -- "$intact/" "$stage/"
tu verify-products "$stage" --diagnose --expect-inventory "$SHA256"
```

Use the staged directory only if both commands succeed. A quick
size and timestamp check can reuse damaged bytes. The checksum
option detects those differences, and Tuldok verifies the assembled
copy independently. No project code runs. On a local disk delta mode
can take longer than a whole-file copy. For [plume validation](../../examples/plume-world/README.md#reuse-validation-fields-when-recovering-a-transfer)
the recipient may also have the original reference fields in a
different layout. See [the transfer measurements](../plans/single-computer-ai-research/b94-delta-recovery.md).

#### Recover an incomplete transfer

If you kept the trusted SHA-256 of the original `products.json`,
you can restore the exact export using whole runs from a second
transfer. Both inventories must still be readable. Start with
`tu verify-products study --diagnose --expect-inventory "$SHA256"`.
Use the run IDs with missing,
changed or unreadable trees. A score with a verified tree and a
missing upstream fit needs the fit restored.

On a machine with the intact outputs, prepare just those runs.
Keep the copy private. Run directories can contain data, model
weights and other private files.

```sh
tu select-products intact --run "$MISSING_ID" --run "$CHANGED_ID" --save-to patch
```

Transfer the patch directory, including its own inventory. On the
receiving machine, choose a fresh destination outside both sources
and local project storage. Use the original digest from a trusted
receipt. Calculating it from the damaged copy cannot establish trust.

```sh
tu restore-products study --recover-from patch --expect-inventory "$SHA256" --save-to restored
tu verify-products restored --diagnose --expect-inventory "$SHA256"
```

The two sources must be separate, stationary directories from the
same project and use the same inventory version. Either can lack
run directories. Extra undeclared entries are refused. Shared run
IDs must agree on all metadata, including any recorded input links.
When both have a run, the original takes priority if its tree matches.
By default recovery chooses a whole copy for each run. It never
substitutes another run with the same name.

Once all copies finish, Tuldok checks every destination tree against
the pinned inventory, including runs checked in earlier batches.
It checks the destination run list and rechecks both source inventories
and their top-level membership before publishing the original inventory
bytes. Keep the destination private and unchanged through publication.
Failure can leave an incomplete private directory. Inspect it and
retry with a fresh destination. Neither source is modified. No trainer
or database is needed.

Recovery preserves existing gaps in input history. It does not add
runs absent from the pinned inventory or reconstruct directories
omitted by Git. Use [layout restoration](#carry-saved-products-through-git)
separately for a cloned copy. See the [Python call](script-v1.md#recover-an-incomplete-transfer).

#### Recover a fit when neither transfer has every file

Suppose one copy lost a model file and the other lost a checkpoint.
Both still have their inventories. Keep the two copies private,
separate and stationary. With a trusted digest of the original
inventory, you can fill gaps in a fresh copy of the study or just
recover a score and its recorded inputs.

```sh
tu restore-products study --recover-from patch --expect-inventory "$SHA256" \
  --fill-missing-files --save-to assembled
tu verify-products assembled --diagnose --expect-inventory "$SHA256"
tu select-products study --run "$SCORE_ID" --with-inputs --recover-from patch \
  --expect-inventory "$SHA256" --fill-missing-files --save-to selected
```

Tuldok uses the original file whenever both copies have the same
path. It copies missing files and directories from the matching run
in the second transfer. A corrupt original file will still fail the
final tree check. If the peer has an intact run, use ordinary recovery
instead. Links, special files and file versus directory conflicts in
the trees being combined are refused. Neither a file nor an empty
directory missing from both copies can be recovered this way.

The same run identity, inventory and input history rules apply.
Only a verified result receives its inventory. For a subset, retain
the new inventory digest separately. See the
[decoder recovery experiment](../plans/single-computer-ai-research/r66-fill-missing.md).

#### Recover only the evaluation you need

Suppose a score survived, its model was damaged and an unrelated
fit is missing. A second transfer has the right model. Select the
score by its original run ID and include its recorded inputs. Keep
this copy private. It can contain complete datasets.

```sh
tu select-products study --run "$SCORE_ID" --with-inputs \
  --recover-from patch --expect-inventory "$SHA256" --save-to selected
tu verify-products selected --trace "$SCORE_ID"
sha256sum selected/products.json
```

Supply the original trusted digest. Record the new subset digest
separately for later verification. The same options work with
`--recipes` or `--benchmark NAME`. Selection uses the original
inventory, including its ordering, references and input links.
It cannot discover extra runs from the patch. Omit `--with-inputs`
to copy just the requested runs. Recorded references to other
runs may then point outside the copy.

Both transfers still need compatible inventories and stable top-level
membership. Conflicts in shared records stop recovery. Only selected
trees need to be available and verified, so a successful copy tells
you nothing about the health of omitted outputs. Use `restore-products`
when you need the complete original inventory. Keep `--link-runs`
separate from recovery.

#### Follow inputs in a saved copy

To follow an evaluation back to its training run and any base model,
save all current products with their recorded input IDs. On the receiving
machine, generate the guide alongside the copy.

```bash
tu products "$PROJECT" --save-to study --with-lineage
tu verify-products study --index
```

Open `study.html`, select **Benchmarks**, then follow **Subject model**.
An **Input** link gives its role and any named output. **Used by** returns
to consumers included here. The links follow exact run IDs. For example,
a new fit can replace an old one while a saved evaluation still refers to
the previous fit. In that case the old ID appears as **outside this copy**.
No missing products are copied automatically. Subsetting with
`select-products` preserves the records of the selected runs only.

This opt-in format is `tuldok_saved_products_v2`. It adds a top-level
`inputs` object keyed by each selected run ID. Its values are null for
scratch and adopted runs. For a committed run the value maps input keys
to objects with `reference`, `run_id` and `output` (null for the whole
product). The reserved key `{recipe}` identifies the benchmark subject's
model. An empty object means no recorded product inputs. Older readers
can use a separate default v1 export.

Tuldok checks the recorded links against each committed producer's
definition at export. Offline checks cover the supplied graph's structure
and the selected output bytes. Protect the inventory separately. These
links cannot authenticate a modified inventory, establish independent
fits or recover unrecorded dependencies, design parents or checkpoint
restores. Older exports alone cannot supply this history.

#### Recover recorded links for an older export

Use this when you have a complete v1 copy, the Git project including
the producing revisions, and a trusted list from `tu runs PROJECT --json`.
Keep the original list private. It can contain local paths, command
lines and environment details. For new studies use
[`products --with-lineage`](#follow-inputs-in-a-saved-copy) directly.

```bash
tu select-products saved --link-runs project runs.json --save-to linked --json
tu verify-products linked --index
```

The first command works offline. It checks every saved producer against
its own committed project ID, definition and declared inputs, verifies
the copied output trees and publishes a v2 inventory. For each product
it needs one successful, committed run with the exact ID, reference,
subject and revision. The run list may include other attempts. Run IDs
must be unique. Keep the original and destination separate. Choose a
fresh destination outside the Git checkout and local product storage
with enough space for **all** trees including private datasets.

Use a regular JSON file of at most 16 MiB. Reports that omit `scratch`
or `inputs`, scratch runs, adopted files and links to runs outside the
copy cannot establish the complete history required here. Supply the
original full history and export if available. Never invent missing
links from names. This mode takes no `--run`, `--recipes` or
`--with-inputs`. Select a subset from the new copy afterwards.

The JSON receipt has format `tuldok_linked_runs_v1`. It includes
`inventory` and three SHA-256 digests. Keep `source_sha256` for the
original products.json, `history_sha256` for the supplied list and
`inventory_sha256` for the new products.json. The command copies
only the links from the run list. It cannot authenticate the records,
recover unrecorded inputs or restore a training database. A failed
check exits 1 without a receipt. If copying has started, inspect the
incomplete directory and retry with a new destination.

#### Trace a saved result offline

If a score looks wrong, take its evaluation run ID from the comparison
report. For a [copy with recorded inputs](#follow-inputs-in-a-saved-copy)
you can check the result, model and upstream data together. No project
store, Git checkout or new inference is needed.

```sh
tu verify-products study --trace "$EVALUATION_RUN"
tu verify-products study --trace "$EVALUATION_RUN" --json
tu verify-products study --trace "$BASELINE_RUN" --trace "$CANDIDATE_RUN" --json
```

Choose a unique reference or at least six leading characters of a
run ID. Use the ID to distinguish subjects of the same benchmark.
Read `{recipe}` for the evaluated model. Follow the IDs under each
run to its inputs, including their named outputs. A shared dataset
is checked once, even when both training and evaluation used it.

Repeat `--trace` for up to 256 distinct runs. With multiple selections,
JSON includes the full IDs in `roots` in request order. The shared
inputs appear once. With one selection, JSON still uses `root`.

To follow every saved evaluation of one benchmark, give its name.
For example, for `benchmarks/test` in a trusted lineage export, set
`DIGEST` to the independently recorded SHA-256 of products.json
shown under Saved results in Map.

```sh
tu verify-products study --trace-benchmark test --expect-inventory "$DIGEST" --json
```

The report lists 1–256 evaluation IDs in inventory order in `roots`,
even for a single subject. Shared inputs appear once. A missing
benchmark or more than 256 saved subjects stops the request. For
a subset, use explicit `--trace` selectors. The optional
`--expect-inventory` applies only to `--trace-benchmark` and checks the
exact manifest bytes before reading outputs and again before reporting.
Use a lowercase 64-character digest. Without it, this command trusts
the inventory in the supplied directory. An export can contain a subset
of the original study. The trace describes only the subjects saved there.

This checks inventory structure and membership across the copy,
then verifies the complete output trees of the selected run and every
recorded upstream run. Unrelated payloads stay unchecked. Keep the
copy stable. Missing upstream runs, unavailable scratch or adopted
history, a changed selected tree or an inventory change detected on
reread stop the command with exit 1 and no partial report. A newer
fit of the same recipe cannot fill a missing run ID. Use the original
complete export. A v1 copy lacks these links.

Treat the inventory as a trusted record. Checking the bytes against
it cannot prove that links were recorded honestly or reveal dependencies
the script never declared. See the [Python result](script-v1.md#trace-a-saved-result).

#### Did the scores use different fits?

Use a trusted stationary export with lineage. Supply a second copy
from the same project to compare a replay. Either export may contain
a subset of subjects. Each must have 1–256 scores for the named
benchmark and the complete recorded inputs of those scores.

```sh
tu audit-benchmark study test
tu audit-benchmark study test --against replay --fit-file probe.safetensors \
  --expect-inventory "$FIRST" --expect-against "$SECOND" --json
```

The optional pins are the independently recorded SHA-256 values of
the two products.json files. Check both before trusting the inventory
links. Each subject label starts with the export number. The audit
verifies all selected outputs and their dependencies. It checks both
inventories again after reading the products. Unrelated output bytes
are outside its scope. Missing inputs, conflicting records for the
same selected run and verification failures yield no report.

A repeated evaluation ID counts as one evaluation. A shared fit has
several distinct evaluations. Identical trees across distinct run IDs
are reported separately. For example, different training logs can
produce different trees even if a selected weights file matches.
The optional fit file must be a regular file at the same relative
path in every subject fit. File equality includes headers and metadata.

Evaluation and fit input roles are grouped separately by input name,
producer tree digest and output key. A missing role is explicit.
Check the original run links in JSON before inferring provenance.
These checks cannot determine sample independence, matching Git
declarations or the validity of a scientific claim.

#### Check individual file origins

Use this when copying a few weights into a new script. Keep the export
stable. Each selector is a unique full reference or at least six leading
characters of a saved run ID. Use a longer ID if the selection is ambiguous.

```sh
tu verify-products saved --file recipes/direct-s203 probe.safetensors --file recipes/jepa-s203 probe.safetensors --json
```

This checks the inventory and directory membership, then verifies
every byte in each selected output tree once. It returns only requested
file hashes and leaves other runs' contents unchecked. A missing file,
a changed sibling in a selected tree or changed inventory during the
walk prevents a report. Omit all file choices for full verification.
The offline index requires a full check. See the [Python contract](script-v1.md#verify-files-in-a-saved-export).

#### Take selected saved runs to a new analysis

To refit a readout on frozen models, copy all the saved recipe
outputs or name specific runs. No live project or database is needed.

```bash
tu select-products saved --recipes --save-to frozen
tu select-products saved --benchmark coasting --with-inputs --save-to steering
tu select-products saved --run recipes/direct-s203 --run recipes/jepa-s203 --save-to pair
tu verify-products pair --index
```

```python
from tuldok_project import v1
inventory = v1.select_saved_products("saved", "frozen", recipes=True)
pair = v1.select_saved_products("saved", "pair", runs=["recipes/direct-s203", "recipes/jepa-s203"])
```

Use one interface per new directory. Each selector is a full reference
matching one product or a unique run ID prefix of at least six hexadecimal
characters. Repeat `--run` for more runs. Empty, duplicate and
ambiguous selections fail. To take all saved subjects of one benchmark,
use `--benchmark coasting` or `--benchmark benchmarks/coasting`.
This selects exact matches in inventory order. The copy may contain
only part of the original study if the export was incomplete. To take
individual subjects, use their run IDs.

The recipe shortcut includes scratch and adopted
outputs and preserves their flags. It includes all files in those
runs, even hidden or private ones. By default, only selected runs
are copied. The links in a lineage export can point outside that copy.

To take the underlying models and data with you, start from an export
made with `--with-lineage`. Check space and permissions before sharing.
A single score can bring along an entire private dataset, including
hidden files and other outputs of each recorded producer.

```sh
tu select-products saved --run "$BASELINE_RUN" --run "$CANDIDATE_RUN" --with-inputs --save-to comparison
tu verify-products comparison --trace "$BASELINE_RUN" --trace "$CANDIDATE_RUN"
```

You can also combine `--recipes` with `--with-inputs`. Each required
run must have a recorded input history. Scratch or adopted runs and
missing dependencies stop the copy. Shared runs are included once.

Keep the source stable and choose a new private directory outside the
saved copy and local product storage. The command checks the inventory
and directory membership, verifies the selected copies against the
recorded tree digests and rechecks source metadata before publishing.
It does not check unselected payloads. Use `verify-products` on the
original to check every output. Inspect incomplete copies and retry
in a fresh directory. The new inventory preserves project and run IDs,
commits, subjects and digests. Python and CLI `--json` return that
inventory. As with other saved products, protect the inventory and
keep the complete project separately for reproduction.

When preparing an export or selecting a subset, Tuldok may copy
and check independent files of at least 1 MiB concurrently. It uses
up to three transfer workers when CPU affinity allows, with serial
copying on one CPU. Small files stay on the calling thread. Expect
the same space requirement for a full independent copy. Workers read
back the destination. After all batches finish, Tuldok checks every
copied file, empty directory and run against the requested inventory.
Keep the new directory unchanged until the command finishes.
An interruption can leave several files in progress. A directory
without `products.json` is incomplete.

#### Carry saved products through Git

Git omits empty directories. Tuldok includes them in each output's
digest. If you choose to transfer saved outputs through a private Git
repository, record the empty directories before committing the copy.

```sh
tu verify-products saved --layout
git add saved saved.layout.json
git status --short
```

Inspect what you are sharing, including private outputs and filenames.
Include every file. Check ignored files, size limits and any filters
that could transform bytes. Commit the directory and its layout together.
In the recipient checkout, use a fresh destination with enough space
for another complete copy.

```sh
tu restore-products saved --save-to ../restored
tu verify-products ../restored
```

The first command reconstructs the recorded empty directories in the
new copy, checks every output and publishes the original inventory
last. It leaves the checkout unchanged. An interrupted or refused copy
can occupy disk space. Inspect it and use a fresh destination to retry.
If any file changed or went missing, recover the complete original.
Verify the provenance of the inventory separately.

Both commands work offline and return the inventory with `--json`.
The layout is a private sibling named `DIRECTORY.layout.json` and
requires a filesystem that supports hard links. An existing layout
or destination is never replaced. `--layout` verifies the whole export
and cannot be combined with `--file` or `--index`. The layout format
`tuldok_product_layout_v1` records `inventory_sha256` over the exact
`products.json` bytes and a sorted `empty` array of paths starting
with run IDs. Limits are 16 MiB, 50,000 empty directories and 100,000
total path components. A complete archive preserving directory entries
also works without this extra file.

#### Command examples

In these examples `FOLDER` is a committed copy of Tuldok's test project
`tests/fixtures/tuldok_project/buildable`, whose environment is connected to
Tuldok's own `.venv/bin/python`. `LOCAL` is the project's local home and
`VENV` that `.venv`.

```
$ .venv/bin/python -m tuldok_project build FOLDER benchmarks/score --yes
3 steps to build, 0 to set up, 0 blocked, 1 ready: benchmarks/score can be
built.

#  action  gpu  disk     time    reference
1  ready   -    -        -       environments/test-python
2  build   -    0.01 GB  0.05 h  datasets/numbers
                                   in environments/test-python
3  build   -    ?        ?       recipes/fit-a
                                   data: datasets/numbers (data)
                                   in environments/test-python
4  build   -    ?        ?       benchmarks/score
                                   data: datasets/numbers (data)
                                   in environments/test-python
                                   runs 2 subjects

To build: 3 steps, 0 on a GPU.
Disk: 0.01 GB declared; 2 of 3 declare none.
Time: 0.05 h declared; 2 of 3 declare none.
Totals use declared figures only.
start  datasets/numbers  run 8064e90ac31441bfb72ae1a892fde0b8
end    datasets/numbers  run 8064e90ac31441bfb72ae1a892fde0b8  succeeded  0.0 s
start  recipes/fit-a  run a14415f556a645d8aa209af956504b82
end    recipes/fit-a  run a14415f556a645d8aa209af956504b82  succeeded  0.0 s
start  benchmarks/score fit-a  run aeef824dfaad4c9eb0d95bc684738444
end    benchmarks/score fit-a  run aeef824dfaad4c9eb0d95bc684738444  succeeded  0.0 s
start  benchmarks/score zero  run 9916ff56c61e471b840157155b4bdf83
end    benchmarks/score zero  run 9916ff56c61e471b840157155b4bdf83  succeeded  0.0 s
Done: 4 runs succeeded, 0 already built.
$ .venv/bin/python -m tuldok_project runs FOLDER
run                               reference         subject  state      started           seconds
9916ff56c61e471b840157155b4bdf83  benchmarks/score  zero     succeeded  2026-11-12 01:26  0.0 s
aeef824dfaad4c9eb0d95bc684738444  benchmarks/score  fit-a    succeeded  2026-11-12 01:26  0.0 s
a14415f556a645d8aa209af956504b82  recipes/fit-a     -        succeeded  2026-11-12 01:26  0.0 s
8064e90ac31441bfb72ae1a892fde0b8  datasets/numbers  -        succeeded  2026-11-12 01:26  0.0 s
$ .venv/bin/python -m tuldok_project products FOLDER
reference         subject  run                               size   scratch  directory
benchmarks/score  fit-a    aeef824dfaad4c9eb0d95bc684738444  955 B  -        LOCAL/runs/aeef824dfaad4c9eb0d95bc684738444/output
benchmarks/score  zero     9916ff56c61e471b840157155b4bdf83  910 B  -        LOCAL/runs/9916ff56c61e471b840157155b4bdf83/output
datasets/numbers  -        8064e90ac31441bfb72ae1a892fde0b8  74 B   -        LOCAL/runs/8064e90ac31441bfb72ae1a892fde0b8/output
recipes/fit-a     -        a14415f556a645d8aa209af956504b82  66 B   -        LOCAL/runs/a14415f556a645d8aa209af956504b82/output
$ .venv/bin/python -m tuldok_project run FOLDER a14415
run             a14415f556a645d8aa209af956504b82
reference       recipes/fit-a
subject         -
state           succeeded
plan            e7bf709a3f2f44b9a743401873dc34ae
code            commit 51eb0263cdd0, from its snapshot
environment     environments/test-python  VENV/bin/python
command         VENV/bin/python train.py --data LOCAL/runs/8064e90ac31441bfb72ae1a892fde0b8/output/numbers.json --settings LOCAL/code/51eb0263cdd0954fd47e700e718043887939d6c7/code/settings/fit-a.json --out LOCAL/runs/a14415f556a645d8aa209af956504b82/output
directory       LOCAL/runs/a14415f556a645d8aa209af956504b82
builder         process 1362748
queued          2026-11-12 01:26:54
started         2026-11-12 01:26:54
finished        2026-11-12 01:26:54
exit status     0
seconds         0.0 s
size            532 B
strays          0
input data      datasets/numbers (data), run 8064e90ac31441bfb72ae1a892fde0b8
product         LOCAL/runs/a14415f556a645d8aa209af956504b82/output
output weights  weights.json  weights  66 B
progress        fit 4 of 4 (100%)  guess=-0.1727
$ .venv/bin/python -m tuldok_project progress FOLDER a14415
run        a14415f556a645d8aa209af956504b82
reference  recipes/fit-a
state      succeeded
progress   fit 4 of 4 (100%)  guess=-0.1727
stdout.log: 466 B:
  {"format": "tuldok_progress_v1", "stage": "fit", "completed": 1, "total": 4, "metrics": {"guess": -0.09211366666666666}}
  {"format": "tuldok_progress_v1", "stage": "fit", "completed": 2, "total": 4, "metrics": {"guess": -0.1381705}}
  {"format": "tuldok_progress_v1", "stage": "fit", "completed": 3, "total": 4, "metrics": {"guess": -0.16119891666666666}}
  {"format": "tuldok_progress_v1", "stage": "fit", "completed": 4, "total": 4, "metrics": {"guess": -0.172713125}}
stderr.log: empty
```

The command line in `run` is quoted so it can be pasted into a shell. The
progress event is the last complete line of standard output, within the last
8 KiB, that is exactly one JSON object of this form, at most 4,096 bytes:

```json
{"format": "tuldok_progress_v1", "stage": "fit", "completed": 3, "total": 4, "metrics": {"guess": -0.16}}
```

`stage` and each metric name match `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`;
`completed` and `total` are whole numbers with `0 <= completed <= total <=
1000000`; `metrics` holds up to eight finite numbers. Any other line is just
output. Invalid bytes in a log are shown replaced, and control characters
other than tab and newline are left out.
`run --json` prints every column of the run's row, including the definition
text and the environment it ran with, plus `product`, `builder_alive` and
`event`.

While a build runs in another terminal, `progress --follow` prints the run's
first line, then each new line of the logs as it is written (`out` for
standard output, `err` for standard error), a `progress` line when the event
changes, and a last line when the run ends:

```
$ .venv/bin/python -m tuldok_project progress FOLDER 3b4a4509 --follow
run 3b4a45097c0f44b3a651763d599289aa  recipes/fit-a  running
out  {"format": "tuldok_progress_v1", "stage": "fit", "completed": 1, "total": 4, "metrics": {"guess": -0.09211366666666666}}
out  {"format": "tuldok_progress_v1", "stage": "fit", "completed": 2, "total": 4, "metrics": {"guess": -0.1381705}}
out  {"format": "tuldok_progress_v1", "stage": "fit", "completed": 3, "total": 4, "metrics": {"guess": -0.16119891666666666}}
out  {"format": "tuldok_progress_v1", "stage": "fit", "completed": 4, "total": 4, "metrics": {"guess": -0.172713125}}
progress  fit 4 of 4 (100%)  guess=-0.1727
Run 3b4a45097c0f44b3a651763d599289aa ended succeeded after 4.3 s.
$ .venv/bin/python -m tuldok_project stop FOLDER 3b4a4509
Run 3b4a45097c0f44b3a651763d599289aa (recipes/fit-a) is still being run by its build (process 1365836); use cancel to stop it.
```

(`stop` above was run while the build was still going.) Cancelling a running
build, and what the build prints:

```
$ .venv/bin/python -m tuldok_project cancel FOLDER 4cc81737
Asked run 4cc81737b8b04686942a24d60e39c9bc (recipes/fit-a) to stop: its build stops it within a second or so and records it as cancelled.
```

```
start  recipes/fit-a  run 4cc81737b8b04686942a24d60e39c9bc
end    recipes/fit-a  run 4cc81737b8b04686942a24d60e39c9bc  cancelled  1.1 s
       It was cancelled.
Stopped: recipes/fit-a did not succeed; later steps were not run.
```

```
$ .venv/bin/python -m tuldok_project cancel FOLDER 4cc81737
Run 4cc81737b8b04686942a24d60e39c9bc (recipes/fit-a) is cancelled; only a queued or running run can be cancelled.
```

After the build running `48856079` was killed with `SIGKILL`:

```
$ .venv/bin/python -m tuldok_project stop FOLDER 48856079
No process of the run was left running: run 48856079a1694a8391a8083fafe7fbb1 (recipes/fit-a).
It was running; it is now unknown, and is never restarted.
```

### Tensor storage by phase

Use [the memory example](../../examples/work-budget/README.md#inspect-storage-at-four-phases)
to inspect one representative update. With
`tuldok_log.MemoryMeter(model, optimizer)` as a context manager, call
`memory.sample(phase, inputs=..., activations=..., temporary=...)` when
the tensors of interest are live. Pass individual tensors, dictionary
values, lists or tuples. Names must start with an ASCII letter or digit
and contain at most 48 ASCII letters, digits, periods, underscores or
hyphens. The optional optimizer and three optional keyword arguments
allow a partial observation. Values of null mean unreported. A measured
zero means no additional bytes were attributed to that category.

Each snapshot counts [PyTorch backing storage](https://docs.pytorch.org/docs/2.12/storage.html)
on each observed device. A view can keep a much larger storage alive.
The helper counts the union of the selected address ranges, including
partially overlapping allocations. It assigns each byte to the first
applicable category in this order.

| Field | Selected tensors |
| --- | --- |
| `weights_bytes` | All module parameters, including frozen weights |
| `buffers_bytes` | Registered module buffers |
| `gradients_bytes` | Currently present parameter gradients |
| `optimizer_bytes` | Tensors reachable through values of `optimizer.state` |
| `inputs_bytes` | Inputs supplied to the snapshot |
| `activations_bytes` | Activations supplied to the snapshot |
| `temporary_bytes` | Temporary tensors supplied to the snapshot |

`tensor_bytes` sums the attributed bytes at that instant. The trainer
keeps storage addresses and tensor contents out of the report.
Each phase reads the current storage again, including any replaced
gradients or optimizer tensors. The meter keeps only the resulting
counts between samples. For frequent sampling, [measure the cost on
your own workload](../plans/single-computer-ai-research/g36-storage-census.md).
Only dense strided CPU and CUDA tensors with accessible
storage are supported. Unsupported tensors such as sparse, nested,
uninitialized or meta tensors increment `skipped_tensors` for the phase.
The counts then describe only the measurable subset. The traversal
visits mapping values and list or tuple items, ignoring scalar
metadata. It keeps visited containers alive until it finishes the
current category. This prevents [temporary wrappers around different
tensors](../plans/single-computer-ai-research/g44-phase-inspection.md)
from being mistaken for a cycle. Keep the tensors themselves live
throughout the snapshot. Pass tensors from other custom objects
explicitly. The walk stops with an error above 200,000 visited nodes
or depth 64.

For CUDA tensors the helper can read the existing
[PyTorch allocator counters](https://docs.pytorch.org/docs/2.12/generated/torch.cuda.memory.memory_stats.html).
`allocator` is null on CPU or if the counters are unavailable. Otherwise
it contains `allocated_bytes`, `reserved_bytes`, `peak_allocated_bytes`
and `peak_reserved_bytes`. Peaks cover the process on that device since
initialization or the caller's last reset. The helper reads all four
values from one snapshot on each initialized device. It uses PyTorch's
nested statistics when available to [avoid formatting unrelated
pools](../plans/single-computer-ai-research/g37-allocator.md). A failed
read leaves the counters unavailable for that phase. Collection leaves
the counters intact. [Reserved memory includes allocator caching](https://docs.pytorch.org/docs/2.12/notes/cuda.html#memory-management).
Avoid adding these overlapping figures to the tensor totals or the
[device monitor's readings](#gpu-memory-checks).

No hooks intercept autograd. Hidden saved tensors, workspace allocations,
unregistered optimizer internals and short-lived allocations between
snapshots can be missing. Avoid interpreting a snapshot as the full
device requirement. For a consistent observation, sample from the
training thread when other threads are not changing the selected state.

**Private record.** The context publishes completed samples once on
exit, including on a Python exception. Without the context, call
`memory.publish()` explicitly. An abrupt process death before publication
can leave the measurement unavailable. A published observation on failure
describes only the phases reached. It cannot make a failed run usable as
a forecast or a model product.

The trainer writes one UTF-8 JSON object of at most 64 KiB to
`TULDOK_MEMORY_REPORT`, beside the output directory. Use
`format: tuldok_memory_v1` and a `samples` array of 1 to 16 entries.
Each entry contains `phase`, `skipped_tensors` and `devices`. A device
map has at most four entries keyed by `cpu` or `cuda:N` with a one to
three digit logical index. Each entry contains the seven category
fields above, `tensor_bytes` and `allocator`. Counts are nonnegative
integers of at most 53 bits. Duplicate keys, inconsistent sums, missing
fields, unknown fields, links and nonregular files are rejected.

On command exit, Tuldok stores the validated `memory_report` in local
run history. Later changes to the file have no effect. Malformed data
gives `{"status":"invalid"}` without invalidating a successful model.
Missing data omits the field. Inspect `tu run PROJECT RUN --json`,
choose a phase in the workspace run drawer, or compare reports alongside
[training budgets](#measured-training-budgets) for timed pilots.

### Budget a complete benchmark repeat

Choose a run ID from any subject of a completed benchmark. To
forecast the cost of repeating every subject with two CPU workers
and later compare that estimate with a separate build, use

```sh
tu budget PROJECT PILOT_RUN --evaluation-jobs 2 --hours 1
tu budget PROJECT PILOT_RUN --evaluation-jobs 2 --hours 1 --actual REPEAT_RUN --json
```

This reads local history, including superseded runs. It does not
inspect the current plan, run code, authorize work or decide which
subjects need rebuilding. Supply one pilot, 1 to 4 workers (1 for
a GPU benchmark), optional hours and an optional actual run. Omit
training options. Both panels must include exactly one successful
committed run for each declared subject in the same respective
build, with saved timing, source records, environment and byte
counts. The limit is 4,096 subjects.

The estimate groups subjects in their original definition order.
Each group waits for its slowest member. The forecast sums these
maxima using pilot start-to-finish durations. Compare the median
and slowest group before trusting a single pilot. The repeat count
rounds down and considers time alone. Check free disk separately.
Bytes cover recorded outputs of one evaluation panel, excluding
reused fits, temporary files, database and backups.

An actual panel must match the benchmark, definition, recorded
environment (apart from the snapshot commit) and per-subject input
links. Its recorded intervals must overlap within each parallel group
and stay separate between groups. Observed time spans first start to
last finish, including gaps. Both measures exclude outer build setup.
Forecast minus actual is positive for an overestimate. Review any
source changes before attributing a difference to performance.

The [Python report](script-v1.md#budget-a-complete-benchmark-repeat)
estimates one scenario. Machine load, device, changed code and
contention at different worker counts can change the answer.
See the [steering measurements](../plans/single-computer-ai-research/g43-evaluation-budget.md).

### Measured training budgets

Use `tu budget PROJECT RUN... --hours 8 --units 1000000 --json` or
`tuldok_project.v1.budget(directory, runs, hours=8, units=1000000)`.
Both use the project's local run history and return `tuldok_budget_v1`.
Neither launches work. Supply 1 to 16 distinct successful run IDs or
unambiguous prefixes. All must have recorded the same workload name
and unit. The table preserves the order of runs. It displays variation
in batch size, context length and precision where reported. A workload
name is a trainer declaration. Check data, model code, device and other
conditions before interpreting a comparison.

**Train workspace.** Open a successful measured run and expand
**Compare training budgets**. The open run is the pilot. Choose
**Add pilot** for each alternative. Estimate capacity in a time window,
set a work target, or match estimated training FLOPs. **Update estimate**
reads saved measurements. It never starts a job. Bars compare estimated
work at the selected duration. A result within time can still exceed
available memory or disk space. The sampled GPU peak can miss short
allocations. Keep desktop headroom.

Use **Download forecast JSON** before training a longer run. This saves
the same forecast as the CLI for the same arguments, including the run
IDs and any memory reports. **Check against a run** compares the
open pilot with the selected observation by default. For several
identical trials, select **Use the median of 3 to 16 matching pilots**
and add the other pilots. The check projects to the observed
work count afresh. Compare those predictions with your saved file.
Changing a control clears the previous estimate and download.

The read-only `project.training_budget` operation requires `inspect`.
Supply `runs` as 1 to 16 distinct full run IDs. Optional `hours`,
`units`, `checkpoint_every`, `actual`, `repeats`, `step_setting`, `flops` and `verify` follow
the CLI rules. Supply full IDs for `actual` and `verify`. For the wire
operation only, supply `flops` as a positive decimal string of up to
40 digits with no leading zeros. The response contains `forecast`,
`candidates` and `truncated`. The forecast is the CLI JSON object.
Candidates are up to 64 other successful measured runs of the same
workload and unit, newest queued first, excluding the selected pilots.
These are choices for comparison. They can have different settings.
Each gives its run ID, reference, device, batch size, context length,
precision and measured unit count. If `truncated` is true, use the
full ID to select an older run.

When measured pilots differ in input runs, environment, thread limits,
device selection, timing, phase schedule or checkpoint selection, the
forecast includes a `differences` list naming the changed controls.
It omits environment values. Matching names or controls cannot prove
that the trainer, external data, hardware and host load were identical.

**Recording work.** The standard-library helper `tuldok_log.WorkMeter`
times a contiguous window with a monotonic clock. Enter `meter.step()`
before fetching input. Call `step.compute(units)` exactly once when input
is ready. Exit the step after computation. The initial synchronization
callback precedes the clock and each end synchronization counts toward
compute. Input wait measures time to supply a batch to the trainer,
including any work before the boundary. Compute measures elapsed time
in the rest of the block. Gaps between steps count toward the window.
The helper refuses to report a partially completed step.

Call `meter.publish()` once from one writer after the last measured step.
It returns the summary outside Tuldok too. Under Tuldok it publishes a
complete file without replacing an existing measurement. The private
file lives beside the output directory so timings never enter the
product digest. The [example](../../examples/work-budget/README.md)
shows an ordinary script. Other trainers can write the same JSON to
`TULDOK_WORK_REPORT` before exiting.

| Required key | Value |
| --- | --- |
| `format` | `tuldok_work_v1` |
| `workload`, `unit` | Short identifiers, such as `toy-decoder` and `tokens` |
| `precision` | Short identifier or null |
| `batch_size`, `context_length` | Positive integers or null |
| `timing` | `host` or `synchronized` |
| `steps`, `units` | Positive counts. At least one unit per measured step |
| `elapsed_ns`, `compute_ns`, `data_wait_ns` | Integer nanoseconds. Only input wait may be zero. Wait plus compute cannot exceed elapsed time |

Identifiers use 1 to 64 ASCII letters, digits, periods, underscores or
hyphens and start with a letter or digit. Integers must fit in 53 bits.
The report is one UTF-8 object with exactly those keys, at most 4096 bytes
in a regular file without links. On success the builder checks the window
against command duration with 0.5 ms rounding tolerance. It stores the
observation and total logical bytes of the output tree with the run.
Later changes to the private file cannot change the recorded measurement.
No report gives no `work_report` key. A malformed report gives status
`invalid`. GPU allocations require `synchronized` timing or receive
`unsynchronized`. Neither status blocks valid model outputs or yields
a forecast. Device labels reflect the GPU request. Tuldok cannot verify
the trainer's units, placement, synchronization or time boundaries.

**Time outside training.** Use `OverheadTimer` to find out which costs
might change on the next launch. Wrap tasks that finish before the first
step or begin after the last step and any scheduled work.

```python
from tuldok_log import OverheadTimer, WorkMeter

timer = OverheadTimer()
with timer.measure("setup"):
    model = make_model()
with timer.measure("warmup"):
    warm_up(model)
meter = WorkMeter("decoder", "tokens")
for _ in range(steps):
    with meter.step() as step:
        batch = next(batches)
        step.compute(batch.numel())
        update(model, batch)
with timer.measure("save"):
    save(model)
meter.publish(overhead=timer)
```

This CPU example counts the fetch as input wait. For asynchronous
work pass a device
synchronization callback to `measure(..., synchronize=...)` and to
`WorkMeter`. The timer calls it before starting and before stopping the
clock. Use one writer and one to eight distinct identifier names. Avoid
nesting. Discard the timer if a task fails. Publication checks for overlap
with the entire training window, including gaps between updates.

With the timer, `publish` returns and writes a `tuldok_work_profile_v1`
object with exactly `format`, `window` (the ordinary v1 through v5 report)
and `sections_ns` (names to nonnegative integer nanoseconds). The 4096-byte
limit covers the entire object. Checkpoint windows and `summary()` stay
unchanged. Handwritten durations are trainer declarations. The launcher
checks that the window and all sections together fit the command time
within 0.5 ms. An overclaim beyond that allowance invalidates the report.

`tu run`, the workspace and `tu budget` display the breakdown. The saved
work report and budget rows, including observed runs, carry an optional
`overhead` object with `sections_ns`, `unassigned_ns` and `rounding_ns`.
Subtract the window and sections from the rounded command duration.
A positive balance is unassigned. A negative balance is reported as a
positive rounding magnitude. Unassigned time can include interpreter
startup, shutdown and unmeasured work. The forecast charges the original
outside time once regardless of how much the timer covers.

**Forecast model.** A measured report contains the original `window`,
the requested `device`, `units_per_second`, `outside_ns`, `output_bytes`
and `overnight_units`. Rate is units divided by the entire window.
Time outside the measurement is the command duration less the window,
floored at zero. Each projection includes this cost once. It excludes
queueing, environment checks and any time beyond the managed command.

- `budget_units` is the whole number of units that fit at that rate after
  outside time, floored at zero. Hours default to eight and can range
  from one second to 8760 hours. No adjustment is made for batch granularity.
- With a positive integer target, `target_seconds` adds outside time to
  target divided by rate. `target_fits` checks that target against the
  exact projected count. A target can fit even when the capacity exceeds
  53 bits and `budget_units` is null. An unmeasured scheduled phase
  still leaves the deadline result unknown. No deadline or device setting changes.
- Compare those hours with each pilot's **launch limits**. For example,
  a four-minute target fits in an eight-hour budget, but a trial with
  a 60-second wall limit can stop early. Check the next command's
  `run.resources.wall_hours` and `disk_gb` before approval.
  The `pilot_limits` object uses the saved pilot definition with current
  launcher defaults (24 hours and 50 decimal GB for omitted limits).
  Editing the working file leaves the saved definition unchanged.
  Older forecasts can omit this object.
  - `wall_seconds` and `disk_bytes` give the stopping thresholds.
    `wall_units` estimates work at the wall cutoff with the same
    overhead and schedule rules as `budget_units`. Use the smaller
    capacity when both constraints apply. `target_fits_wall` checks
    just the wall limit. The original `target_fits` and repeat count
    still check the requested hours. Unavailable estimates and absent
    targets give null for the corresponding checks. Counts beyond
    53 bits are omitted as null. Wall limits beyond that many seconds
    have no capacity projection.
  - For recipes with a scheduled checkpoint stop, `checkpoint_stop`
    reports the request time from launch in `seconds`, estimated
    `units` before the request, and `target_fits` at that time.
    Missing estimates or targets give null. Allow for one more update
    and a complete save. The estimate assumes trainer participation
    and does not measure an unscheduled save.
  - `scheduled_output_exceeds_disk` compares scheduled retained output
    at the target (or at the requested hours when no target was given)
    with the disk threshold. Without a scheduled size it is null.
    Even a false result leaves temporary files, settings, logs outside
    the product and free space to check. The launcher monitors the
    entire run directory.
  - For rotating phases, `rotation_exceeds_disk` also includes a
    [replacement allowance](#checkpoints-that-rotate-or-skip-the-last-update).
    It uses the same target or time budget and is null when the
    estimate is unavailable. Neither check changes the launch limits.
- `fixed_output_bytes` repeats the observed total. `linear_output_bytes`
  scales it by target divided by measured units, rounding up.
  `budget_linear_output_bytes` uses the time budget's projected count.
  These are scenarios. Neither estimates peak temporary disk use.
  Missing targets and projections exceeding safe integer counts give
  null for the corresponding fields.
- With `--actual RUN` or `actual=run_id`, give one pilot by default and a
  separate observed run. Batch, context, precision, workload, unit, timing,
  recorded environment, input runs, checkpoint selection, GPU request
  and visibility mask must match. The recorded `OMP_NUM_THREADS`,
  `MKL_NUM_THREADS` and `OPENBLAS_NUM_THREADS` overrides must also
  match, including absence. The same controls apply to FLOP verification.
  The target defaults to the observed count and must agree if supplied.
  Errors are predicted minus observed, in seconds and bytes. Negative
  values mean underestimation. Save the original JSON before the test
  to distinguish a prospective forecast from a retrospective calculation.
  `time_error_fraction` divides the signed error by observed command
  seconds, with null for zero duration. `window_error_seconds` covers
  the measured work, including data waits and scheduled tasks.
  `outside_error_seconds` covers the rest of the command, including
  warmup, final output and up to half a millisecond of clock rounding.
  The two terms add to `time_error_seconds`. A positive error in one
  can cancel a negative error in the other. Older reports can lack
  these three fields.

  To see where a forecast missed, open **Where the time estimate
  differed** in Train after checking against a run. In JSON, look
  under `actual.window_breakdown` or the `window_breakdown` of each
  `verified` run in a FLOP comparison. Each row gives a `component`,
  `estimated_seconds`, `observed_seconds` and signed `error_seconds`.
  Older reports may omit the list.

  | Component | Measured interval |
  | --- | --- |
  | `data_wait` | From entering a step to the trainer calling `step.compute` |
  | `compute` | From that call through the end of the step, including requested synchronization |
  | `phase` | One row per scheduled task, identified by `phase` |
  | `other` | Time inside the window outside those intervals, including gaps between steps |

  The forecast scales each phase by its scheduled occurrences and
  other components by the ratio of work units. Repeat checks use the
  same middle total times and tie weights as the total error. The
  component errors sum to `window_error_seconds` up to floating-point
  rounding. Add `outside_error_seconds` once to recover the total.
  These are elapsed intervals. For example, a longer compute interval
  can include waiting for a busy CPU. The [decoder replay](../plans/single-computer-ai-research/g49-forecast-errors.md)
  shows how two large errors can cancel.

- With `--repeats`, Python `repeats=True` or JSON `"repeats": true`,
  supply 3 to 16 distinct fresh pilots and a work target or an observation.
  This mode excludes FLOP ceilings. Repeat the same command and run definition,
  measured steps and work count, training cost and schedule. Keep recorded
  sources, settings, dependencies, inputs and environment fixed across all
  runs. The observation can use a different command to extend the run.
  Check that only the intended duration changed. The `repeats` object gives
  minimum, median and maximum projected seconds and counts projections
  confirmed to fit within the time limit. It describes the selected pilots
  and gives no statistical coverage guarantee. The observed errors use
  median predictions for elapsed time and each available output scenario.
  The timing breakdown takes the outside cost at the middle total time,
  averaging across pilots tied there. For an even number of pilots,
  it averages those costs at the two middle times. This preserves the
  median total even when the fastest trainer has the slowest startup.
- If a recipe changes duration through an inline setting, supply
  `--repeats --step-setting steps` or `repeats=True, step_setting="steps"`
  in Python. In the workspace enter the key under **Recipe setting for
  measured steps**. Use the exact top-level name of the setting that counts
  measured steps, excluding warmup. Supply it for both the forecast and
  the check. The accepted name appears in `repeats.step_setting`.
  The command must pass `{settings}` as its own argument. The recorded
  definition and the actual settings file must both contain that integer
  and it must agree with the training window for every run. The observation
  can change just this value. Command arguments, other settings, dependencies
  and runtime controls must still match. Changes to an external settings
  file or a separate exact-settings dependency digest are refused. The
  key declares intent. Tuldok cannot establish how the trainer uses it.
  See the [decoder comparison](../../examples/byte-decoder/README.md#budget-checkpoint-saves).

Rates can change with thermal state, sequence length, data availability,
validation frequency or checkpoint saves. Repeat short pilots and review
the observed errors before committing a long run.

#### Periodic validation and snapshots

If every measured step does the same number of work units, declare the
tasks that run after every N measured steps. For example, set
`schedule={"validation": 40, "snapshot": 100}` on `WorkMeter`. Start
counting at the first step of the window. After each step run each
task for which `meter.due(name)` is true, even on the last step.

```python
if meter.due("validation"):
    with meter.phase("validation") as phase:
        validate_model()
        phase.retain(0)
if meter.due("snapshot"):
    with meter.phase("snapshot") as phase:
        path = save_new_weights()
        phase.retain(path.stat().st_size)
```

Each phase includes end synchronization when supplied. The window
ends after the last step or its final scheduled phase. A missed task
prevents advancing or publishing. Nested phases and changing work
counts are errors. Count only new bytes retained in the final output
tree, once per phase occurrence. Use zero for no growth. Omit
`retain` when unsure. For rotating checkpoints in the output directory,
use the retention policy below. Budget scratch space and any separate
continuation store independently.

Scheduled windows have format `tuldok_work_v2` and the same fields as
v1 plus `phases`, a map of 1 to 8 short identifiers. Each value has
exactly these fields under the same file and integer limits.

| Field | Meaning |
| --- | --- |
| `every` | Positive whole interval in measured steps |
| `count` | Number of occurrences, equal to floor(steps / every) |
| `elapsed_ns` | Total duration, zero when unobserved and at least one nanosecond per occurrence otherwise |
| `retained_bytes` | Nonnegative total or null if unobserved or missing any retention reading |

Train and `tu run` show the observed counts and aggregate durations.
Compute, input wait and all phase times together cannot exceed the
window. Declared growth cannot exceed total output. The measured rate
still covers the whole window. The schedule changes the forecasts.

- Subtract the measured phase durations and scale the remaining time
  by steps. Add each mean phase duration for every occurrence through
  the final step. Count time outside the window once. Capacity is the
  largest complete step count that fits, expressed in units. Round
  positive targets **up** to a whole step, including for linear storage.
- For scheduled output, subtract all reported growth from the pilot's
  output size. Keep this remainder fixed. Add mean growth per occurrence
  times the projected count for each phase. Round the final total up
  to a byte. Any unknown retention makes scheduled storage unavailable.
- Each scheduled budget row adds `schedule` with `units_per_step`,
  `target_steps`, `budget_steps`, `target_output_bytes`,
  `budget_output_bytes`, the `unobserved` phase names and the per-phase
  `counts` for `target` and `budget`. Extend the pilot through every
  interval before relying on estimates. A missing occurrence makes
  duration, capacity, fit and scheduled storage null.
- `schedule.capacity` estimates the largest number of complete timed
  `steps` and corresponding `units` within both the requested hours and
  the pilot's wall and disk limits. `limit` is `hours` or `wall` for the
  shorter duration (hours wins ties), or `disk` when storage reduces
  that count. An earlier scheduled checkpoint request gives a
  `checkpoint` limit unless disk reduces the count further.
  `output_bytes` includes the [rotation allowance](#checkpoints-that-rotate-or-skip-the-last-update)
  at this capacity. It is null for zero steps or an oversized byte count.
  The whole estimate is null for missing costs or a unit count beyond
  53 bits. Older forecasts can omit it. A work or FLOP target stays
  separate. This estimate cannot change the requested study design.
  Check current free space, other runs and temporary files separately.
- Actual checks also require identical names, intervals and units per
  step. The pilot must have observed every phase. The optional
  `scheduled_output_error_bytes` uses the same signed convention.

#### Compare checkpoint intervals before training

Suppose a 48-update decoder saves at step 24. If training stops at
step 35, you would repeat 11 updates. Saving every eight updates would
leave three to repeat from step 32. Check how much this could add to
runtime and disk usage before changing the recipe.

In **Train → Compare training budgets**, select **Time for a work target**.
Use a single pilot and enter the target and optional comma-separated
intervals. To try the same comparison from the terminal on a counted
decoder pilot with 46 timed updates of 256 tokens each, run

```sh
tu budget PROJECT RUN --units 11776 --checkpoint-every 8 --checkpoint-every 12
```

Use `v1.budget(directory, [run], units=11776, checkpoint_every=[8, 12])`
or the same list in `project.training_budget`. Supply up to 16 positive
whole intervals and one work target. Omit repeats, actual, FLOPs and
verify. The forecast reads saved measurements and leaves the recipe
unchanged. Use an uninterrupted counted pilot with just one phase,
`checkpoint`, aligned to global updates, skipping the last save. It
must have measured a save. The pilot interval and each proposed
interval must exceed the warmup length.

The optional `checkpoint_intervals` list gives the pilot interval
first, then distinct alternatives in order. Compare the estimated
capacity for each interval with your target. In a [decoder example](../plans/single-computer-ai-research/g35-checkpoint-capacity.md),
a 76-second budget allowed 11,776 tokens with a save every 24 updates,
but only 11,008 with a save every eight updates. The pilot card and
`runs` list still describe the original schedule.

Each interval includes

- `every`, `saves`, `retained` and `last_save_step` (null for no saves).
- `max_replay_steps`, the largest number of completed updates at risk
  before a save or final publication. Count warmup once, starting
  from zero. Assume a blocking writer and readable prior saves. If
  training ends before the first save, all updates are at risk.
- `saving_seconds` for all saves at their pilot mean cost and
  `target_seconds` including that cost and fixed overhead once.
- `output_bytes` after retention and `with_rotation_bytes` allowing for
  a replacement. Unknown or unrepresentable sizes are null. Check
  available space separately, including temporary files, prior runs
  and any copy staged for continuation.
- `capacity` for that interval under the requested hours, pilot wall
  limit, optional checkpoint request and disk including rotation.
  It gives timed `steps`, `units`, limiting constraint `limit` and
  `output_bytes` at capacity. A zero capacity has no output estimate.
  Capacity is null if storage is unknown or the unit count is too large.
- `exceeded_limits` lists every known constraint the rounded target
  exceeds, in order of `hours`, `wall`, `checkpoint`, `disk`.
  `fits_limits` is false if any limit is exceeded, true if all checks
  pass and null if a missing check leaves the answer uncertain. A
  missing storage estimate cannot hide a deadline miss.

Capacity assumes a complete fit ending at that size and skips the
last periodic save. It does not predict the step reached during
interruption of a longer fit. Leave time and space for the final
checkpoint, shutdown and forecast error.

These estimates assume the same update costs and checkpoint sizes.
They exclude any crash, restart and replay time. A changed interval
can affect compatibility. Start a new fit to test it.

#### Checkpoints that rotate or skip the last update

Use `PhaseSchedule` for an interval aligned to the trainer's global
update number. The example begins after two warmup updates. It saves
at update 24 and skips update 48 because training ends there. At 96
total updates the same policy saves three times and keeps one payload.

```python
from tuldok_log import PhaseSchedule, WorkMeter

save = PhaseSchedule(24, offset=2, skip_last=True, keep_last=1)
meter = WorkMeter("decoder", "tokens", measured_steps=46,
                  schedule={"checkpoint": save})
for update in range(3, 49):
    with meter.step() as step:
        batch = next(batches)
        step.compute(batch.numel())
        train_step(batch)
    if meter.due("checkpoint"):
        with meter.phase("checkpoint") as phase:
            item = writer.save(update, write_state)
            phase.retain_total(item.size)
meter.publish()
```

The trainer owns deletion. Configure `writer` with the same retention
limit. `retain_total` reports the current live bytes belonging to this
phase after rotation. For multiple retained items, include them all.
The latest reading replaces earlier ones. Omit the reading when unknown.
Budgeting uses the mean size per retained item, capped at the declared
count. Time still includes every write. Temporary space for a new payload
before retiring the old one can be substantial. Scheduled output covers
final retained bytes only.

Check **Rotation reserve** in Train or `tu budget` before increasing
the number of saves. For example, a pilot that kept one 600 MB state
and 200 MB of other output used 800 MB. If the next run saves twice
and still keeps one state, allow another 600 MB for the incoming
state. The launcher can see both files before the writer retires the
first. Review the pilot's `disk_gb` and check available space on the
destination volume.

For schedules with a retention limit the JSON `schedule` adds
`target_rotation` and `budget_rotation`. For each horizon, consider
only phases projected to write more items than they keep. Reserve one
incoming item for the largest of these phases, using mean bytes per
retained item in the pilot. Phases run serially. Equal means choose
the first phase name in sorted order. Each object gives the `phase`,
`extra_bytes` rounded up and `output_bytes` including this allowance
plus the rounded scheduled output. A projection with no replacement
has a null phase and zero extra bytes. Unavailable storage inputs or
an absent horizon yield a null object. A total beyond the supported
integer range yields null `output_bytes`.

This scenario assumes stable payload sizes and prompt retirement.
It may overstate usage when final outputs appear after rotation.
Larger saves, manifests, deferred deletion or other temporary files
can exceed it. Actual output errors still compare retained sizes.

- `offset` is the number of earlier updates modulo `every`, including
  warmup or restored updates. It defaults to zero. Each measured step
  whose index plus offset is divisible by the interval is due.
- `skip_last` defaults to false. When true, exclude the final measured
  step from the due set. Provide the exact positive `measured_steps`
  count in this case. A partial or overlong window cannot be published.
- `keep_last` defaults to null for permanent additive growth using
  `retain`. A positive integer selects rotating output and adds
  `target_kept` and `budget_kept` to that phase's projected counts.
  These are the smaller of the relevant occurrence count and the limit.

Passing a `PhaseSchedule` opts into `tuldok_work_v4`. This format has
v2 fields and optionally v3's `training`. Each phase additionally
requires integer `offset` from zero through `every - 1`, boolean
`skip_last` and `keep_last` as above. Integer schedule entries in a
mixed declaration use the defaults. The actual check compares all
three controls. Existing integer-only declarations keep their original
formats. Upgrade the project reader before emitting v4. Earlier readers
treat this measurement as invalid.

#### Logs that grow with the number of steps

When a run keeps the last two checkpoints but appends a metrics row
on every update, fixed and linear storage estimates can both miss.
Use `meter.publish(step_output_bytes=...)` to report the **total bytes
added across all measured steps**. For example, flush an append-only
trace after warmup and again after the last measured update.

```python
trace.flush()
before = trace_path.stat().st_size
# Run the measured steps and write the trace.
trace.flush()
meter.publish(step_output_bytes=trace_path.stat().st_size - before)
```

Sum growth across files when appropriate. Exclude warmup, pre-existing
bytes and anything already counted in phase retention. Use this only
with constant work per step. The scheduled estimate keeps all other
bytes fixed, scales these bytes in proportion to complete steps and
adds the projected retained phase bytes. It rounds up once at the end.
The estimate assumes representative log row sizes. Include additional
space for temporary files and overlapping checkpoint writes.

This opts into `tuldok_work_v5` for the final report only. It has
v4 fields plus a required nonnegative integer `step_output_bytes`.
The phase map can be empty. Whole-step projections still apply.
Declared step growth plus known phase retention cannot exceed the
output tree size. The CLI and Train show the measured growth. Use
the same accounting mode for pilots and actuals. Checkpoint prefixes
keep their original format. Older readers treat v5 as an invalid
measurement. Omit this option to keep the previous report format.

For adaptive validation or changing update sizes use a representative
unscheduled window. Keep fixed completion tasks outside either window.

#### Match estimated training FLOPs

Two runs can process the same number of tokens yet differ in attention
cost and work before the measured window. For fixed-shape training,
pass an explicit arithmetic model to the meter.

```python
from tuldok_log import TrainingCost, WorkMeter

cost = TrainingCost(convention="dense-matmul-v1", variant="decoder-a-seed1729",
                    flops_per_step=188743680, warmup_steps=5)
meter = WorkMeter("toy-decoder", "tokens", batch_size=8, context_length=96,
                  precision="fp32", training=cost)
```

One step must represent one complete update with a constant number
of units and a constant estimated training cost. Include every update
before measurement in `warmup_steps` and measure through the final
update. For accumulation, count all microbatches in the update. A
schedule can still time separate evaluation and snapshot work. Keep
that time outside the training FLOP count. Do not apply a fixed
estimate to variable shapes, routing or uncounted training stages.

The trainer owns the calculation. Document the versioned convention,
including the forward and backward operations, masking, recomputation
and optimizer coverage. Use a variant identifier that fixes the model,
data, training configuration and seed independent of run length. If
the calculation changes, use a different convention. The
[CPU example](../../examples/work-budget/README.md#match-training-compute)
shows a dense matrix estimate and its exclusions. Tuldok validates
the arithmetic and declarations. Checking implementation, data,
seeds and hardware remains part of experiment review.

**Private record.** `tuldok_work_v3` has the v1 fields, optionally the
v2 `phases`, and one required `training` object with exactly five keys.
`convention` and `variant` are short identifiers. `warmup_steps` is a
nonnegative integer. `flops_per_step` and `total_flops` are canonical
positive decimal strings of at most 40 digits for lossless JSON.
The latter must equal the former times `steps + warmup_steps`.
Combined steps must fit the 53-bit count limit. Other file checks
are unchanged. Train and `tu run` label the estimates. Ordinary
`--units` forecasts round up to complete steps and include
`planned_units` for the rounded target. Capacity rounds down.
An `--actual` check also requires matching cost declarations and
units per step.

**Planning.** Run `tu budget PROJECT PILOT_A PILOT_B --flops 60000000000 --json`
or `v1.budget(directory, [a, b], flops=60_000_000_000)`. Give a positive
integer ceiling per run up to 40 digits. Omit `units` and `actual`.
All pilots need the same workload, unit, convention, explicit
precision, timing, device request, recorded environment and visibility
mask. Use fresh runs. A continuation can leave earlier work unaccounted
for and cannot enter this comparison.

The common total is the largest multiple of all costs per update
within the ceiling. Each pilot must fit its own warmup and at least
one timed update. Infeasible matches fail with a minimum cost when
representable. A very small common total may leave much of the ceiling
unused. Inspect it before launching. The separate hours budget only
predicts whether each target fits in time. Nothing runs automatically.

The response format is `tuldok_compute_budget_v1`. It gives `hours`,
`workload`, `unit`, `convention`, decimal strings `ceiling_flops`,
`target_flops` and `unused_flops`, and the ordinary `runs` projections
in pilot order. Each row includes `planned_steps` and `planned_units`
for the measured window, plus `total_steps` including warmup. Keep
the original JSON for a prospective comparison.

**Can every pilot finish that much work?** Check `matched_capacity`
on the same response. Hours apply to each launch separately. This
estimate includes the pilot wall cutoff, any earlier checkpoint request,
and scheduled output including rotation when available. It assumes
the pilot's fixed overhead, warmup and average phase costs. Check
actual free space, temporary files, queue time and uncertainty separately.

- `estimated` gives the largest common `flops` within those estimates.
  Pilot IDs in `unchecked_disk` have no output schedule, so only time
  and compute were checked for them. Review their storage separately.
- `insufficient` means at least one pilot rules out even the smallest
  common total. Compare `minimum_flops` with each pilot's
  `minimum_steps`, `minimum_seconds` and `minimum_output_bytes` before
  changing a limit. Unavailable estimates are null.
- `unknown` means incomplete measurements prevent a recommendation.
  Measure every scheduled phase and report its retained bytes.
  Both this status and `insufficient` return null for `flops`.

Each entry in `matched_capacity.runs` identifies a pilot by `run`,
in request order. Its `max_steps` bounds timed work up to the requested
total before matching. The `limit` is `ceiling`, `hours`, `wall`,
`checkpoint`, `disk` or `unmeasured` (null step count). For an estimate,
`planned_steps` and `planned_units` give the matched work after warmup.
A common multiple can leave capacity unused on every pilot.

To review a smaller estimate, select **Review smaller plan** in Train
or repeat the same budget request using the displayed `--flops` value.
In Python, with the original `forecast`, `pilots` and `directory`,

```python
match = forecast["matched_capacity"]
if match["status"] == "estimated" and match["flops"] != forecast["target_flops"]:
    smaller = v1.budget(directory, pilots, hours=forecast["hours"], flops=int(match["flops"]))
```

Save the chosen plan before launching. Only an explicit change of
ceiling changes the total used for verification. Older saved forecasts
can omit `matched_capacity`. See the [scheduled decoder example](../plans/single-computer-ai-research/g48-matched-flops.md).

**Checking results.** Repeat the same pilot IDs and ceiling, appending
`--verify RUN_A RUN_B` or passing `verify=[ra, rb]`. Use one distinct
successful new run per pilot in the same order. Each needs its pilot's
recorded inputs, timing and configuration controls, training declaration
and schedule. Each must reach the exact total. A mismatch fails the
command. On success `verified` holds the run observations with pilot
IDs, windows, references, scratch flags, commits and signed forecast
errors. Without a check it is null. Verification recomputes the plan
from saved pilots. It cannot prove when a researcher chose the ceiling
or whether unrecorded inputs changed. Equal declared arithmetic alone
does not establish equal elapsed time, statistical independence or a
quality advantage.

### Estimates

A definition's `run.estimate.command` says how big and how long its build will
be without doing it. `estimate` runs it; `plan` and `build` never do, because
it is project code. For each step the plan would build:

- a step without an estimate command is skipped;
- the estimate command runs from the same code as a build (a clean commit's
  snapshot, or the code root with `--scratch`), with the child environment and
  working directory a build step gets, in a throwaway directory
  `<local home>/estimates/<id>/` that is removed afterwards;
- `{output}` names a path that does not exist, `{settings}` and
  `{inputs.<name>}` are filled as for a build, and `{subject}` and
  `{subject.name}` cannot be used, since an estimate is made once per
  definition;
- a step whose estimate command or `env` names an input with no current
  product is skipped, with that reason;
- the command has five minutes and may write 100 MB (10^8 bytes) in its
  directory. A step declaring `gpu: true` must acquire the [GPU lock](#the-gpu-lock)
  immediately or its estimate fails.

The command's standard output must be exactly one JSON object, at most 64 KiB,
with any of these fields; other fields are ignored:

| Field | Meaning |
| --- | --- |
| `disk_bytes` | how many bytes the build will write |
| `wall_seconds` | how many seconds the build will take |
| `items` | how many items it will make or read, for example cases or examples |

Each one present must be a number of at least 0, and at least one must be
present. A command that fails, runs out of time, prints anything else or a
value of the wrong kind is a failed estimate for that step, reported with the
reason; the other steps still run, and an earlier estimate of that step is
kept. A measured estimate replaces the step's earlier one.

A committed estimate records the definition text hash, estimator code dependencies
and identities of the input runs it read. A plan hides it when any of these
change or cannot be verified. Scratch measurements are temporary. In the text of a plan, the declared figure comes first and the
estimate follows it marked `~... est.`; the totals keep the declared sums and
add a line with the estimated sums, saying how many steps they cover.

```
$ .venv/bin/python -m tuldok_project estimate FOLDER recipes/fit-a
Ran from the code at commit 51eb0263cdd0.

step              estimate  disk  time  items
datasets/numbers  skipped   -     -     -
  It has no estimate command.
recipes/fit-a     skipped   -     -     -
  It needs {inputs.data}, but its input data (datasets/numbers) has no current
  product.

0 measured, 2 skipped, 0 failed. plan shows each estimate while its definition is unchanged.
```

Once `datasets/numbers` is built and `recipes/fit-a` declares
`wall_hours: 0.1`:

```
$ .venv/bin/python -m tuldok_project estimate FOLDER recipes/fit-a
Ran from the code at commit 060271be67fe.

step           estimate  disk    time  items
recipes/fit-a  measured  4.8 KB  2 s   6

1 measured, 0 skipped, 0 failed. plan shows each estimate while its definition is unchanged.
$ .venv/bin/python -m tuldok_project plan FOLDER benchmarks/score
2 steps to build, 0 to set up, 0 blocked, 1 ready, 1 built: benchmarks/score
can be built.

#  action  gpu  disk            time             reference
1  ready   -    -               -                environments/test-python
2  built   -    0.01 GB         0.05 h           datasets/numbers
                                                   in environments/test-python
3  build   -    ? ~4.8 KB est.  0.1 h ~2 s est.  recipes/fit-a
                                                   data: datasets/numbers (data)
                                                   in environments/test-python
                                                   out of date: its definition changed since run a14415f556a6
4  build   -    ?               ?                benchmarks/score
                                                   data: datasets/numbers (data)
                                                   in environments/test-python
                                                   runs 2 subjects
                                                   out of date: subject fit-a: the recipe recipes/fit-a of its subject is out of date

To build: 2 steps, 0 on a GPU.
Disk: no step declares it.
Time: 0.1 h declared; 1 of 2 declares none.
Totals use declared figures only.
Estimated: disk ~4.8 KB (1 of 2 steps); time ~2 s (1 of 2 steps).
Figures marked est. come from earlier estimate commands.
```

A measured time reads in seconds below 100 s, in minutes below 100 minutes,
and in hours above that. With `--json`, `estimate` prints `{"targets",
"scratch", "commit", "steps"}`, each step `{"reference", "result"`
(`measured`, `skipped` or `failed`), `"reason", "values", "seconds"}`.

## Serving a project

The Tuldok app can serve one project folder to its owner and to agents:

```
python app.py --data CATALOG --project-folder FOLDER
```

`--data` names the catalog directory, which holds the credentials; the
database is the one `TULDOK_DATABASE_URL` names. One app serves one folder and
nothing else: `--project-folder` cannot be combined with `--project-root`.
A folder that does not open stops start-up with the message and its first problems, exit
status 2. The app opens the project only for each operation, as the commands
do, so files changed on disk are imported before an operation answers and
the command line keeps working beside the app.

The page at `/` is the Map workspace: the tabs Map, Data, Annotate, Train,
Benchmarks, Analysis and Overview over the project, read through the operations
below. Annotate shows a task's records, one in its viewer, and the task's form,
which keeps an annotation with `set_annotation`; Save writes the unsaved
annotations with the unsaved definitions. Its Suggest asks `suggest_annotation`
of a model `suggestion_models` offers and fills the form, and a kept
suggestion passes its `from`. Train shows the machine's Pumas endpoint
(`endpoint`; for the owner `set_endpoint` and `find_endpoints`, and the
machine's embedder by `set_embedder`), and Data's
Generate form keeps a dataset whose run is the step `generate`. A dataset
opened on Data shows a Map beside its records and files when `embeddings`
lists a set for it (`embedding_map` and the four searches); a region chosen on
the map is kept as a dataset whose run is the step `select`, or fills the
Freeze form's `records`; Data's Embed form keeps a dataset whose run is the
step `embed`.
Each of its controls calls one operation and is drawn only for a session that
may call it, so a credential that may only inspect sees a page that changes
nothing. The report is linked from the Overview tab. Overview shows the study index as soon as the
opening summary arrives. The page loads the activity and save indicators
in the background. It checks activity every two seconds while work is
active and schedules a full inspection after fifteen seconds. It also
inspects on changed activity, window focus and after controls. Timers may
run late. A quiet activity check leaves the inspection time unchanged.
The page keeps focus, scroll position and unfinished edits across automatic
updates. On a failed refresh it keeps the last view and reports the error.

### Trace a model across projects

In **Map → Research library**, choose a model to see its parents,
inputs and branches. A model appears under one visible parent in
the list. Its details keep every recorded relationship. Study
follow-ups describe related research questions. Use the model links
to trace a design, input, copied product or checkpoint.

**Compared with** lists other models paired with the selected recipe in
this study. Follow the link in either direction. A comparison alone
leaves the models on their original branches. Read the explanation on
the project's Map. Exports store only the declared recipe references
in the optional model field `comparedWith`. Older snapshots without
those links remain readable. Save a new map to include them.

Choose **Save project map** in each workspace. In another workspace
use **Open maps** and select those JSON files together. You can also
choose a generated **Research map.html** with studies and checkpoints.
Opening files replaces the prior selection. The open project stays
available as a separate entry. Search by name, reference, recorded seed
or import run ID. **Show current recipe on Map** is available for the
open project's ID and recipe reference. Its definition may have changed
since capture.

Saved project maps (`tuldok_research_map_v1`) describe the project when
the dialog opened. They include names, IDs, links, available import
records and unsaved recipe changes visible on Map. They exclude local
drafts, file contents and weights. Keep them private. Close and reopen
the dialog to refresh the open project. Recreate saved files to update
them. A library can display a transfer recorded in the same collection.
It never joins separate files by name or seed. Verify the underlying
receipts before attributing a result to a particular fit.

Select up to 64 files totalling 8 MiB. The browser reads their data
locally, ignores HTML scripts and displays report paths as text. No
file is uploaded or opened on the server. **Clear files**, reloading
the page or changing sessions removes the selection.

### Signing in and issuing an agent credential

The owner makes a one-time code and enters it in the page's sign-in bar:

```
python access.py login --data CATALOG --out /private/owner-code
```

(`bootstrap` instead of `login` the first time a catalog has no owner.) Signed
in, the owner issues an agent credential with `POST /api/access/credentials`
and the body `{"label": ..., "scopes": [...], "ttl_seconds": ...}` (60 seconds
to 30 days, one hour by default). The answer holds the token once; keep it
in a file only the agent's user can read. An agent credential must include
`inspect`, may include `edit`, `execute` and `cancel`, and can never approve.

### Connecting an agent

An agent uses `agent_api.AgentClient` with its credential, or the MCP bridge
on the same private configuration file (`endpoint`, `catalog_id`, `token_file`
and optional `timeout`; see [agent operations](agent-operations.md)):

```python
import agent_api
client = agent_api.AgentClient.from_config('/private/agent.json')
client.call('project.summary', {})
client.call('project.plan', {'targets': ['benchmarks/held-out']})
```

```
python mcp_stdio.py --config /private/agent.json
```

The owner uses `agent_api.ProjectFolderOwnerClient`, or `mcp_stdio.py
--project-folder-owner`, with an owner credential. `catalog_id` is the
`dataset_id` that `GET /api/workspace/context` answers.

Every operation is `POST /api/project/<name>` with a JSON object of its
arguments, and must name its contract in the `Tuldok-Operation-Contract`
header, as `GET /api/agent/capabilities` lists it; the clients do this. A
call answers its result object, or a refusal `{"error", "code"}` with
`problems`, `references` and `files` when there are any. The status is 404
for `not-found`, 400 for `invalid`, 403 for `forbidden` and 409 for every
other code. Other `/api/` routes answer 409 `unavailable`, except sign-in,
credentials, `GET /api/agent/capabilities`, `GET /api/agent/operations`,
`GET /api/workspace/context` and `GET /api/project/file` (see
[Looking inside a product](#looking-inside-a-product)).

### Start with research tools

For an agent connected to a served project folder, opt in with

```sh
python mcp_stdio.py --config /private/agent.json --project-tools research
```

Start with `project_summary`. Use `project_results_overview` to find
benchmarks, then `project_results` for a metric or `project_inspect_cases`
for examples. For a failure try `project_decision_review` on a supported
target, then `project_progress` on the latest attempt. For other targets,
pair filtered `project_runs` with `project_products`.

The research set includes identity, context, checks, planning and request
monitoring. The agent sees only negotiated operations whose required scopes
it holds at startup. Execution requests require execute access. Individual
arguments can still require additional authority. Each HTTP call retains
the server's current permission and approval checks.

The specialist menu gives examples for the negotiated operations
available at startup. An inspect-only agent cannot gain permission
to edit, save, cancel or request a build by loading a group. For a
study handoff that needs only one extra operation, preload it by
its exact MCP name.

```sh
python mcp_stdio.py --config /private/agent.json --project-tools project_saved_case
```

The first listing includes the research tools and the negotiated
`project_saved_case`. Use the selection from `project_summary` to
[check the selected study](script-v1.md#open-a-project-with-its-research-question).
A named tool must be available to this agent. Selecting it does not
upgrade its version. Check its input schema before using optional arguments.

If you expect to need other evidence tools too, preload
`--project-tools evidence` to avoid another listing. Groups include
only available members and may omit individual tools.

To add specialists, call `tuldok_add_tools` with one available group,
for example `{"group":"statistics"}`. This local call returns the group
and newly added tool names. On change the bridge sends the
[MCP list change notification](https://modelcontextprotocol.io/specification/2025-06-18/server/tools#list-changed-notification)
after the reply. Refresh `tools/list` to obtain the individual schemas.
Repeat loads return an empty list without another notification. Unknown
groups, extra arguments and calls to unloaded tools receive invalid
parameters before HTTP dispatch.

| Group | Tasks |
| --- | --- |
| definitions | Read definitions and dependencies, edit, vary and save |
| workspace | Refresh a workspace, inspect activity and the map |
| training | Review budgets, requests, run detail and training logs |
| evaluation | Inspect benchmark evidence, charts, tables and reports |
| statistics | Check case intervals, paired fits where supported, matrices and sweeps |
| evidence | Review decisions, verify evidence, resume and hand off |
| data | Inspect records, embeddings and leakage |
| models | Compare model graphs, parameters and weights |
| spatial | Inspect arrays, tiles and fields |
| annotation | Review labels, agreement and suggestions |
| serving | Inspect sessions or use a served model |
| setup | Inspect environments and endpoints |

With just a benchmark, `project_intervals` resamples cases within
a subject. For variation across independent fits, check the design
and pairing first. When the negotiated input schema includes `unit`,
use `fit` with the paired subject prefixes and metric on a fixed
panel. Older versions only support case intervals. For those servers,
use a compatible matrix report or local paired analysis.

With clients that load tools only once, choose groups or individual
project tools at startup. Repeat the flag to mix both. Research is
always included. To start with definitions and training use

```sh
python mcp_stdio.py --config /private/agent.json --project-tools definitions --project-tools training
```

Each connection starts fresh. An unknown or unavailable tool or group
stops startup. Repeating a selection never duplicates a definition.
The in-session loader accepts group names only.
Omit the flag to restore the full negotiated profile. Owner and dataset
catalog sessions use their existing profiles. This option changes only
discovery and admission in the bridge. It grants no permissions.

### Negotiating research features

Select versions independently for each operation. The original version 1
contracts and their identifiers remain available. The workspace and
`AgentClient` negotiate the newest versions they support. A version 1
reader can receive additional result keys. Require the following version 2
contracts when depending on the extensions.

| Operation | What version 2 guarantees |
| --- | --- |
| `plan`, `request_build` | Accept an optional `continuation` object containing `run`, `step` and `identity`. |
| `training` | Includes `recovery` with checkpoint discovery information. |
| `weights_compare` | Includes `coverage` for the comparison. |
| `embedding_leakage` | Includes `coverage`, `status` and `truncated` for interpreting search results. |

Version 3 of `weights_compare` adds optional `select_layers` and
`sample_per_tensor` arguments and a required `source` in the result.
Do not drop these arguments to retry against an older server. That could
turn a small read into an expensive one.

Select version 3 of both `plan` and `request_build` for the optional
`continuation.parent_commit` field. If unavailable, stop before requesting
the build. Dropping it would change which code is approved.

If either build operation lacks version 2 or later, stop and report that continuation
is unavailable. Omitting the selection would request an ordinary build.
Use the negotiated contract header to select a version. Adding a version
field to the JSON body is invalid. Approval, permissions, checkpoint formats
and the `tuldok_project.v1` Python module version are unchanged. The local
Python module exposes the extensions through its own `capabilities()`.

### Requests and approval

Nothing runs without the owner's approval. A build asked for with
`request_build` is a **build request**. The owner's own request is queued at
once. An agent's waits as `awaiting-approval` until the owner approves it
(`approve_build`, or `python -m tuldok_project approve FOLDER REQUEST`) or
declines it. The service returns an opaque `review` digest with a plan. The
workspace sends that digest with `request_build`. API clients reviewing a plan
before submitting should do the same. Direct requests without a digest use the
plan at submission. Approval covers the commit, selection, consumed definitions,
routing and reused run identities. If these change, approving
is refused (`stale`) and the request is declined. The app runs queued
requests one at a time; an approval not started within an hour expires. An
agent may request a build only when its credential includes `execute`.

`build_request` and `wait_build` also return the optional
[recovery guidance](script-v1.md) for this request. Inspection and
planning grant no permission to restart an interrupted build.

### Operations

**Who** is the rule for the caller: `inspect`, `edit` or `cancel` means any
credential with that scope; `request` means the owner, or an agent whose
credential includes `execute`; `owner` means the owner only. The arguments
and result keys of each operation are in its contract.

| Operation | Who | Does |
| --- | --- | --- |
| `summary` | inspect | Read the project's name, folder, counts of definitions by kind and state, and whether its build worker runs. |
| `workspace_refresh` | inspect | Read the workspace in one project opening. Choose background sources, an activity check or an inspection. |
| `status` | inspect | List the unsaved and removed definitions and the files changed on disk since the last import or save. |
| `check` | inspect | Check the project folder on disk and list its errors and warnings, even when it does not open. |
| `definitions` | inspect | List the definitions, optionally of one kind, with their states. |
| `definition` | inspect | Read one definition: its text, document, state, what it uses and what uses it. |
| `graph` | inspect | Read every definition with its kind and state, and the edges between them. |
| `results_overview` | inspect | List, per benchmark, how many subjects have results and whether they differ from the results file. |
| `output_figure` | inspect | Preview a named step SVG, optionally pinned to its original digest. See [limits and results](script-v1.md#static-step-figures). |
| `output_table` | inspect | Preview a step CSV or compare classification labels by shared ID. See [limits and results](script-v1.md#ordinary-csv-outputs). |
| `assess` | inspect | Compare a benchmark with the committed findings and evaluate its objectives. |
| `results` | inspect | Read one page of a benchmark's summary rows, optionally for one subject, metric or group. The response includes `comparison_problem` with the reason when a managed subject needs rebuilding. Historical rows stay readable. The `historical_subjects` list identifies rows that cannot be joined to current recipes, including in charts, generated reports and the map. Ordinary saves leave stale local summaries unpublished. An empty reason alone does not establish reproduction. |
| `values` | inspect | Read one page of a benchmark subject's per-case values. |
| `chart` | inspect | Read a chart's data, and its SVG drawing when asked. |
| `report` | inspect | Read the HTML report of the project: where it stands, every chart, the results and the definitions. |
| `plan` | inspect | Plan building the targets (or every buildable definition) without running anything. |
| `estimates` | inspect | List the stored estimates of disk and time for the definitions as they now are. |
| `environments` | inspect | List the environments with the interpreter recorded on this machine and their last check. |
| `environment` | inspect | Read one environment with the interpreter recorded on this machine and its last check. |
| `runs` | inspect | List the runs, newest first, optionally of one definition. |
| `run` | inspect | Read one run's record, its product and whether its build is alive, without variable values. |
| `progress` | inspect | Read a run's latest progress event and its logs from the given offsets; to read on, pass each log's returned offset back as `stdout_offset` and `stderr_offset`. |
| `products` | inspect | List the current products, optionally of one definition. |
| `build_requests` | inspect | List the build requests, newest first, optionally in one state. |
| `build_request` | inspect | Read one request with its coverage and runs. Optional [preview](script-v1.md#preview-a-pending-request) checks a pending plan against that request. |
| `wait_build` | inspect | Wait for a full request ID with an integer seconds limit from 1 to 120. Return the current build_request detail plus ended. [Collection and timeout](script-v1.md). |
| `activity` | inspect | List the changes asked of this project through the interface, newest first, and how each ended. |
| `map` | inspect | Read the map of the project: its groups, every recipe as a model with its group, kind of change, state and track value, the lines between them and the comparisons. |
| `note` | inspect | Read one file under the notes directory of the project folder, given relative to it. |
| `recipe_results` | inspect | Read the summary rows of every benchmark subject made from one recipe, ungrouped or for one group. |
| `draft_branch` | inspect | Write the text of a new recipe branched from one of the project's, with its name and what keeping it would find wrong; nothing is stored. |
| `records` | inspect | Read one page of the records of a finished run's product, optionally of one kind or split, with the counts by kind and split. |
| `record` | inspect | Read one record of a finished run's product by its id, or any file in it by its path, with its content: text, image size, sound peaks, points, mesh or arrays. |
| `inside` | inspect | List a directory, an archive or the arrays of an .npz in a finished run's product. |
| `array_slice` | inspect | Read a slice along two axes of an array in a finished run's product, as 32-bit floats. |
| `array_summary` | inspect | Read the range, mean, deviation and histogram of an array in a finished run's product. |
| `weights` | inspect | List the weights files of a finished run's product, each with its size, the file it started from and, when Tuldok reads it, its layers and parameter count. |
| `weights_compare` | inspect | Compare, array by array, a weights file of a finished run's product with one of the same or another finished run: norms, relative change, cosine and largest change. |
| `array_tiles` | inspect | Read tiles of two axes of an array in a finished run's product, one per position along a third axis, as 32-bit floats. |
| `fields` | inspect | List the fields a finished run's product kept: each case's native and predicted files, its name, shape and whether the two can be compared, and the figures the run reported itself. |
| `field_compare` | inspect | Read a slice of one kept case's native field, predicted field and signed error as 32-bit floats, with the figures of the error over the whole field. |
| `model_graph` | inspect | Read the structure a finished run's script recorded (model-graph.json): its operations and the edges between them, folded to a depth of the module tree with modules opened or closed by path, and the module tree. |
| `model_graph_overlay` | inspect | Read a number per module and per operation of a finished run's model graph: parameters, output values, operations, or the relative change of the weights under it against the weights it started from or another run's. |
| `model_graph_compare` | inspect | Match the modules of two finished runs' model graphs by path: the same, changed (class or tensor shapes), added or missing. |
| `training` | inspect | List what a run's training script logged, while it runs or after: its scalar series, the tensors whose histograms it kept, its samples and checkpoints, and the lines it could not read. |
| `training_series` | inspect | Read scalar series a run's training script logged, in buckets of a power of two points (mean, least and greatest), from the bucket the caller holds when its bucket size is the same. |
| `training_histograms` | inspect | Read one tensor's histograms of weights or gradients over the steps of a run's training, re-binned onto one grid. |
| `training_samples` | inspect | List one page of the samples a run's training script kept, optionally of one name. |
| `training_sample` | inspect | Read one sample a run's training script kept: an image's size and address, or an array's slice as 32-bit floats. |
| `embeddings` | inspect | List a dataset's embeddings sets: those in its own products and in the products of the datasets that take it as an input, each with its model, rows and the run whose records they are. |
| `embedding_map` | inspect | Read a map of an embeddings set's records in two dimensions (the script's own projection, or principal components Tuldok computes), each record's colour by a field, the map's cells and its thin regions. |
| `embedding_neighbours` | inspect | List the records of an embeddings set most like one of them, by cosine, exactly. |
| `embedding_duplicates` | inspect | List the pairs of an embeddings set's records at or above a cosine, most alike first, and whether every record was examined. |
| `embedding_outliers` | inspect | List the records of an embeddings set farthest from their k-th nearest record, and whether every record was examined. |
| `embedding_leakage` | inspect | List the records of an embeddings set outside the training split that have a near-copy in it, at or above a cosine. |
| `set_definition` | edit | Check a definition's text and keep it as an unsaved edit. Optional `create_only: true` refuses an existing name, including a pending removal. |
| `remove_definition` | edit | Mark a definition that nothing uses as removed, until the project is saved. |
| `revert_definition` | edit | Put back the file in the folder in place of a definition's unsaved edit or removal, or drop a definition the folder has no file for. |
| `save` | edit | Write edits and ordinary results. Only the owner may also pass one assessed benchmark name as `publish_results`. |
| `resolve_conflict` | edit | Open a project whose files changed on disk where it has unsaved edits, keeping or discarding those edits. |
| `import_values` | edit | Import one per-case values file, replacing that subject's values and summaries. |
| `check_environment` | edit | Check an environment's recorded interpreter against its definition and keep the result. |
| `connect_environment` | owner | Record an existing interpreter for an environment on this machine and check it. |
| `disconnect_environment` | owner | Forget an environment's recorded interpreter on this machine; nothing is deleted. |
| `request_build` | request | Ask for a build of the targets: the owner's request is queued, an agent's waits for the owner's approval (read `build_request` for its state), and a queued request not started by its `expires_at` expires. For [safe retries](script-v1.md) an agent may pass `client_key` with the committed review and resolved targets. |
| `approve_build` | owner | Approve a build request awaiting approval, if what it covers is unchanged. |
| `decline_build` | owner | Decline a build request awaiting approval, with a reason. |
| `cancel_build` | cancel | Cancel a build request, stopping its build when it is running. |
| `cancel_run` | cancel | Ask a queued or running run to stop. |
| `request_checkpoint_stop` | cancel | Ask a registered trainer to save at its next safe boundary and stop. |
| `stop_run` | cancel | Kill what a run whose build is gone left running, and mark it unknown. |
| `served` | inspect | List the serving sessions on this machine, newest first, the recipes that declare serve with whether each is built, and the machine's limits. |
| `serve_session` | inspect | Read one serving session with its timing summary and its newest requests' lines. |
| `serve_start` | request | Start serving a built recipe's model from its serve entry point: the owner's start runs at once, an agent's waits for the owner's approval. |
| `serve_approve` | owner | Approve a serving session awaiting approval, which starts it. |
| `serve_stop` | cancel | Stop a served model, or decline a serving session awaiting approval. |
| `serve_predict` | inspect | Pass inputs to a served model and read its outputs and the time taken; arrays are objects of array float32, shape and base64. |
| `serve_values` | edit | Import a serving session's request times as per-case values of a benchmark subject, one case per request. |
| `annotation_tasks` | inspect | List the annotation tasks, each with its dataset, current product and counts of its records by the state of their annotations. |
| `annotated_records` | inspect | Read one page of the records of a task's dataset with their annotations, optionally in one state or of one kind, with the counts. |
| `annotation` | inspect | Read one record's annotation under a task as it now is and as it is in the file, whether it is unsaved or stale, and the hash of the record's content. |
| `set_annotation` | edit | Check annotations of a task's records, or their removal, and keep them as unsaved edits; one item that does not check refuses them all. |
| `revert_annotations` | edit | Put back the saved annotations of a task's named records, or of all its records, in place of their unsaved edits. |
| `endpoint` | inspect | Read the Pumas endpoint this machine uses: its address, whether it answered, and each model and profile it serves with its modalities, its capabilities and what Tuldok can make with it. |
| `set_endpoint` | owner | Set the Pumas endpoint this machine uses once it has answered what it serves, or clear it with null. |
| `experiment_notes` | owner | Read committed experiment reports for this project without checking products. |
| `find_endpoints` | owner | List the Pumas endpoints advertising themselves on this machine, for the owner to pick from. |
| `set_embedder` | owner | Set the model this machine embeds with when a definition names none, and the text put before each record's text; null keeps EmbeddingGemma 2 and the default prefix. |
| `suggestion_models` | inspect | List, for each kind of record in the product of a task's dataset, the models the Pumas endpoint serves that can suggest a value of the task. |
| `suggest_annotation` | edit | Ask a model the Pumas endpoint serves for a value of a task for one record; nothing is stored, and an answer that is not a value of the task is refused. |

`summary` optionally takes `workspace` set to `map` or `overview`. Both
include the map. Overview also includes the definition list. For a
conditional display read, add `known_view` and start with an empty
string. Keep the returned `view_key` (64 lowercase hexadecimal digits)
alongside the views for that project. On a quiet poll send it back as
`known_view`. The service checks the products again. When the inspected
definitions and local build facts match, the response includes the new
summary and key and omits both projections. Request the full views on
focus, after actions, on changed activity, environment or save status,
and when the caller lacks the previous views. The key is a display
hint only. It grants no approval and makes no claim about scientific
evidence. Omitting `known_view` preserves the original response shape.

`workspace_refresh` returns `inspected`, `activity_key` and `reads`.
Each entry in `reads` uses the response shape of the named operation.
Keys are opaque strings of 64 lowercase hexadecimal digits.

| Arguments | Response |
| --- | --- |
| `mode: sources` alone | The four default reads `runs`, `build_requests`, `status` and `environments`, plus a top-level `sources_key`. No product inspection. |
| `mode: activity`, `workspace`, `known_activity` | Compare the default run and request lists with the last `activity_key`. An unchanged answer has `inspected: false` and empty `reads`. A change gives a full inspection in that same opening. |
| `mode: inspect`, `workspace` | The four reads and `sources_key`, plus `reads.summary` with `view_key`, `reads.map` and, for Overview, `reads.definitions`. |
| Inspect with both `known_sources` and `known_view` | Recheck products and saved evidence. Omit map and definitions only when both keys match. |

Choose `map` or `overview` for `workspace`. Use keys from one successful
inspection of the same project with the views still in hand. An opening
summary and later background read can straddle an edit. Request a full
inspection before using conditional views. Activity covers the latest
100 runs and 100 requests. It cannot rule out file changes. Periodic
inspection is still necessary. These hints never authorize work.

`map` answers `groups` (in their order, each with `id`, `title`, `parent`,
`description` and `models`, the number of recipes naming it), `models` (one per
recipe, by `trained_at` and then by name: `reference`, `title`,
`short`, `group`, `change`, `derived_from`, `trained_at`, `state`, `unsaved`
(whether the definition has an unsaved edit), `build_history`,
`adopted`, `card`, `value` and
`count`, `benchmarks`), `edges` (`{from, to, kind}`,
`derived` or `input`), `comparisons` (`{from, to, explanation, excerpt}` as
authored) and `track` (null, or `{chart, benchmark, metric, statistic}` from
`map.chart`). A model's `value` and `count` are the track's statistic on the
ungrouped row of its subject and how many cases it summarises; when a recipe
is the subject under several names, the best by the metric's `better` is
taken. A model's `trained_at` is its label `trained_at`; without the label,
the time the run that made its current product finished (ISO 8601 in UTC),
and null when it has no product or its product was adopted. Models with a
`trained_at` come first, earliest first. `map` runs the same few queries
whatever the number of recipes. The inspection checks local products
and their dependencies.

`build_history` describes recorded work for that recipe in this project.

| Value | Meaning |
| --- | --- |
| `built` | A local run published a product. It may now be out of date. |
| `adopted` | The product came from existing files. |
| `declared` | An authored training date or earlier-work record exists without a local product. |
| `none` | No product or prior training is recorded. The workspace draws the model as never built. |

The current product takes precedence over a declaration. A running
or failed attempt does not itself establish a build. `state` reports
current activity and availability. A rerun can be running while a
previous build is recorded. A damaged product keeps its history.
Use a reviewed plan to determine whether the product can be reused.

When a recipe is failed, the Map model includes `failed_run`, the full
ID of the attempt responsible for that state. Train keeps first attempts
under **Planned** and includes those needing a build in the **To build**
total. **Inspect failure** opens that run even when it has left the recent
runs list. It does not start another attempt.

For products imported with `tu adopt --from-products` since source
tracking was added, expand **Imported from** in the Map drawer.
Search the Map by source project ID, recipe reference, revision,
source run ID or local import ID. An import names the immediate
supplier of the files. It adds no design parent or local input edge.

`tu map FOLDER --json` includes `models[].saved_origin` for these
current products. The same record is available in `product.saved_origin`
on the import run via `tu run FOLDER RUN --json` and the service, even
after replacement while the product record remains. It contains the
inventory's `project_id`, `reference`, `subject`, `run_id`, `commit`,
`scratch`, `adopted`, `content_sha256`, plus the local `import_run_id`
and `file_count` copied. The digest covers the complete source product,
even for a subset. The Map reads this record locally. Moving the saved
directory has no effect. Earlier imports and ordinary file adoptions
omit the field. A note alone cannot establish the source.

`note` takes `path`, relative to `notes/`, and reads it from
the folder without opening the project; anything it refuses is `not-found`.
`recipe_results` takes `recipe` and an optional `group` (absent: the
ungrouped rows only) and answers `rows`, each as in `results` with
`benchmark` added, ordered by benchmark, subject and metric, and
`benchmarks`, the benchmarks with a subject made from that recipe.
Set `include_titles` to true to include `titles`, a mapping from those
benchmark names to their displayed titles.

`draft_branch` takes `recipe` (the parent, a bare name or `recipes/<name>`),
`title` (1 to 200 characters) and optionally `name`, `change` (one of the four
kinds of change) and `description` (at most 4,000 characters). It stores
nothing and answers `reference`, `text`, `parent`, `inlined` and `problems`:

- `reference` is `recipes/<name>`. A given `name` must follow the name rule and
  be free, and a removed definition's name is not free; otherwise the call is
  refused `invalid`. Without `name` it is made from the title: lowercase, each
  run of characters outside `[a-z0-9]` one `-`, trimmed of `-` at both ends and
  to 80 characters (`recipe` when nothing is left), then `-2`, `-3` and so on
  until it is free.
- `text` is the new recipe, written from the parent's text as it is in the
  working copy: `format`, `kind`, `title`, `description` when given, the
  parent's `model` and `group` when it has them, `change` (the argument, else
  the parent's), `derived_from` naming the parent, and the parent's `run` when
  it has one. `card`, `labels`, `earlier_work` and `compared_with` are not
  carried. It is JSON indented as the parent's text is (two spaces when the
  parent's has no indentation) and ends with a newline.
- When the parent's `run` has `settings_file` and that file, read from the code
  root as it is on disk, is a regular file holding one JSON object of at most
  256 KiB, the new `run` carries that object as `settings` in place of
  `settings_file`, and `inlined` is the file's path. A file reached through a
  link that leaves the code root is not read. Otherwise `inlined` is null and
  `run` is carried as it is.
- A branch preserves numeric tokens in both inline and imported JSON
  settings. A sweep preserves them in settings outside the chosen edits.
  The desktop form requires a browser with exact JSON number support when
  editing numeric definitions. The text view remains available.
- `problems` is what `set_definition` would find in `text` at `reference`,
  errors and warnings, each `{severity, path, pointer, message}`. A branch of a
  model without `run`, or whose code paths are missing, comes back with those
  errors for the caller to fix before keeping it.

A `recipe` that is not a recipe of the project, or is removed, is refused
`not-found`.

`revert_definition` takes `reference` and answers `{reference, dropped}`. It
applies to a definition with an unsaved edit or marked removed:

- When the folder holds its file, the file's text takes its place as an import
  of that file would put it (text, title, kind, the file's digest and the uses
  it makes), and it is neither unsaved nor removed; `dropped` is false. The text
  is checked as `set_definition` checks it, and a file that no longer checks, or
  that cannot be read, is refused `invalid` with its problems and nothing
  changes. A benchmark's summary rows are kept to what fits it, as
  `set_definition` keeps them; when its results file on disk is still the one
  last imported, that file is imported again, so a benchmark whose removal is
  reverted has the rows of its results file back (per-case values imported
  from values files went with the removal and are not).
- When the folder holds no file for it, it is dropped as `remove_definition`
  drops a definition never saved, and `dropped` is true; this is refused
  `in-use` while another definition uses it.

A definition with neither an unsaved edit nor the removed mark is refused
`nothing-to-revert`, and an unknown one `not-found`.

Installing an environment (`set-up`), measuring estimates (`estimate`),
variables passed to a build (`build --env`), rebinding and forgetting a
project stay command-line actions.

### Looking inside a product

A **product** is the `output` directory of a run in state `succeeded` or
`adopted`, named by its run id (or an unambiguous prefix of it). The
operations `records`, `record`, `inside`, `array_slice`, `array_summary`,
`array_tiles`, `weights`, `weights_compare`, `fields`, `field_compare`,
`model_graph`, `model_graph_overlay` and `model_graph_compare` read it; each takes `run`, and a run that does not exist, has not finished or
has no output directory is refused `not-found`. Like every operation they
open the project for a moment, to find the run and the view of its dataset;
they read the product after closing it and write nothing: no file, no row.

An **address** is a path relative to the product, never absolute, never with
`..`. A member of a zip archive is named after `!`, as
`training-view.zip!samples/a.npz`; an address has at most two `!`. An `.npz`
is a zip of `.npy` members; one of its arrays is named by the argument
`array`, without `.npy`. An address that is not one is refused `invalid`. An
address is resolved under the product, and its real path must lie inside
it: a missing file, and a symbolic link that leaves the product, are refused
`not-found`. Archive members are read where they are, never extracted.

**Records.** A record is one item of the product. Its kind is `text`,
`image`, `audio`, `pointcloud`, `mesh`, `array`, or `file` for anything else
(listed, never opened). The records come from the first of:

1. `records.jsonl` at the product's root, one JSON object per line:

   | Key | |
   | --- | --- |
   | `id` | required; unique; 1 to 200 characters of `A-Z a-z 0-9 . _ -` |
   | `kind` | required; one of the seven kinds |
   | `path` | an address; required unless `kind` is `text` and `text` is given |
   | `text` | the text itself, for a short text record (at most 64 KiB) |
   | `array` | for kind `array` in an `.npz`: the array to show first |
   | `split`, `rights` | optional strings |
   | `origin`, `meta` | optional objects, kept and shown as they are |
  | `sha256` | optional; the SHA-256 of the record's content, 64 lowercase hexadecimal digits, or null (see [Annotations in the database](#annotations-in-the-database)) |
   | `bytes` | optional; the record's size, an integer ≥ 0 (otherwise the file's size is shown) |
   | `annotations` | optional object; a frozen record's annotations, per task its `state` and `value` |

   Other keys are kept and shown in `meta` (a key of `meta` itself wins). A
   line that is not such a record, or is longer than 64 KiB, is skipped and
   reported in `problems` with its line number (the first 20, then one
   problem with the number of such lines); blank lines are skipped.
2. `view` on the dataset's definition (datasets only):

   ```json
   "view": {"records": "lists/all.jsonl"}
   "view": {"files": "training-view.zip!samples/*.npz", "kind": "array", "show": "target_pressure"}
   ```

   `records` is the address of a record list in the format above, anywhere
   in the product; its paths are addresses in the product. `files` is a
   pattern: `*` and `?` match within one path segment, `**` across segments,
   and one `!` may reach into the archives it matches. Each match is a record
   whose id is its address. `kind` (by default by extension) and `show` (the
   array shown first) apply to every match and only to `files`. A view has
   `records` or `files`, not both. `check` checks the shape of `view` and its
   addresses, and nothing about any product.

   To inspect regular files as 3D trajectories, use `view.files` with
   `kind` set to `file` and [a volume layout](../paired-volumes.md#inspect-a-dataset-in-3d).
   Dataset listings expose `volume_count`, the number of declared grids.
   Record listings and individual file records include `volume` for a
   matching address. It combines the shared format, labels, frame count
   and time step with that file's counts, spacing and frame size. The
   workspace fetches ranges from the authenticated product file route.
3. Otherwise every regular file under the product, sorted by address, its id
   its address and its kind by extension. At most 200,000 files are listed,
   and `problems` says when there are more.

| Kind | Extensions |
| --- | --- |
| text | `.txt .md .json .jsonl .csv .tsv .yaml .yml .log` |
| image | `.png .jpg .jpeg .webp .gif .bmp` |
| audio | `.wav .flac .mp3 .ogg .opus .m4a` |
| pointcloud | `.xyz`, and `.ply` with no faces |
| mesh | `.obj .stl`, and `.ply` with faces |
| array | `.npy .npz .safetensors` |
| file | everything else |

The index of a product's records is kept for the 8 products read last and
made again when its list (or, without a list, the product directory) changes
size or time.

**`records`** takes `offset`, `limit` (at most 200, 50 by default), `kind` and
`split`, and answers `records` (each `id`, `kind`, `path`, `bytes`, `split`,
`rights`, `origin`, `meta`, `sha256` (null unless the list gives it), `array`
when the list gives one, and for a text
record its first 400 characters as `preview`), `total` (after the filters),
`source` (`records.jsonl`, `view` or `files`), `kinds` and `splits` (counts
over all the records; records without a split are not counted in `splits`)
and `problems` (each `{line, message}`, `line` null for a problem of the whole
list).

**`record`** takes `id`, or `path` (an address) in its place, exactly one of the two, and answers `record` (as above, with `media_type`:
the type of the file route for an image or a sound, with `url`, the file
route's address for it; `text/plain` for text; else
`application/octet-stream`) and `content`, by kind:

| Kind | `content` |
| --- | --- |
| text | `text` (at most 262,144 characters), `characters` (of the whole text; null when it is longer than 16 MiB), `truncated`, `replaced` (bytes that were not UTF-8, each shown as U+FFFD) |
| image | `width`, `height`, from the header of a PNG, JPEG, GIF, WebP or BMP; null when not found |
| audio | for a WAV of PCM (8, 16, 24, 32 bit) or 32-bit float: `channels`, `rate`, `frames`, `seconds`, `peaks` (at most 1,000 pairs of lowest and highest sample over all channels, scaled to -1..1); for other sounds all null |
| pointcloud | `count`, `stride`, `bounds` (`[[x, y, z] lowest, [x, y, z] highest]` of the points returned), `points_f32` (base64 of little-endian 32-bit x, y, z; at most 100,000 points, every `stride`-th above that), `colors_u8` (base64 of r, g, b, or null). From PLY (ASCII or binary little-endian, colours from `red`, `green`, `blue`), XYZ text (colours when columns 4 to 6 are whole numbers 0 to 255), or an `.npy` of shape (N, 3 or more) when the record's kind is `pointcloud` |
| mesh | `vertices`, `triangles`, `bounds`, `positions_f32`, `triangles_u32` (base64, little-endian; polygons split into triangles as a fan). From PLY (ASCII or binary little-endian), OBJ (`v` and `f`, with `/` forms and negative indexes) and STL (binary or ASCII; equal corners are one vertex) |
| array | `arrays` (each `array`, `shape`, `dtype`, `bytes`; a plain `.npy` has one array, named null) and `show` (the record's `array`, else the view's `show`, else the first array with two or more dimensions, else the first) |
| file | an empty object |

A point cloud or mesh file of more than 256 MiB is refused `too-large`, and
so is a mesh of more than 200,000 vertices or 400,000 triangles, with the
counts. A file that cannot be read as its kind is refused `invalid`.

**`inside`** takes `path` (an address; the product's root by default),
`offset` and `limit` (at most 500, 200 by default), and answers `entries` and
`total`. A directory lists its children, an archive the members at its top
(an address `a.zip!samples` lists the members under `samples/`), and an
`.npy`, `.npz` or `.safetensors` its arrays. Each entry has `name`, `path` (its address),
`type` (`directory`, `file`, `archive` or `array`), `bytes` (decompressed, for
a member) and `kind`; an array also has `array`, `shape` and `dtype`, and its
`path` is the address of its file. Directories come first, then by name. A
zip nested deeper than an address can name is a `file`. A plain file is
refused `invalid`. A `.safetensors` file is listed with `type` `archive`, as
an `.npz` is, though no address reaches into it with `!`.

**Arrays.** NPY versions 1, 2 and 3 are read, in C or Fortran order, little-
or big-endian, of floats of 2, 4 and 8 bytes, signed and unsigned integers of
1, 2, 4 and 8 bytes and booleans; `dtype` is named as `float32`, `int16`,
`uint8`, `bool`. Anything else (objects, complex numbers, strings,
structured types) is listed with its type as written and refused
`unsupported` when read; an object array is never unpickled. The header is
parsed as a literal of at most 64 KiB.

A `.safetensors` file is read like an `.npz`: its tensors are its arrays, named
by `array` as they are in its header, listed in the order of its header. The
file is 8 bytes (the header's length, little-endian), a JSON header of at most
16 MiB (each tensor's `dtype`, `shape` and `data_offsets`, and
`__metadata__`, which is not shown), then the data, read where it lies. The
types `BF16 F16 F32 F64 I8 I16 I32 I64 U8 U16 U32 U64 BOOL` are read, little-endian
and in C order. BF16 keeps its name and expands exactly to float32 for
reading. Other supported types use NPY names. A tensor of another type
is listed with its type as written and refused
`unsupported` when read. A header longer than the file, data offsets outside
the file or reaching into the header, and data whose length does not match
its shape and type are refused `unsupported`. Duplicate JSON keys, gaps,
overlaps and unclaimed trailing bytes are also refused. Shapes are limited
to 128 axes with dimensions and element counts below 2^63.

**`array_slice`** takes `path`, `array` (for an `.npz`), `axes` (the two axes
drawn, by default the last two), `index` (one position per axis, by default
the middle of each; ignored for the two drawn) and `most` (rows and columns
at most, 256 by default, at most 512). It answers `shape`, `dtype`, `axes`,
`index`, `rows`, `columns`, `stride` (one for both axes; 1 unless every
`stride`-th row and column is taken to fit `most`), `values_f32` (base64 of
little-endian 32-bit floats, row by row), `min` and `max` (of the finite
values) and `nonfinite`. An array of one axis is drawn as one row and one of
none as one value; `axes` is then left out.

**`array_summary`** takes `path`, `array` and `bins` (64 by default, at most
256), and answers `shape`, `dtype`, `count`, `min`, `max`, `mean`, `std`,
`zeros`, `nonfinite`, `histogram` (`low`, `high`, `counts`: equal bins from
the lowest to the highest finite value) and `stride`. At most 4,000,000
values are read: beyond that every n-th value in storage order, and `stride`
is n. All but `count` and `stride` are of the values read.

**`array_tiles`** takes `path`, `array`, `across` (the axis counted over; by
default the first axis not drawn), `axes` (the two drawn in each tile; by
default the last two other than `across`), `index` (one position per axis, by
default the middle of each; used for the axes neither drawn nor counted
over), `first` (0 by default) and `most` (tiles at most, 16 by default, at most
64). The array has three axes or more; otherwise, or when `first` is outside
`across`, the call is refused `invalid`. It answers `shape`, `dtype`,
`across`, `axes`, `index` (with the position of `first` on `across`), `first`,
`tiles` (how many follow `first`, at most `most`), `rows`, `columns`,
`stride` (as for `array_slice`, one for every tile, each tile at most 64 by
64), `values_f32` (base64 of little-endian 32-bit floats, tile by tile, each
row by row; tile `t` is the slice at position `first + t` on `across`), `min`,
`max` (of the finite values of all the tiles) and `nonfinite`.

**Reading no more than is needed.** A file on disk is mapped read only, and a
member stored uncompressed in a zip is read at its offsets in its archive's
bytes, so a slice reads only the bytes it draws and listing an archive reads
only its central directory. A compressed member (deflate or bzip2) is
decompressed whole into memory; one of more than 256 MiB, by the size the
archive declares and again while decompressing, is refused `too-large` with
its size. What was decompressed is kept for the next read, at most 512 MiB
for all products together, the least recently used dropped first. Other
compression methods and encrypted members are refused `unsupported`.

A file that is damaged, or is not what its name says, is refused `unsupported`
and the product stays readable: the file is one record among the others.
Arguments that do not fit (an address that is not one, axes or positions
outside an array) are refused `invalid`.

**The bytes of an image or a sound.** `GET /api/project/file?run=<id>&path=<address>`
answers the bytes of a file of a product, or of an archive member of at most
256 MiB, to whoever may call an `inspect` operation, and is refused as such an
operation is otherwise (401 without a credential). `run` and `path` are given
once each and nothing else, or the request is refused 400 `invalid`; refusals
of the product and the address are as for the operations. The media type
comes from the extension, for the image and audio extensions above only, and
those are sent `inline`; everything else is `application/octet-stream` with
`Content-Disposition: attachment`, so no product file is sent as HTML, SVG or
script. Every answer carries `X-Content-Type-Options: nosniff` and
`Cache-Control: no-store`. For a file on disk one `Range: bytes=a-b` (or
`bytes=a-`) is answered 206 with `Content-Range`; any other `Range` gets the
whole file. This route is not an operation and is not in the capability
manifest: an agent reads records, arrays and text through the operations.

### A model's weights

`weights`, `weights_compare` and `array_tiles` (above) read a product as the
operations above do: the same addresses and confinement, nothing written, and
a damaged file refused `unsupported`. Nothing runs the model.

**A run's weights** are the outputs its product records with role
`weights`; a declared output that is a directory gives the files directly in
it with one of the extensions below. When the product records none, they are
the files at the top of the product whose extension is `.npz`,
`.safetensors`, `.pt`, `.pth`, `.ckpt`, `.bin` or `.onnx` and whose name
contains `weight` or `model` (in any case), not beginning `initial-`.
SafeTensors indexes are also discovered by their full suffix. Only
`.npz`, `.safetensors` and indexed SafeTensors are read. A PyTorch file (`.pt`, `.pth`,
`.ckpt`, `.bin`) is a pickle: it is listed by name and size with the reason,
and never opened, not even to look at its first bytes. The weights a file
started from are the file beside it with the same name prefixed `initial-`.

**Sharded models.** Give the path to `model.safetensors.index.json` or
another file ending in `.safetensors.index.json`. Use a direct local
index of up to 4 MiB. Its nonempty JSON `weight_map` maps tensor names
to sibling `.safetensors` basenames. The index and shards must be regular
files without symbolic links. Paths with directory components, archive
members or drive letters are refused. The declared inventory must match
every named shard exactly. Optional `metadata.total_size` must match the
combined tensor payload in bytes. The limits per index are 1,024 shards,
10,000 tensors and 16 MiB of combined shard headers.

Directory discovery lists the index ahead of ordinary files and suppresses
its named shards. The index gives tensor order. Its `bytes` includes the
index and all referenced files, and `shards` gives the file count excluding
the index. Use the index path for summaries, slices and tiles too. Access
by an individual shard path still describes only that file. Comparing two
indexes works across different partitions, as does comparing an index with
one unsharded file. An index only describes the shards it names.

**Layers.** A tensor's layer is its name without its last dotted part:
`encoders.0.layers.0.weight` and `encoders.0.layers.0.bias` are the tensors
`weight` and `bias` of the layer `encoders.0.layers.0`; a name with no dot is
its own layer. Layers are in the order of the file (an `.npz`'s members in the
order of its central directory, a safetensors file's tensors in the order of
its header), each where its first tensor is.

**`weights`** takes only `run` and answers `files`, each with `path` (its
address), `output` (the output's name, or null when found by name), `bytes`
(null when a declared output is missing), `readable`, `reason` (null when
readable; otherwise a sentence: a pickle, ONNX, another format, a file that is
missing, or one that could not be read and why), `starts_from` (the address of
its `initial-` file, or null) and, when readable, `parameters` (the count of
the tensors listed), `tensors` (how many the file holds) and `layers` (each
`name`, `parameters` and `tensors`, each tensor `array`, `name`, `shape`,
`dtype` and `parameters`). At most 10,000 tensors of a file are listed. A
damaged weights file is listed as not readable with its reason; the call is
not refused for it.

**`weights_compare`** takes `path`, `other_run` (the same run, for its
`initial-` file, or any other finished run of the project) and `other_path`,
both weights files that are read (otherwise refused `unsupported` with the
reason). For each array in both with the same shape, in the order of `path`,
`tensors` gives `array`, `parameters`, `norm`, `other_norm`,
`difference_norm` (of this minus the other), `relative_change` (the
difference's norm over the other's; null when that is zero), `cosine` (null
when either norm is zero), `largest_change` (the largest absolute difference)
and `nonfinite` (non-finite values in either). `total` gives the same over all
of them together, without `array`. `only_here` and `only_there` name the
arrays of one file only, `reshaped` gives `array`, `shape` and `other_shape`
of those whose shapes differ, and `unread` gives `array`, `dtype` and
`other_dtype` of those with the same shape that one side's type keeps from
being read; neither is compared. Norms are Euclidean, over 64-bit floats; a
quantity that includes a non-finite value is null. Arrays are compared
element by element in C order, whichever order each is stored in.

Check `coverage` before interpreting the totals. It reports `here_tensors`,
`other_tensors`, `compared_tensors` and the corresponding `here_parameters`,
`other_parameters` and `compared_parameters`. The `complete` flag requires
at least one compared parameter and coverage of every tensor on both sides.
The totals describe only matched, readable tensors. With zero compared
parameters the norms and change measures are null. Check `nonfinite` even
with full coverage.

Two direct `.safetensors` files stream in pieces of up to 262,144 values
per side, with a limit of 300,000,000 values across both files. An NPZ or
an archive member on either side keeps the 32,000,000 combined limit.
At most 10,000 tensors per file are compared. Exceeding a limit returns
`too-large` with the count.

**Large checkpoints.** In the model's **Weights** drawer, pick a comparison,
then use **Compare layers** to restrict it to a single layer or **Values per
tensor** for a deterministic sample. Both default to all. For example, this
local Python call limits the read to two layers and a sample of each tensor.

```python
from tuldok_project import v1

with v1.Project(folder) as project:
    result = project.call(
        "weights_compare", run=run, path="model.safetensors.index.json",
        other_run=baseline, other_path="model.safetensors.index.json",
        select_layers=["blocks.2.attn", "blocks.3.attn"], sample_per_tensor=16_384,
    )
print(result["coverage"])
```

`select_layers` accepts 1 to 1,024 distinct exact layer names. A name
missing from both models fails the comparison. Missing, reshaped and
unreadable tensor lists refer to the selected layers. `sample_per_tensor`
accepts a positive integer up to 150,000,000 on two direct SafeTensors
models, including indexes. It never relaxes the combined read limit.
Small tensors are read in full. Larger tensors contribute up to 16 evenly
spaced blocks in flat storage order, spanning the first and last values.
A cap of one selects the middle element. Each sampled row carries its
`full_parameters` and zero-based, end-exclusive `ranges`.

All statistics use only values actually read. A sample can miss changes
or nonfinite values and is unsuitable for establishing equality.
`coverage` reports the layer names and cap, `sampled_tensors`,
`selected_here_parameters`, `selected_other_parameters` and whether the
selection was compared in full (`selection_complete`). The original model
counts and `complete` always refer to the entire pair of inputs. **Download
comparison JSON** saves the result, including `source` with both full run
IDs and product paths. Retain the original products to reproduce the read.

#### Scan large checkpoints locally

For a full scan of two finished products, run the following command with
candidate first and baseline second. Use an unambiguous run ID prefix
or the full ID. Paths are relative to each product. You may compare
two files in the same run.

```sh
tu compare-weights PROJECT CANDIDATE model.safetensors.index.json \
  BASELINE model.safetensors.index.json --engine numpy --json > comparison.json
```

The default numerical `python` engine works without NumPy. The optional `numpy`
engine requires NumPy in the interpreter running Tuldok, even if the
training interpreter already has it. A missing package returns
`not-ready`. Neither engine starts training or uses the GPU. The
database closes before streaming the two files. Both engines read
pieces of up to 262,144 values per side, compute in float64 and use
`math.fsum` across pieces. Reduction order within a piece can change
low-order bits. Relative change uses the baseline norm.

For large NumPy comparisons the caller can use one helper thread.
This requires at least two CPUs in the reported affinity mask and
at least eight million matched values in tensors with two or more
full pieces each. The caller reads the files and merges partial
results in file order. At most one piece is assigned to the helper
at a time. Small scans and systems without affinity information
use the serial path.

The NumPy scan reads the same pieces and reduces up to 65,536
values at a time. Each worker reuses up to 1.5 MiB of scratch
arrays. File buffers, partial sums and the report add to that
amount. See the [measured memory and timing](../plans/single-computer-ai-research/m17-weight-reductions.md#coverage-and-memory)
for scans through one billion values per model.
When storage types and bytes match and the sum of squares is
finite, it computes that sum once for both norms and the dot
product. It still reads both files. A nonfinite value on both
sides counts twice. A zero difference norm describes the values
after float64 conversion. It cannot establish byte identity.

Only direct `.safetensors` files and `.safetensors.index.json` indexes
are accepted. The local scan reads every matched value up to one
billion parameters per side. For a larger pair, repeat `--layer NAME`
to restrict the comparison to specific layers. The 10,000-tensor limit
still applies to each model. Use the interactive operation above for
sampling or NPZ. Its limits are unchanged.

The text view lists up to 20 tensors, undefined differences first,
then largest L2 differences. Use `--json` to retain every row and the
full identities. The Python equivalent returns the same dictionary.

```python
from tuldok_project import v1

report = v1.compare_weights(folder, candidate, "model.safetensors",
                            baseline, "model.safetensors",
                            select_layers=["blocks.2.attn"], engine="numpy")
print(report["coverage"], report["total"])
```

The report has the `weights_compare` fields described above plus
`format` set to `tuldok_weight_scan_v1` and `engine`. Check
`coverage.selection_complete`, `total.nonfinite` and
`total.difference_norm` before interpreting a change. A missing,
reshaped or unreadable tensor in the selection, no compared values,
nonfinite inputs or an unavailable difference norm yields a report
with CLI exit status 3. Status 0 applies to the selected scope.
Require `coverage.complete` as well for a whole-model conclusion.
Damage, file replacement detected during a read or an exceeded limit
refuses the comparison. Discard output from an interrupted scan.

#### Check whether a replay changed any tensor bytes

Use the exact engine to check a replay, a resharded model or a change
to the checkpoint schedule. It works with local products and
[verified exports](#compare-saved-weights-offline) using only the
standard library for tensor comparison.

```sh
tu compare-weights PROJECT REPLAY model.safetensors ORIGINAL model.safetensors --engine exact
tu compare-saved-weights EXPORT REPLAY model.safetensors ORIGINAL model.safetensors --engine exact --json
```

The result compares each supported tensor by name, shape, dtype and
stored bytes across shard layouts. File metadata and tensor order
may differ. A sign change on zero, different NaN payloads and adjacent
64-bit integers are distinguishable. Identical bytes can still encode
NaN or infinity. Use a numerical scan to check finiteness or measure
the size of a change.

| CLI exit | Meaning for the selected scope |
| --- | --- |
| 0 | Every tensor matched exactly and at least one parameter was compared. |
| 4 | The selection was fully compared and at least one tensor changed. |
| 3 | Inconclusive. No values, missing names, different shapes or types, or unsupported data. |

File and verification errors refuse the operation. Inspect the
diagnostic before retrying. Use `--json` for the full list beyond the
first 20 changed names. A layer selection can be conclusive even if
other layers differ. Check whole-model coverage separately.

```python
from tuldok_project import v1

report = v1.compare_weights(folder, replay, "model.safetensors",
                            original, "model.safetensors", engine="exact")
if report["coverage"]["complete"] and report["total"]["identical"] is True:
    print("All tensor bytes matched")
else:
    print(report["coverage"], report["total"])
    print([row["array"] for row in report["tensors"] if not row["identical"]])
```

Both Python readers return `tuldok_weight_identity_v1` in this mode.
Each compared row gives `array`, `parameters` and `identical`. The total
gives the compared parameter count, `changed_tensors` among those
compared and `identical` for the selection, null if inconclusive.
`unread` includes pairs with different dtypes. The scan reads up to
256 KiB per side per chunk with the same local parameter limit as
the numerical scan. See the [three-project comparison](../plans/single-computer-ai-research/m12-exact-weights.md)
for measured costs.

#### Check which inputs a saved score names

For an export made with `products --with-lineage`, the offline
case, seed, condition and switch comparisons check each selected
evaluation against its historical Git benchmark. The input names,
references, named outputs and subject recipe must agree. A constant
baseline must have no recipe link. A conflict stops the comparison
before it reads scores. Use the reported evaluation ID and subject
to find the original export. The reader checks the selected links
again before returning.

You can still compare a subset containing only evaluations.
This check does not open the model or dataset files. To also verify
their bytes, use [an input trace](#trace-a-saved-result-offline) on
the complete export. An older v1 export has no recorded links to
check. Neither check authenticates the inventory or proves which
run the evaluator actually used. Preserve the original inventory
and consult live run history before attributing a result to a fit.

#### Recover a saved matrix comparison

Start here if you received a matrix study and want to know which
validation cases got worse across seeds. Keep the Git history and
a complete `products --with-lineage` export together. Use the SHA-256
of `products.json` from a trusted handoff when available.

```sh
tu compare-saved-seeds "$PROJECT" "$copy" --matrix design.json \
  --expect-inventory "$pin" --limit 5
```

Give the design path relative to the **repository root** at the
evaluation commit. Current edits have no effect. When the export has
several benchmarks ending in `-validation`, put the benchmark name
after the export directory. For example, use `"$copy" span-validation
--matrix design.json`. The command refuses ambiguity, incomplete
panels and selections spanning several evaluation commits.

If the reader asks for a regular file at a commit, check the named
path in that revision of the original repository. A symlink cannot
stand in for a template. Confirm that the project folder has the same
repository-relative path as it did during evaluation. If the template
was absent at that commit, request the matching study and export.
Editing the current checkout cannot repair the historical evidence.

The design supplies the primary metric, seed order and control
(first arm). Tuldok expands it with the historical templates and
checks the generated validation panel and all recipes byte for byte.
It verifies scores, input trees and fit assignments even without a
pin. A pin also checks that you received the intended inventory.
No database or training environment is needed.

The report ranks mean case regressions for each candidate. The
display limit ranges from 1 to 200 and defaults to 20. Every case
still counts. Use `--json` for [run identities and per-seed
differences](script-v1.md#recover-a-saved-matrix-comparison).

Add `--case ID` for a particular validation case. Repeat it for up to
200 distinct IDs, including cases that improved. Alternatively, add
`--follow` to inspect each candidate's displayed regressions and the
largest [loss hidden by averaging](#follow-a-case-across-seeds-and-metrics)
when present. Both options show
each seed's scores and signed difference, with evaluation and fit
IDs for the arms in the design. A named case keeps its full rank
even outside the displayed list.

Use the [explicit comparison](#compare-saved-seeds-offline) for
manual labels or other metrics. Use the managed
matrix report to check compute and uncertainty. This read uses
the declared final template if present and leaves final scores alone.

#### Compare saved seeds offline

For saved seeds, conditions and cases, use the local Python package,
Git and the schema validation dependencies. These three commands and
their Python equivalents work without PostgreSQL, its Python driver
or the training environment. Keep the Git history and the exported
products together. A current checkout alone cannot recover old results.

Which cases got worse across training seeds? Use the Git project
and a trusted, stable export with every evaluation from one commit.
For example, compare two changes to JEPA training with the same
baseline. No database, trainers or network access are needed.

```bash
tu compare-saved-seeds "$PROJECT" "$copy" test sharp_response \
  --arms arm base paired rotated --limit 5
```

```python
from tuldok_project import v1

report = v1.compare_saved_seeds(project, copy, "test", "sharp_response",
                                arms=("arm", "base", "paired", "rotated"), limit=5)
print(report["levels"]["base"]["mean"])
print(report["comparisons"][0]["regressions"])
```

Give the recipe setting, baseline value and every other value in
the benchmark. The default matches distinct text settings. For integers
or switches, specify the type of the setting in the committed recipes.
Keep the labels as strings in Python too.

```sh
tu compare-saved-seeds "$PROJECT" "$copy" span-validation nll \
  --arms window 0 32 --arm-type integer
tu compare-saved-seeds "$PROJECT" "$copy" chars-validation energy \
  --arms gated false true --arm-type boolean
```

```python
report = v1.compare_saved_seeds(project, copy, "plume-validation", "endpoint",
                                arms=("scatter", "false", "true"), arm_type="boolean")
```

Use decimal integers without leading zeros, or lowercase `false` and
`true`. All subjects must use the same type. A JSON number like `1.0`
does not qualify as an integer. JSON and Python reports keep text
keys and add `arm_type` for integer and boolean comparisons.

The reader matches by the integer `seed` setting. Use `--seed-key` or `seed_key=` to change it.
The [same historical checks](#compare-saved-conditions-offline) apply.
Each seed needs one recipe for every arm. All cases and reading labels
must match exactly. Missing scores stop the report.

The report subtracts the baseline from each candidate on matched
readings, averages within each case and then gives every case equal
weight within each seed. Each seed has one vote. The differences can
be more precise than subtracting the displayed arm means. Omission
ranges show the smallest and largest means after dropping one seed or
case. They are unavailable for a single member. They are sensitivity
checks. They do not give confidence intervals.

With at least three seeds, also check the seed median and the
range of means left after omitting any two seeds. The terminal
names a pair attaining each end of the range. If the mean stays
positive after any single omission but the lower end here is
negative, two large improvements together can explain the sign.
Review those fits. Keep the full comparison as the primary result.
With three seeds an omission leaves just one observation.

For each candidate the terminal shows how many matched seeds were
better, worse or tied on that metric. The largest gain and loss
name the lowest seed attaining each extreme, when present. The sign
is always candidate minus baseline. A negative change is a gain for
lower-is-better metrics. These counts describe the recorded fits and
do not establish independence.

`--json` and Python include run identities in `runs` by increasing
seed, absolute scores in `levels` and a `comparisons` entry per
candidate in the requested order. The `by_seed` lists follow the
same order as `runs`. For each candidate `regressed_cases` counts
cases worse on average according to the metric direction. The report
lists up to `limit` of them in `regressions` (1 to 200, default 20).
Largest mean loss comes first, ties by case ID. Check the counts of
better, worse and tied seeds before generalizing. Limits on displayed
examples never change the calculations.

Use `seed_disagreement` to check whether averaging hides a loss.
`worse_on_any_seed` counts cases with at least one strict loss.
`mixed_cases` counts cases with both a strict loss and a strict gain.
`losses_without_mean_regression` counts cases with at least one
loss that tied or improved on average. When this count is positive,
`largest_hidden_loss` gives the `case`, `mean` and `by_seed` deltas
for the largest individual loss among those cases. Equal losses
break by case ID. Otherwise the example is null. Deltas keep the
candidate minus baseline sign and follow `runs` order. A positive
delta is a loss for a lower-is-better metric. These are counts of
cases, even when several seeds lose on one case. For arm comparisons, use `--case` to
inspect the two scores on each seed.

Use up to 128 evaluation products, 200,000 readings for this metric
and 64 MiB of results files combined. The saved comparison is
descriptive. A recorded seed does not prove independence. The export
cannot verify training lineage or prove that the arm setting was
the only difference. Use live `uncertainty` for fit-level inference.

##### Follow a case across seeds and metrics

On a decoder with two attention windows, find the three largest
average increases in negative log likelihood. Inspect the seed rows
to see whether both fits got worse.

```sh
tu compare-saved-seeds "$PROJECT" "$copy" span-validation nll \
  --arms window 0 32 --arm-type integer --limit 3 --follow --verify-inputs
```

`--follow` takes each candidate's displayed mean losses on the first
metric and follows those cases in order across all requested metrics.
It also shows both scores for the largest individual loss on a case
that tied or improved on the first metric across seeds. This extra
case stays separate from the mean ranking and follows the same ID
across outcomes. It can appear even with zero mean losses. To inspect
particular cases regardless of rank, replace `--follow` with one or
more `--case ID` options (1 to 200 distinct IDs). For example, inspect
one scene across four outcomes in the JEPA study.

```sh
tu compare-saved-seeds "$PROJECT" "$copy" test \
  --metrics sharp ordinary sharp_change ordinary_change \
  --arms objective direct jepa --case scene-8000032
```

Each row shows both scores and the signed change for that seed.
Loss rank uses all cases on that metric, even beyond `--limit`.
A tie or improvement has no loss rank. [Python and JSON](script-v1.md#follow-individual-cases)
also expose the scores before display rounding. Treat a case chosen
by its loss as an example for investigation.

##### Verify the inputs behind a seed comparison

First save a complete copy with `tu products "$PROJECT" --save-to "$copy" --with-lineage`.
Keep the Git history for the evaluation and fit revisions. Then run

```sh
tu compare-saved-seeds "$PROJECT" "$copy" span-validation nll \
  --arms window 0 32 --arm-type integer --verify-inputs --json
```

The same option works with `--metrics`. To require a particular copy,
supply `--expect-inventory "$DIGEST"` once with a separately recorded
lowercase SHA-256 of `products.json`. This also enables verification.

The comparison checks each evaluation and every distinct upstream output
tree in its recorded graph. It checks the fit's input links against the
recipe and compares execution definitions including resolved settings
when the fit and evaluation commits differ. The JSON report adds
`verified_inputs` with the project ID, scope, root run IDs, products and
`inventory_sha256`. Unrelated output trees are outside the check.
Missing links, damaged files or a changed inventory fail with exit code
1 and no report. Omit both options for descriptive use of partial copies.

The report also maps each evaluation run ID to a saved fit identity in
`fit_inputs.by_evaluation`. Inspect `fit_inputs.identical_fit_trees` for
groups of fit run IDs with matching output digests. This compares the
complete fit output. Two identical models may have different logs.
Historical fit manifests, recipe definitions and external settings share
one additional 64 MiB allowance across all older revisions.

These checks depend on trusted records. They cannot establish who made
the export, which inputs the trainer actually used, or whether the fits
were independent. The report keeps `fit_lineage_verified` false.

##### Compare mean losses with losses on every seed

Use `--metrics` in place of the single metric argument to see
how consistently each case got worse. For example, after exporting
the validation products of the two-arm image study, run

```sh
tu compare-saved-seeds project saved chars-validation --metrics energy mse agreement \
  --arms gated false true --arm-type boolean --limit 5
```

Choose one to 16 distinct directed metrics in one option. The
first is primary. Every metric gets its own ranking. A case counts
as worse on every seed only when the candidate strictly loses on
that case's mean within each matched seed. A tie on one seed rules
out unanimity. The counts include all cases before the display limit.

For each additional metric the report follows the cases that got
worse **on average** on the primary metric and counts how many got
worse, improved or tied on average on the additional one. It also
counts those that lost on every seed for both. Each metric uses
its own direction and its own groups. Within a metric, the same
reading keys must appear on every arm and seed. Across metrics,
case IDs must match. For example, the JEPA test exports include
two readouts per future for error and one reading per future for
the change between readouts. Group means can conceal differences.
Inspect individual groups before attributing a finding to one readout.

The reader allows 200,000 selected readings by default. For a
larger joint comparison use `--reading-limit N` once with `--metrics`.
Choose 1 to 1,000,000 readings across all selected outcomes, arms and
seeds. Each matched seed must fit within 200,000 readings and all
results files together must fit within 64 MiB. The default and
single-metric positional command keep their existing limits.

Choose only the metrics you need for the question. The reader retains
fewer score objects for a [partial selection](../plans/single-computer-ai-research/b104-selected-scores.md).
It still reads and checks every row of each results file. A duplicate
case, metric and group combination on an unselected metric also
invalidates the comparison.

Multiply evaluations by declared cases by selected metrics for a
lower bound. Grouped outcomes can cost more. For example, Steering
veto has 64 evaluations × 512 cases × 8 outcomes with one reading
per case and outcome. Keep all four changes in the same request.

```sh
tu compare-saved-seeds project outputs veto --arms signal constant clock \
  --metrics cc_deliver cc_omit ck_deliver ck_omit kc_deliver kc_omit kk_deliver kk_omit \
  --reading-limit 262144 --verify-inputs --paired-change describe \
  --pair cc_deliver cc_omit --pair ck_deliver ck_omit \
  --pair kc_deliver kc_omit --pair kk_deliver kk_omit
```

Every selected group counts before case filtering. The reader checks
the declared minimum before parsing scores and the actual rows as
it reads each evaluation. A failed check stops the whole request.
`--limit` only shortens the rankings. Separate requests can answer
separate descriptive questions, but changing the first metric changes
the reference for overlap. Splitting a test family across requests
also loses the common multiple-testing correction.

See [the Python report](script-v1.md#compare-seed-agreement-in-a-saved-export).

##### Restrict the comparison to a known set of cases

When a benchmark contains both fresh and historical cases, compute
the statistics for just the fresh cases by giving their literal ID
prefix and expected count. For example, the steering lottery study
contains 512 of each.

```sh
tu compare-saved-seeds "$PROJECT" "$copy" lottery \
  --metrics lottery learned --arms signal constant clock \
  --paired-change describe --case-prefix fresh- 512 --verify-inputs
```

The reader checks all 1,024 cases and refuses the comparison unless
exactly 512 match. The report names the selection and uses these 512
cases for the means, paired changes and rankings. The display limit
only changes the length of the ranked list. Repeating the comparison
for another prefix reuses the fits. Separate requests share no
multiple-testing correction. See the [Python contract](script-v1.md#separate-fresh-and-historical-cases).

##### Did the same trained models do better under a different policy?

Use `within-arm` for two or more comparable outcomes recorded in
each evaluation on one set of training seeds. For example, a steering
study scores several policies on each starting state. Compare
four-step feedback against two-step feedback and passive drift on
the same countdown fits. Set `pin` to the separately recorded inventory
SHA-256 for the trusted export.

```sh
tu compare-saved-seeds "$PROJECT" "$copy" depth --arms signal clock \
  --metrics lookahead feedback drift --paired-change within-arm \
  --pair lookahead feedback --pair drift feedback --expect-inventory "$pin" \
  --limit 3 --follow
```

This requires all subjects in the committed benchmark to use that
one setting value. It cannot select one arm out of a larger study.
For two training arms use `by-arm`. With only two outcomes, list them
in before and after order and omit `--pair`.

To check whether the same policy change helps more at higher speed,
match each start to its faster version in the same evaluation.

```sh
tu compare-saved-seeds "$PROJECT" "$copy" shift --arms signal clock \
  --metrics near reverse --paired-change within-arm \
  --case-prefix base- 2048 --paired-prefix fast- --expect-inventory "$pin" \
  --limit 5 --follow
```

Each prefix must select exactly 2,048 starts in this example. Use
disjoint literal prefixes with identical nonempty suffixes and group
labels. Tuldok checks the full reading budget and both selections
in one pass. The difference is improvement on fast starts minus
improvement on ordinary starts. A positive difference can mean a
smaller loss. Check both improvements before choosing a policy.
A winner change requires strictly opposite signs for the same fit.

Read the two rankings separately. The first lists ordinary starts
where the second policy did worse. The matched ranking lists starts
where the **benefit declined** at higher speed. Negative always means
less benefit here, even for costs. For example, a saving that falls
from 5 to 2 is a decline of 3 even though the second policy still wins.

With `--follow`, each ranking follows its own five largest losses
from the first metric pair through all requested pairs. Each also
follows its own largest loss hidden by the first pair's mean, if any.
With `--case`
give a first-prefix ID such as `base-720601-100` to inspect that
start in both rankings. The matched lines give both case IDs and
each seed's improvements at the two speeds. The [steering replay](../plans/single-computer-ai-research/b101-case-effects.md)
shows why the distinction matters.

Positive mean improvement always favors the second policy. Individual
case differences are raw after minus before. Check the printed better
direction when interpreting them. The worst cases can regress even
when every fit improves overall. Use `--follow` to see the first pair's
displayed losses for every requested pair, or `--case ID` to inspect
a particular start. Cases from the same fit do not increase the
training seed count. This mode reports descriptive results only.

A policy may win more often and still cost more. The within-arm
report lists the seeds where those conclusions disagree. Compare
the mean size of a gain with the mean size of a loss and inspect
the largest regressions before choosing a rule. Ties contribute to
neither size. The [Python result](script-v1.md#compare-policies-within-the-same-fits)
includes the case counts for every seed in `case_counts.by_seed`.

##### Which arm benefits more from a change?

When two metrics measure the **same outcome** before and after an
intervention on each fit, compare improvement on the same case and
group. For example, the steering reflection study recorded cost
before and after enforcing left–right symmetry. To see whether the
clock policy benefited more than the constant policy, use

```bash
tu compare-saved-seeds "$PROJECT" "$copy" reflection --metrics zero symmetric \
  --arms signal constant clock --paired-change describe
```

Give exactly two metrics in before, after order and two arm labels
in baseline, candidate order. The better directions and declared
units must match. Two missing units are allowed. Confirm that the
outcomes have the same meaning and scale yourself. The comparison
refuses different case or group identities, even when the two
metrics could be ranked separately.

A positive value means **more improvement for the candidate**.
For lower cost, subtract after from before in each arm. For higher
scores, subtract before from after. Subtract the baseline improvement
from the candidate improvement. This can be positive even if both
arms got worse. Calculate this difference at each matched reading,
average groups within each case, then cases within each seed and
finally seeds with equal weight. The display limit only affects
the separate case rankings.

Use `--paired-change by-arm` when you also need to know whether each
arm improved. For example, on the steering schedule export, compare
the learned timing rule with the best fixed target separately for
constant and countdown training.

```sh
tu compare-saved-seeds PROJECT DIRECTORY schedule --metrics best learned \
  --arms signal constant clock --paired-change by-arm --verify-inputs
```

This adds each arm’s mean improvement and counts of seeds that
improved, worsened or tied. JSON also includes each seed's improvement
and the range of means after dropping one seed under `by_arm` for
each requested change. The mode is descriptive. It makes no
independence claim and runs no significance tests.

Use `--paired-change independent-seeds` only if the seed pairs are
independent conditional on this evaluation panel and the null
gives either direction equal probability for each non-tied pair.
This requests input verification and requires a complete export
with lineage. Identical fit output trees across different seeds
stop the test. Different output trees cannot establish independence.
Use `describe` when the assumptions are uncertain.

The exact two-sided sign test drops ties. With no non-ties it has
no p-value. It tests the balance of directions, leaving the size
and mean of the change open. Replays add no independent observations.
Preselect the contrast or account for testing multiple hypotheses.
For details see [the Python report](script-v1.md#compare-paired-improvements).

#### Check several changes on the same seeds

To ask whether steering benefits from an immediate response and
whether a one-step delay matters, request both comparisons together.

```bash
tu compare-saved-seeds "$PROJECT" "$copy" feedback \
  --metrics zero once delay1 delay3 frozen --arms signal constant clock \
  --paired-change describe --pair zero once --pair delay1 once
```

This ranks all five outcomes and computes two paired improvements
using one read of each evaluation. The first metric still determines
the primary case ranking. Specify one to 16 pairs in the order you
want them reported. Both names must appear in `--metrics`. Reversing
a pair counts as repeating it. Units, direction and group labels
must agree within each pair. One incompatible pair stops the request.

With `--paired-change independent-seeds`, each test also reports a
Holm-adjusted p-value accounting for all the requested pairs. Choose
the family before inspecting the results. Splitting a family across
requests or picking pairs after seeing the rankings can give misleading
evidence. The tests share data. The order of the options sets display
order only. Apply any prespecified stopping rule separately.

#### Compare saved switches offline

Did changing the encoder or the predictor alter the gap between two
training objectives? Use the saved evaluations and historical Git
checkout from the [paired intervention example](../plans/single-computer-ai-research/w65-paired-switches.md).
Here both components start at 97. Every fit uses the same training
windows. Matching by the training seed would conflate different fits.

```bash
tu compare-saved-switches "$PROJECT" "$copy" test sharp_field \
  --arms objective center jepa --factors encoder_seed predictor_seed \
  --anchor 97 --average-over future continue turn --majority increase
```

```python
from tuldok_project import v1

report = v1.compare_saved_switches(
    project, copy, "test", "sharp_field", arms=("objective", "center", "jepa"),
    factors=("encoder_seed", "predictor_seed"), anchor=97,
    average_over=("future", "continue", "turn"), majority="increase",
)
print(report["mean"], report["majority"]["first"]["failed_omissions"])
```

Both the anchored and grid forms accept `--verify-inputs` or
`--expect-inventory "$DIGEST"` to [check saved fits and their inputs](#verify-the-inputs-behind-a-seed-comparison).
This includes extra grid cells even when the summary uses only matched switches.

Give two integer recipe settings and their shared starting value.
For each other observed value supply both arms after switching the
first setting, the second and both together to that value. Include
both arms at the starting point. A complete square grid also works.
Extra cells in that grid are checked and reported, excluded from the
matched switches. Use the same subject argument and recipe execution
apart from these settings and the arm. The [limits, arm types and
historical checks](#compare-saved-seeds-offline) apply.

Use one score per case or give the sole group field and every expected
level (2–64) with `--average-over`. Each level within each case and each
case within each cell have equal weight. The gap is candidate minus
baseline in the original metric units. A positive change increases
that gap, even for a metric where lower is better. The interaction is
the joint change minus the two separate changes.

Check **Arm means** in the text output before interpreting a wider lead.
Each row lists the two setting values and then the baseline and candidate
means. If both means got strictly worse or strictly better than their
own starting scores, the row says so. The check uses unrounded values
and the metric's declared direction. A tie or opposite movements leave
the row unmarked. These are descriptive changes. The matched rows share
an anchor and give no significance test.

Python and `--json` return `tuldok_saved_switches_v1`. Read `cells` for
settings, evaluation identities, absolute means and gaps. Read
`changes` for each alternative, `mean` for their equal-weight average
and `omissions` for averages leaving each alternative out in turn.
`first` and `second` follow the requested factor order.

Optionally predeclare a direction with `--majority increase` or
`--majority decrease`. A factor passes if every single change goes in
that direction and its mean exceeds half the joint mean in that
direction, both overall and after each omission. The joint mean must
also have that direction each time. Both or neither can pass. With
one alternative the verdict is unavailable. The alternatives share
the anchor, so this sensitivity check establishes neither statistical
significance nor independent replication. Inspect the training code
for coupled changes before attributing a result to one component.

##### Separate variation across a complete grid

Use `--grid` when each setting was varied independently across all
levels. For example, in a steering experiment the policy sees either
a constant or a clock. Each pair uses the same initial weights,
training starts and action sampling stream. To find out which
setting most often changes the winner, run

```sh
tu compare-saved-switches project saved sources late \
  --arms signal constant clock --grid init starts seed
```

Give two to four integer settings in the desired order. Each must
have at least two distinct levels. Different factors can have
different levels. Include both arms at every combination, up to 64
pairs. A missing cell stops the report. The other execution settings
and subject argument must match across arms and cells. Use the same
`--average-over` rule as for anchored switches on grouped readings.
The anchored form still takes `--factors` and `--anchor`. Its
`--majority` rule applies only to those switches.

For each cell Tuldok subtracts matched readings, then averages them
to get the candidate minus baseline gap. A reversal means two gaps
have strictly opposite signs when only one setting changes. Each
unordered pair counts once, including ties in the denominator.
Every cell has equal weight. The reader splits squared deviations
from the overall mean gap into main effects and interactions. For
a subset of settings it groups cells by those coordinates, sums the
squared deviations of the group means weighted by group size and
subtracts all lower-order components. Dividing by total variation
gives the share. An interaction means a setting's effect depends
on another setting. Constant gaps have undefined shares.

A large interaction share alone can mislead. For example, on a
4 × 4 × 4 grid interactions occupy 54 of 63 degrees of freedom.
Even if the same gaps were randomly reassigned to cells, the
expected interaction share would be 54/63, or 85.7%. For a
nonconstant grid the expected share of each component is its
number of independent contrasts divided by the cell count minus
one. Each factor contributes its level count minus one contrasts.
Multiply those counts for an interaction. This is the exact mean
over uniform permutations, a reference for the scale of each term.
It gives neither a significance test nor a null model for training.

Python and `--json` return `tuldok_saved_grid_v1`. Read `levels` and
each cell's `coordinates` in `factors` order. Each component records
`degrees`, `share` and `shuffled_mean`. The corresponding totals for
all interactions are `interaction_share` and `interaction_shuffled_mean`. The `cells` retain
both evaluation identities, arm means and the gap. The `summary`
contains the mean gap, component shares, total interaction share
and reversal counts. Each entry in `omissions` removes one level of
one factor and recomputes the summary on the remaining grid. A
factor reduced to one level has no contrasts left. Shares are
`null` if all remaining gaps are equal.

These summaries describe the chosen levels and observed cases.
They cannot establish that settings were applied as declared.
Cells can share random streams, data and weights. Omission ranges
measure sensitivity. They are not confidence intervals.

#### Compare saved conditions offline

For a complete two-by-two panel use a trusted, stationary
[saved copy](#saving-current-products) and the Git checkout that holds
its evaluation commit. The project database and training environment
can be absent. For example, in the plume readout replication run

```bash
tu compare-saved-conditions "$PROJECT" "$copy" test sharp \
  --arms objective direct jepa --change method magnitude density \
  --split future continue turn
```

```python
from tuldok_project import v1

report = v1.compare_saved_conditions(
    project, copy, "test", "sharp", arms=("objective", "direct", "jepa"),
    change=("method", "magnitude", "density"), split=("future", "continue", "turn"),
)
print(report["pooled"]["change"]["mean"], report["interaction"]["mean"])
print(report["pooled"]["reversals"]["candidate_to_baseline"])
```

The first triple selects two values of a top-level recipe setting.
Use the same [arm types](#compare-saved-seeds-offline) as for saved
seeds. The default is text. The change and split labels stay text.
Tuldok pairs all subjects of the benchmark by their integer
`seed` setting. Use `--seed-key` or `seed_key=` for another top-level
name. The evaluation commit must declare a different recipe per
subject and each recipe must consume `{settings}`. Within an arm the
run specification and subject argument must agree across seeds after
resolving any committed settings file and removing the seed.
Differences **between** arms can include other settings. Check both
recipes before attributing a result to one intervention.

You can keep settings inline or use `run.settings_file`. For seed,
condition and switch comparisons Tuldok reads the file from the
evaluation commit, relative to its declared code root. A local edit
or deletion will not change a saved comparison. Restore missing
history before retrying. Settings must be regular files containing
JSON objects. Git links are refused. A recipe and its settings file
may each use up to 1 MiB. The panel allows 64 MiB for the combined
definitions and settings, counting a shared file once per recipe
even when Git reads the contents just once.

The last two triples identify two measurement group keys and the exact
labels expected for the metric. Every evaluation must have one numeric
score in each of the four cells for every case, with the same case IDs,
no additional labels and a declared `cases.count`. The reader checks
each selected output tree against its inventory digest while capturing
the results. It checks project identity, the committed benchmark and
the roster and rejects missing subjects, duplicate pairs, scratch or
adopted runs, and mixed evaluation commits. It cannot identify a
substituted panel with the same count and IDs across all evaluations.
The default check excludes training outputs. To include the fit and
its recorded dependencies, add `--verify-inputs` or supply a trusted
`--expect-inventory "$DIGEST"`. The [seed verification rules](#verify-the-inputs-behind-a-seed-comparison)
also apply when you select particular cases. Unrelated benchmarks
remain outside the check.
See [which input links are checked](#check-which-inputs-a-saved-score-names).

The gap is candidate minus baseline in the metric's own units.
Each `levels` entry reports the gap before and after, then their
difference (after minus before). `pooled` gives both split labels equal
weight. `interaction` subtracts the first level's change from the second's.
Every contrast pairs within a case and seed before averaging cases
and seeds equally. A positive change favors the baseline for a lower
is better metric. Check the two original gaps to see who led.

`pooled.reversals` counts cases where the winner changes from before
to after, using the declared metric direction. For example,
`candidate_to_baseline` requires JEPA to win on magnitude and direct
to win on the density route. `baseline_to_candidate` checks the reverse.
First average the paired gaps over the two split labels within each
case and seed. Both wins must be strict. Ties stay in the denominator.

* `case_mean` counts cases where the gaps averaged across seeds
  show that reversal.
* `strict_majority` counts cases where more than half of all paired
  seeds individually show both wins. `unanimous` requires every seed.
* `both` counts cases passing the mean and strict majority checks.
* `by_seed` counts cases with both wins for each seed in `pairs` order.
  A zero mean count can coexist with individual reversals.

Add `--json` for `tuldok_saved_conditions_v1`. The `pairs` list gives
both inventory rows in ascending seed order. Each summary gives
`mean`, `by_seed` in that order and sign counts for seed and case means.
`omit_one_range` gives the smallest and largest mean after dropping a
whole seed or case, or null for a singleton. These ranges measure
sensitivity. They have no confidence level. The report is descriptive.
Use the original project history and training code to investigate
actual seed use, data independence and shared fits.

To inspect one family under both commands, append
`--case scene-8000030 --case scene-8000043` to the example above.
Repeat `--case` for more distinct IDs, or use `--all-cases` for every
case in ID order. Python accepts `case_ids=[...]` or `all_cases=True`.
Unknown or repeated IDs fail the request. Every evaluation and case
must still pass the full checks. The original summaries always use
the whole panel.

Either option adds `case_details` in the requested order. Each entry
has `case`, `pooled` and two `levels` in split order. Within a level
or the pool, `before` and `after` each contain the `baseline` and
`candidate` mean scores, the mean paired `gap` and a `by_seed` array
of the same three measurements in `pairs` order. A gap subtracts
baseline from candidate on each matched reading before averaging.
Use the recorded gap when rounding or cancellation might hide a
difference. Terminal output shows means. JSON includes each seed.
The [paired reading check](../plans/single-computer-ai-research/b65-paired-readings.md)
shows how pooling can hide changes within either level.

Limits are 64 seed pairs, 200,000 selected measurements and 64 MiB
each for combined result files and combined recipe definitions with
settings. Exit 0 returns a complete report. Invalid data, missing
history or unsupported panels exit 1 without a partial report.

#### Compare saved cases offline

Use a trusted Git project and its [saved outputs](#saving-current-products).
Choose one benchmark and two distinct subject names from `products.json`
when comparing models.

```bash
tu compare-saved-cases "$PROJECT" "$copy" plume-final \
  plume-scatter-s17 plume-gather-s17 endpoint --limit 12 --json
```

Python accepts the same selection through
`v1.compare_saved_cases(project, directory, benchmark, subject, baseline, metric, limit=20)`.
The benchmark can be a bare name or a reference. Keep the project at
its original location **within** the repository. Each evaluation
commit must contain the project manifest with the saved ID and the
same benchmark definition, byte for byte. Later checkout edits do
not change the metric direction or the results path. Scratch and
adopted evaluations lack the required provenance.

The reader captures each declared results file (up to 64 MiB) while
checking that evaluation's full output tree against the inventory.
Protect the inventory separately. For a lineage export the reader
also [checks input declarations](#check-which-inputs-a-saved-score-names).
The report identifies the selected
evaluations and the committed definition. It cannot establish the
identity of upstream fits, datasets or the training environment.
Check the live lineage before attributing a change to a model.

For two policies scored in **one evaluation**, omit the baseline
subject and give its metric instead. This ranks lookahead minus cheap.

```bash
tu compare-saved-cases "$PROJECT" "$copy" lookahead timing-clock-228 \
  lookahead --baseline-metric cheap --limit 3
```

Use two distinct metrics for the same outcome, with matching units
and better direction. Check the scale yourself if units are undeclared.
Omit `--also`. You can still average or trace grouped observations.
The [single evaluation report](script-v1.md#compare-two-readings-in-one-evaluation)
puts the counts and rows or trace under `ranking`.

The `tuldok_saved_cases_v1` report counts every distinct case and
full group key for the chosen metric. It ranks finite matched pairs
from largest decline to largest improvement. Differences always
subtract baseline from candidate. Equal changes sort by case ID,
then group. `--limit` selects 1 to 200 rows (default 20).
`omitted` counts further measured pairs. The counts separate worse,
better and tied pairs from one-sided keys and unavailable scores.
`missing_examples` keeps up to ten gaps in candidate file order,
then baseline-only gaps, including reported reasons.

Exit 0 means all observed keys paired with numeric scores and the
distinct case count agreed with any declared `cases.count`. Exit 3
returns a report with `complete` false for incomplete coverage.
Keys absent from both files can escape detection. Missing history,
changed outputs, an invalid selection or invalid values fail with
exit 1 and no report. No training or evaluation code runs.

To see whether the worst predictions also lost mass accuracy, add
`--also mass` to the example above. Repeat `--also METRIC` or give
Python a list or tuple such as `also=["mass", "response"]`. Choose
up to 16 distinct metrics in total. Each must declare a better
direction and have measurements on both sides.

With additional metrics the `tuldok_saved_case_metrics_v1` report
shares both evaluations and the historical benchmark. Read
`metrics` in request order. Each item has its own direction, ranking,
limit, counts, gaps and completeness. Check case and group keys
before comparing rows across rankings. Even complete rankings can
describe different groups. Exit 3 means at least one incomplete
metric. Invalid requests produce no partial answer. To recover the
original reports in Python, use

```python
shared = {k: v for k, v in report.items() if k not in ("format", "metrics")}
reports = [dict(format="tuldok_saved_cases_v1", **shared, **m) for m in report["metrics"]]
```

#### Rank case means over a complete group

A plume family has two futures. To compare the models on whole
families, average both futures **before** ranking. Keep each readout
method separate. From the [replication](../../examples/plume-jepa/REPLICATION.md)
checkout and export run

```sh
tu compare-saved-cases "$root/project" "$root-outputs" test jepa-s227 direct-s227 sharp \
  --also ordinary --average-over future continue turn --limit 200 --json
```

In Python give `average_over=("future", "continue", "turn")` to
`v1.compare_saved_cases`. Supply one declared group field followed by
all its expected levels as 2 to 64 distinct text labels. Tuldok checks
the recorded levels on both sides. It computes each subject's equal-weight
mean within each case and remaining group, then subtracts and ranks.
The limit applies to those means. Here each metric has 64 families
and two methods, so 128 comparisons cover all 256 paired readings.

The `tuldok_saved_case_means_v1` report always has a `metrics` list,
even for one metric. Read `average_over.field` and `average_over.levels`
to recover the aggregation. Counts refer to comparisons of means.
Check `omitted` and join by `case` and remaining `group` before comparing
outcomes. Rankings can differ. A missing case count, different case
IDs, uneven groups, unexpected or absent levels or a missing value
fails the whole request with exit 1. Use the raw ranking to diagnose
coverage. Tuldok cannot detect a remaining group absent everywhere
or decide whether the levels deserve equal scientific weight.

#### Trace final regressions through earlier observations

To find the five largest final declines, give the grouping field and
all its levels in observation order. For example, on the full JEPA
steering timeline, compare the same student with two starting teachers.

```bash
tu compare-saved-cases "$project" "$outputs" test jepa-s97-t71 jepa-s97-t97 field_forecast \
  --trace-over update 0 8 32 64 128 256 512 687 --also raw_forecast --limit 5
```

In Python pass `trace_over=['update', '0', '8', '32', '64', '128', '256', '512', '687']`
to `v1.compare_saved_cases`. The last listed level determines the ranking
for each metric. The reader uses your order, including for nonnumeric
labels. Check it against the experiment. It cannot infer chronology
from labels. Give 2 to 64 distinct levels and a benchmark with a
declared case count. The reader requires both subjects to have a
numeric measurement for each case and combination of levels, with
the same identities across requested metrics.

Each case keeps its other group labels. To give one score per plume
in this example, add `--average-over future continue turn`. This
averages scores within each update before computing differences.
Use a different field for averaging and tracing. An entirely absent
case or group may be undetectable if another replaces it.

The `tuldok_saved_case_traces_v1` report records `trace_over` and
`average_over` (null if unused). For each metric, `pairs` counts case
and remaining group combinations per level. Each displayed row
contains a `trace` of paired scores and candidate minus baseline
differences. The `levels` counts cover every pair before the display
limit. Each level counts regressions, improvements, ties and
`persistent` regressions. A persistent regression is worse at that
observation and every later listed observation. A tie breaks the
sequence. This describes the observations you supplied. It says
nothing about steps between them or independence across fits.

#### Compare two saved builds

Use two private, stationary [exports](#saving-current-products) from the
same project. No database, training code or original checkout is needed.

```bash
tu compare-products "$before" "$after"
tu compare-products "$before" "$after" --limit 500 --check-weights python --json
```

Python exposes `v1.compare_saved_products(before, after, limit=50, check_weights=None)`.

If you recorded SHA-256 digests of the two `products.json` files at
export time, supply both when you compare. The first digest covers
the **before** directory and the second covers **after**. Pass the
digests separately from the copies you want to check.

```bash
tu compare-products "$before" "$after" --expect-inventory "$before_sha" \
  --expect-other-inventory "$after_sha" --check-weights numpy --json
```

Tuldok checks the exact inventory bytes before reading products,
during any requested weight scans and again before returning the
report. A missing partner, repeated option or mismatch exits 1
without a report. Omitting both trusts the inventories in the
directories. A digest establishes agreement with the recorded
bytes. It cannot identify the author.

The `tuldok_product_diff_v1` report pairs products by reference and subject,
in sorted order. Each product has both inventory rows (null for an absent
side), `same_run`, a state of added, removed, changed or unchanged, path
and difference counts, and a list of changes. Each change gives a relative
path and before and after SHA256 digests, `directory` for a directory or
null for absence. A renamed producer counts as removal and addition, even
with no files. The report counts shared run IDs separately. A reused ID
with contradictory inventory data fails verification.

`identical` requires the same producers, relative paths, entry types and
file bytes. It ignores run IDs and revisions. Check origins before inferring
whether a build actually reran. The default exit is 0 after a successful
comparison. Add `--require-identical` for exit 3 on differences. Invalid
exports or failed scans exit 1 without a report.

`--limit` (1–10000, default 50) caps path details globally. Even when
`truncated` is true, both exports must verify in full and counts cover
all paths, including empty directories. Comparison supports up to 50,000
entries and 8 MiB of encoded relative names per product per side.

`--check-weights python` or `--check-weights numpy` also runs a
[local numerical scan](#compare-saved-weights-offline) on each **displayed**
changed `.safetensors` file present on both sides. Check `weight_scans`.
A byte change may reflect header formatting alone. `values_equal` compares
finite values by tensor name and shape, ignoring metadata. It is null
for incomplete coverage, nonfinite inputs or an unknown maximum change.
A zero difference involving 64-bit integer tensors is also inconclusive
because float64 can round distinct integers together. Scan results never
override byte differences. For sharded models, compare the indexes with
`compare-saved-weights` to account for tensors moving between files.

#### Compare saved weights offline

Pass a [saved product directory](#saving-current-products) instead of a
live project. Both paths are relative to their own run output. Each run
selector accepts a full reference matching one product, a run ID or
a unique prefix of at least six lowercase hexadecimal characters.
Use the run ID for benchmarks with multiple subjects.

```bash
tu compare-saved-weights "$copy" recipes/plume-scatter-s17 model.safetensors \
  recipes/plume-gather-s17 model.safetensors --json
```

For two runs in one copy, add `--expect-inventory "$copy_sha"` to
require that exact `products.json`. When comparing separate copies,
the first digest refers to the **candidate** and the second to the
**baseline**. Give both digests or omit both. For example, to
compare a training run with the output of its replay, use

```bash
tu compare-saved-weights "$replay" recipes/fit model.safetensors \
  recipes/fit model.safetensors --other-directory "$original" \
  --expect-inventory "$replay_sha" --expect-other-inventory "$original_sha" \
  --engine exact --json
```

Use digests recorded independently of the received files. As with
[build comparisons](#compare-two-saved-builds), a mismatch blocks
the report. Verification covers the full selected trees and leaves
the contents of unselected runs unchecked.

The baseline defaults to the same inventory. Supply `--other-directory`
for a separate baseline. In Python use the same arguments in the same order.

```python
from tuldok_project import v1

scan = v1.compare_saved_weights(new_copy, "recipes/fit", "model.safetensors",
                                "recipes/fit", "model.safetensors",
                                other_directory=old_copy)
print(scan["saved_products"], scan["coverage"], scan["total"])
```

The [local scan](#scan-large-checkpoints-locally) limits, layer selection,
engines and exit statuses apply. The JSON report adds `saved_products`.
Its `candidate` and `baseline` each contain the selected inventory row
and `project_id`. Inspect `scratch` and `adopted` before citing a commit.
Neither the original profile nor a training runtime is needed.

Keep trusted copies free of other writers. Tuldok checks each inventory
and its directory membership, then verifies the complete selected output
trees before and after the scan. A damaged checkpoint in a selected
tree blocks the scan even when you choose just one layer. Missing or
ambiguous selections and failed verification exit 1. Use `verify-products`
to check the contents of every run. The inventory supplies the expected
digests and does not authenticate the author or the training process.

### The fields a run kept

`fields` and `field_compare` read a product as the operations above do: the
same confinement, nothing written, a damaged file refused `unsupported`.
Nothing runs a model or a solver; only kept files are read.

**A product keeps fields** when the top of its directory holds
`field-index.json`:

```json
[{"run_id": "…", "cases": [{"member_ordinal": 0,
   "predicted": {"name": "pressure-prediction.npy", "bytes": 32896, "sha256": "…"},
   "reference": {"name": "pressure-reference.npy",  "bytes": 32896, "sha256": "…"},
   "mask": null, "time_units": "not_applicable"}]}]
```

- A list of entries, each an object with a list `cases`; anything else is a
  damaged index, refused `unsupported` (an index over 4 MiB is refused
  `too-large`). Each case names a `predicted` and a `reference` file by
  `name`: a plain file name at the top of the same product (no `/`, `\`, `!`
  or `..`), an `.npy`.
- Every other key of a case is optional and kept as given for display
  (`details`). `sha256` is not checked. `bytes`, when given, is compared with
  the file's size, and a mismatch is shown (`bytes_mismatch`), not refused.
- `mask`: null, or `{"name": …}` of a boolean or integer `.npy` of the same
  shape; true or non-zero is inside. With a mask the figures are over the
  inside only, and the outside is NaN in the slices.
- Both files are `.npy` of a number type (floats or integers, not booleans),
  of the same shape, of one to four axes and at most 16,777,216 values each.
  A case that is not so is listed with the reason, and `field_compare`
  refuses it `unsupported` (`too-large` for one over the size).
- **Which case it is.** When the product holds `probe.json` of `format`
  `probe_v1`, a case's `member_ordinal` is looked up among its `members` (by
  each member's `ordinal`, else its position): the case is named by the
  member's `frozen_reference.member_id`, and its split is
  `frozen_reference.split`, else the member's `split`, else the probe's.
  Otherwise a case is named by its position, `case N` (`entry E case N` past
  the first entry), and has no split.
- **What the run reported.** Every JSON file at the top of the product (at
  most 4 MiB) whose `format` ends `_diagnostic_v1` gives its top-level
  numeric fields whose names end `relative_l2`, as `reported`. They are shown,
  never used to compute anything.

**`fields`** takes only `run` and answers `kept` (whether there is an index),
`cases` and `reported` (each `{file, field, value}`), and `more` (true when
more than 10,000 cases are held; the first 10,000 are listed). Each case has
`entry` and `case` (its positions), `name`, `split` (or null), `predicted`,
`reference` and `mask` (file names, or null), `shape` and `dtype` (null when
the files could not be read as far as that; `dtype` is "float32 / float64"
when the two differ), `comparable`, `details`, and `reason` when it is not
comparable and `bytes_mismatch` (the names) when a size differs.

**`field_compare`** takes `entry`, `case`, `axis` (the axis cut across; by
default the last), `index` (one position per axis, as `array_slice` takes it;
those of the axes drawn are ignored; by default the middle) and `mean_free`
(false by default). A one-axis field is drawn as one row (`axes` `[0]`), a
two-axis field whole (`axes` `[0, 1]`); `axis` is then null. A field of three
or four axes is drawn through the last two axes other than `axis`, the
positions on the others given by `index`. Beyond 256 rows or columns the slice
is subsampled by one stride, as `array_slice` is. It answers `entry`, `case`,
`shape`, `dtype`, `axes`, `axis`, `index`, `rows`, `columns`, `stride`,
`mean_free`, `reference_f32`, `predicted_f32` and `error_f32` (base64 of
little-endian 32-bit floats, row by row; cells outside the mask NaN), `range`
(the lowest and highest finite value of the reference and the prediction in
the slice together, or null), `error_limit` (the largest absolute finite
error in the slice, or null) and `figures`. The error is predicted minus
reference; with `mean_free` each field's mean (over the inside) is taken from
it first, in the error only: the two fields are shown as they are.

`figures` are over the whole field, not the slice: the cells inside the mask
whose two values are finite. `count` (those cells), `nonfinite` (non-finite
values inside, of either field, left out), `max_abs_error`, `mean_error`,
`rmse`, `relative_l2` (the error's norm over the reference's; null when that
is zero) and `mean_free_relative_l2` (the same with each field's mean removed
first; null when the reference is constant). They are computed in 64-bit
floats with `math.fsum` and `math.sumprod`; a figure that would overflow is
null, as all of them are when no cell counts. A case's figures are kept while
its files are unchanged, so asking for another slice reads only the slice.

### A model's structure

A run's **model graph** is the file `model-graph.json` at the top of its
product, or beside one of its weights files (see above). The project's own
training script writes it, once, with an example input, where the model's
code runs: Tuldok never imports or runs a project's model. The optional
helper `tuldok_log.graph.export_graph(model, example_inputs, path)` writes it
for a PyTorch model (with `torch.export`, else `torch.fx`, else the module
tree alone); a script may also write it itself.

```json
{"format": "tuldok_model_graph_v1", "complete": true, "reason": null,
 "method": "torch.export", "torch": "2.8.0+cpu", "model": "nets.Net",
 "inputs": [{"name": "x", "shape": [2, 1, 8, 8], "dtype": "float32"}],
 "tensors": {"stem.weight": {"shape": [4, 1, 3, 3], "dtype": "float32", "kind": "parameter"}},
 "nodes": [{"id": "conv2d", "kind": "operation", "operation": "aten.conv2d.default",
            "module": "stem", "tensors": ["stem.weight", "stem.bias"],
            "inputs": [{"shape": [2, 1, 8, 8], "dtype": "float32"}],
            "outputs": [{"shape": [2, 4, 8, 8], "dtype": "float32"}],
            "attributes": {"padding": [1, 1]}}],
 "edges": [{"from": "x", "to": "conv2d", "input": 0}],
 "modules": {"path": "", "class": "nets.Net", "parameters": 1234, "children": [
   {"path": "stem", "class": "torch.nn.modules.conv.Conv2d", "parameters": 40, "children": []}]},
 "notes": []}
```

- Required: `format` (`tuldok_model_graph_v1`), `complete`, `tensors`,
  `nodes`, `edges`, `modules`. `complete` false means only the module tree
  was written; `reason` says why, and `nodes` and `edges` are not read.
- `tensors` are the model's parameters and buffers by the names of its
  `state_dict` (the names of its weights file), each `shape`, `dtype` and
  `kind` (`parameter`, `buffer` or `constant`).
- `nodes`, each after the nodes it reads: `id` (unique, not beginning
  `module:`), `kind` (`input`, `operation` or `output`), `operation`,
  `module` (the path of the deepest module it ran in, `""` for the model; a
  path the tree does not list is read as its nearest listed parent),
  `tensors` (names in `tensors` it reads), `inputs` and `outputs` (each
  `shape` and `dtype`; a size is a whole number, or the name of a symbol),
  `attributes` (optional: numbers, booleans, strings, null or short lists of
  those). `edges` go `from` a node `to` a node; `input` is the position among
  the values of `to`.
- `modules` is the tree of the model's modules, rooted at path `""`; each
  child's path extends its parent's; `parameters` counts every parameter
  under a module.
- Bounds: 32 MiB (refused `too-large` beyond), 20,000 nodes, 100,000 edges,
  20,000 modules, 64 deep, 100,000 tensors, 64 tensor names and 16 inputs or
  outputs per node, 16 axes, 16 attributes, 1,024 characters per string. A
  file that is not UTF-8 JSON (`NaN` and `Infinity` are not JSON), not of the
  format, or past a bound is refused `unsupported`, saying what.

**`model_graph`** takes `depth` (0 to 64; by default 1 when the graph has more
than 200 operations, else 64), `open` and `close` (module paths, at most
2,000 each). A module's depth is its count of dotted parts; it is open when
named in `open`, or when its depth is at most `depth` and it is not named in
`close`. An operation inside a closed module is shown as the shallowest
closed module on its path: a node of kind `group`, id `module:<path>`, with
`operations` (how many it holds), `tensors` (those its operations read, at
most 64, and `tensor_count`), `parameters` (the module's), and `inputs` and
`outputs` (the values that cross into and out of it). Edges between the
same two shown nodes are one, with `count`; an edge inside a group is
dropped; each carries the `shape` and `dtype` of the first value it carries.
The answer also gives the file's `path`, `complete`, `reason`, `method`,
`torch`, `model`, `inputs`, `notes`, `counts`, the `modules` tree, the
`tensors`, the `depth` used and `open` (the modules open in effect). A run
with no graph file is not refused: `path` is null, `modules` null and the
rest empty (as `fields` answers `kept` false), so a page can ask every
model's product. `model_graph_overlay` and `model_graph_compare` refuse such
a run `not-found`.

**`model_graph_overlay`** takes `kind`: `parameters` (a module's from the
tree; an operation's, the sizes of its tensors that are parameters),
`outputs` (the values an operation gives; a module's, the sum over its
operations; null for a symbolic size), `operations` (how many run in a
module), or `change`, with `against` `start` (the `initial-` file beside the
weights file) or `run` (with `other_run`), and optionally `path` and
`other_path` (weights files; by default the first readable one). The change
of a module is computed from `weights_compare`'s rows of the tensors under
it, `sqrt(sum difference_norm^2) / sqrt(sum other_norm^2)`, null when none
is compared, when the other's norm is zero or a norm is not finite. It
answers `kind`, `unit`, `modules` and `nodes` (a number or null each),
`low` and `high`, and for `change` `against`.

**`model_graph_compare`** takes `other_run` and matches the two trees'
modules by path: each module of either, in this tree's order then the
other's, with `status` `same`, `changed` (its class differs, or a tensor
directly in it changed shape or is on one side only), `added` (here only) or
`missing` (there only), both classes and parameter counts, `reshaped`,
`only_here` and `only_there`; and `counts` by status.
### Stopping at a safe training boundary

For a planned interruption of a running committed recipe, use
`tu cancel FOLDER RUN --checkpoint`. A participating trainer chooses
when it can save all the state needed for continuation. The default
`tu cancel FOLDER RUN` still requests immediate cancellation.

For a committed foreground fit, start with
`tu build FOLDER recipes/fit --checkpoint-on-interrupt`. On the first
Ctrl+C the supervisor gives a registered trainer up to ten seconds to
save. A second Ctrl+C, SIGTERM or ordinary cancellation ends the wait
and starts the usual termination procedure. Disk and wall limits stay
in force. Unregistered commands still stop immediately. Use one recipe
job and no sweep. This choice applies only to this build.

Check `tu run FOLDER RUN --verify-checkpoints` for the saved step.
A confirmed stop is cancelled and the build returns exit code 1.
An ordinary zero exit after the interrupt cannot publish a fit or
launch downstream tasks. If the trainer cannot save in ten seconds,
use `tu cancel FOLDER RUN --checkpoint` from another terminal in
advance to give it more time within the run limits.

In **Train**, open the running recipe and choose **Save checkpoint and
stop** once the trainer registers. Confirm the request. You can reload
the run while it waits for the trainer. **Cancel run** can interrupt a
save and lose progress since the last checkpoint. When the run ends,
check **Stop details** for the verified step. Select the saved state
and **Review continuation** before requesting approval.

To catch a damaged file earlier, open the interrupted recipe and
choose **Check checkpoint files**. The initial list reads manifests.
The optional check reads up to eight recent saves and 8 GiB of state.
If a broken receipt prevented listing, the check can still find intact
saves. Read the status of each step, choose a verified one and check
its distance from the last logged update. An omitted or oversized
save remains unchecked. A retry clears the previous choice.

The check applies to this open drawer. Opening the run again starts
with the manifest list. Approval, input compatibility and staged file
verification still apply. For the same audit from a terminal use
`tu run FOLDER RUN --verify-checkpoints`.

Agents with the `cancel` scope can call `project.request_checkpoint_stop`
with `run` set to the full 32-character run ID. The result has the same
fields as the CLI JSON below. While the trainer is registered,
`project.progress` reports `run.checkpoint_stop` as `ready` or `requested`.
Reading progress never requests a save. The field can disappear as the
trainer exits. Check the final run and inspect `project.training` version 2 for
`recovery.checkpoints` before planning a continuation.

The checkpoint option refuses queued runs, scratch builds and commands
outside a registered training loop. Success means the request was
placed. It does not wait or force a save. With `--json` it returns
`id`, `reference`, `subject`, `state`, `checkpoint_requested: true` and
`already_asked`. Repeating a pending request has no additional effect.
Training can progress during command startup and may finish first.
A trainer that stops polling may never respond. Ordinary cancellation
and all resource limits still apply.

Use [CheckpointStop in the trainer](../../examples/continuation/README.md#save-before-stopping).
Its context registers the run ID in `checkpoint-ready` under the
private run directory. Tuldok creates the empty `checkpoint-request`
there. After publishing the state, the trainer writes `checkpoint-stopped`
with the step and identity and exits with status 75. After cleanup the
builder checks the receipt, run ID and checkpoint bytes. A verified
stop records a cancelled run without a product. A failed save or
unverifiable acknowledgement preserves failure. A zero exit follows
ordinary completion rules. This protocol relies on trusted trainer code
to serialize the correct state. It cannot prove what Python saved.

Check the final state and saved steps with
`tu run FOLDER RUN --verify-checkpoints` after the interruption.
Review the continuation separately. A crash during saving still
requires a previously published checkpoint.

### Reserve time to save before timeout

For an unattended fit, set wall hours and the checkpoint warning
in the recipe editor under Resources, or add both to `run.resources`.
For example, this recipe asks to stop five minutes before an eight-hour
limit.

```json
{
  "wall_hours": 8,
  "checkpoint_before_timeout_seconds": 300
}
```

Commit the recipe before building. Check the margin in the plan.
It must be at least one second and shorter than the explicit wall
limit. Allow for the longest remaining update, the full save and
process shutdown. The launcher measures elapsed time from command
startup, including model construction and restoration. Each attempt
gets a new timer, including a reviewed continuation. A margin that
leaves too little time for startup and training can lead to repeated
short attempts. Estimate commands keep their own limits.

When the warning is due, the launcher uses the same registered
trainer protocol as [a manual request](#stopping-at-a-safe-training-boundary).
It retries registration until the time limit. A trainer can finish
first, miss the warning or ignore it. The hard timeout, cancellation,
disk and GPU checks still apply. Unsupported trainers continue under
the ordinary limits. A verified stop records a cancelled run with a
checkpoint. Review it before resuming. No automatic restart occurs.
The warning applies to each recipe launch, including sweep trials.
It does not protect against earlier pruning or a separate sweep budget.

### Continuing training from a checkpoint

The [CPU PyTorch example](../../examples/continuation/README.md) shows how
to resume at the next microbatch and compare the trajectory. A log entry
marks an event on a curve. Continuing an optimizer requires its saved state.
Replaying a study to verify evidence is a separate operation.

**Publication.** Use the standard-library module `tuldok_log.checkpoints`
in a fresh local Linux output directory controlled by one training attempt.
Call `publish(output, step, write, compatibility=key, parent=None)`. The
trainer's callback writes one complete, nonempty state into a seekable
binary stream and leaves it open. Use an integer step from 0 through
2⁶³−1 and a printable, nonblank compatibility key up to 512 characters.
The trainer chooses the key to cover serialization, data, architecture,
runtime, settings and training clocks. Keep secrets out of it. Supply a
previously verified earlier `Checkpoint` as the parent on continuation.

Each `checkpoints-v1/step-N/` contains `state` and `<identity>.json`.
The identity is the SHA-256 of the manifest bytes. The manifest records
`format` (`tuldok_checkpoint_v1`), `step`, `compatibility`, `run_id` from the
launcher or null, `parent` identity or null, state length `size` and payload
`sha256`. Its JSON uses sorted keys, ASCII escapes, compact separators and
one trailing newline. The limit is 8 KiB. Extra keys and files are rejected.

Pass `window=meter.summary()` to `publish` or `CheckpointWriter.save`
after a measured update to bind the work so far in **this attempt** to
the payload. This opts into `tuldok_checkpoint_work_v1` in the same slot.
It adds exactly one field, `window`, a counted `tuldok_work_v3` training
measurement without scheduled phases or a `tuldok_work_v4` prefix
from `meter.checkpoint_window()`. Between scheduled saves the explicit
`meter.stop_window(step)` returns a `tuldok_stop_window_v1` prefix
with the periodic fields and an additional integer `stop_step` equal
to the slot. Only checkpoint readers accept this prefix. It cannot
replace a final work report. See the
[checkpoint schedule rules](#interrupted-training-in-a-matrix).
The checkpoint identity covers it. Older readers that only support
unscheduled prefixes reject the scheduled measurement.
Use a fresh meter after restoring. Declare zero warmup on that meter.
The first attempt includes all warmup. Read `checkpoint.window` for a
copy of the measurement. Omit the argument for the original manifest
and identity, whose `window` property returns `None`. Older readers
reject the measured format as unsupported. Upgrade the trainer and
runner together before opting in.

After the trainer returns, the writer flushes the stream. For states of
64 MiB or more it can run the state file sync on one helper thread while
reading the same file to calculate the digest. A single available CPU or
an unavailable worker keeps these operations serial. Both must succeed
before the manifest is written. A save still pauses the trainer until
publication completes. Finish all writes in the callback.

The writer syncs both files and the private staging directory before
renaming the directory into place. Writers serialize publication and
never replace an occupied step. Successful return requires a final sync
of the parent directory. If that fails, `PublicationUncertain` means the
rename succeeded but durability is uncertain. Inspect the step and identity
before proceeding. Private `.writing-*` and `.retiring-*` directories left
after a crash can consume disk space. Discovery ignores them. Preserve
them for inspection and never edit a completed product.

**Selection.** `discover(output)` checks metadata and lengths and lists
receipts by step. It refuses more than 10,000 directory entries. Use
`inspect_checkpoint(output, step)` to inspect a specific step independently.
The context manager `open_checkpoint(output, step, identity=expected,
compatibility=key)` checks the pinned identity, compatibility and complete
payload digest before yielding a read-only stream. Missing, changed or
incompatible state stops the operation. There is no automatic fallback.
Each verification pass and private copy reads at most the state size
in the receipt. Publication hashes at most the size observed after
flushing the trainer's writes. If another writer appends during these
checks, Tuldok rejects the size change. The trainer still controls how
much it serializes and what it reads from an opened stream.

Only load checkpoints from trusted sources. A digest cannot establish
authorship.

**Independent setup.** For large checkpoints you can pass
`prepare=build_trainer` to `open_checkpoint`. This no-argument callable
runs on the calling thread after identity, compatibility and size checks.
The reader may hash the pinned file on a helper thread while you construct
the model and optimizer. It waits for both operations and rechecks the
file before giving you the stream. The callback receives no checkpoint
data. It can run even if the digest fails, so use it only for private
setup that is safe to discard. Keep it free of training, publication,
retention and any operation waiting for exclusive access to the file.

With one CPU, less than 64 MiB of state or no available helper thread,
verification precedes setup. Omitting the callback keeps the usual
synchronous read. Let failures propagate and discard the trainer on
error. Write the continuation confirmation only after the context
closes successfully and all training state has been restored.

**Retention.** `CheckpointWriter(output, compatibility=key, parent=selected,
keep_last=K)` chains successive `save(step, write)` calls. Omit the limit
to retain all. A positive K keeps the latest K saves this writer made.
It retires older saves only after successful publication. It checks file
identity and change times and protects readers holding open streams.
A `RetentionError` carries the new save as `published`. Inspect the cause.
For a busy reader retry `writer.prune()` after the stream closes. These
rules rely on local Linux directory locks, rename, sync and reliable
change times.

**Project inspection.** For a recipe, `run FOLDER RUN --json` and the
`training` operation include `recovery` with a `status`, `count` and the
last 200 `checkpoints` by step. Each entry gives `step`, `identity`, `bytes`
and `parent`. The plain run command shows the latest listed identity.
The status is `none` for no saves, `listed` for manifest and length checks
bound to this run, `invalid` for rejected metadata or a foreign run,
`unsupported` for unknown formats and `unavailable` for busy or inaccessible
storage. Inspection never loads state. An inventory alone cannot authorize
execution or establish compatibility.

**Work to repeat.** On an interrupted run, compare the step gaps in
Train before selecting a save. For example, at a last logged step of
3,670, continuing from 3,500 spans 170 steps. Continuing from 3,000
spans 670. Ordinary terminal output shows the latest gap. The explicit
check below shows the gap for each verified save. The continuation
plan includes the selected gap. Staging reads the log again.

The listing and explicit check include `last_logged_step` when a
bounded read finds a usable final complete metric record and there
is a listed or verified save. An unfinished line is ignored. Each
such save then includes `logged_step_gap`, the last logged step minus
the saved step, or null if the log ends earlier. Missing and null gaps
mean unknown. Zero means the recorded steps coincide. Sparse logs can
miss later work, and the trainer defines what a step measures. These
observations never select a checkpoint or establish its integrity.

For each save, `logged_interval_seconds` measures the trainer's elapsed
time from the metric at the saved step to the last complete metric in
that attempt. It includes pauses and saving between records. It cannot
tell you the compute lost or how long restarting will take. Both rows
must occur in the last 128 KiB plus two bytes. Steps must increase and
time must never go backwards over the observed interval. A missing or
null interval means unknown, even when the step gap is available.
Tuldok never interpolates between sparse records.

**Resource failures.** For a command that exits with a positive status,
check `problem` in `tu run FOLDER RUN --json`. Tuldok looks at the last
8 KiB of stderr for a reported storage or quota error, Python memory
error or CPU allocator failure. A PyTorch archive close error can mask
an earlier disk error. Tuldok checks the chained cause in that case.
These hints contain fixed guidance. They do not repeat trainer messages
or classify signals as memory failures. Missing or incomplete logs can
leave the cause unknown.

Check the free space and quota for both the output and temporary
directories. Allow room for a staged copy of the selected payload and
for the next save before retention removes older ones. For host memory
failures, check process limits, RAM and data loader settings. Resolve
the constraint before selecting a checkpoint. A failed copy during
staging starts no trainer. On storage exhaustion, the staging diagnostic
reports the error number and payload size. Extra space is required for
metadata. Retry from the original run after restoring space. A hint
never starts a retry or certifies a checkpoint.

**Reviewed continuation.** Select one checkpoint of an interrupted committed
recipe. To look up the recipe and checkpoint identity locally, choose
a run ID or unique prefix of at least six characters and a listed step.

```sh
tu run FOLDER RUN
tu plan FOLDER --continue-at RUN STEP --save-review FILE
tu build FOLDER --review FILE
```

For a possible continuation, the run shows up to eight recent steps
and a preview command. A continued attempt must have saved a later
step than it restored. If no listed step qualifies or the recorded
restore failed verification, inspect the earlier attempt shown by
`tu run` before planning. A missing report after builder exit still
allows review against the retained copy and trainer confirmation.
Use `tu run FOLDER RUN --json` for the recorded list. The preview never
chooses a different step. It resolves the full run and manifest
identity before review. Check the displayed values. Planning alone
does not load trainer state or start a run. Only `plan` accepts
`--continue-at`. Use it without a target or another selection.

**Check and review the highest published step.** When you know
which interrupted run to use, you can check one checkpoint and
save a plan in a single request.

```sh
tu plan FOLDER --check-latest RUN --save-review FILE
```

Use a fresh private path outside the project and Git. Review the run,
step, identity, training code and gap from the last log. If you agree,
use `tu build FOLDER --review FILE`. Only the saved selection can run,
even when a higher step appears later. A second plan with
`--check-latest` inspects the files again and can select a later step.
You can include `--parent-commit FULL_COMMIT` to review the original
code. The option belongs to `plan` and accepts no other selection.

The local reader closes the project before hashing up to 8 GiB. It
chooses the highest numbered published slot of the named run, ignoring
unfinished writes. It checks the run binding, manifest, size and digest
before reopening the project for normal review. If this slot fails
verification or does not fit the budget, planning stops. There is no
automatic retry from an older step. A verified payload still needs
compatible inputs, a successful staging check and confirmation from
the trainer. To compare earlier saves, use the full audit below.

**Check payloads before planning.** A same-size change can leave a
checkpoint listed. If a damaged manifest prevents listing, older
saves can still be intact. To check recent files of a stopped,
interrupted committed recipe locally, run

```sh
tu run FOLDER RUN --verify-checkpoints
```

This checks up to eight published slots. It allocates the 8 GiB
state budget newest first and returns results in that order.
A failed hash counts toward the limit. An oversized slot is skipped
and smaller earlier slots can still be checked. With at least two
eligible states of 64 MiB or more and two available CPUs, the check
can read two states concurrently. Nothing is deserialized or staged.
The project is closed before reading state.

After hashing, the check reopens the slots to confirm their receipts
and file metadata. A changed state loses its verified identity.
A busy, unrecognizable or replaced checkpoint directory prevents
a trustworthy inventory.
Keep files stationary. These checks can detect changes during review,
but files can still change after their final check.

With `--json`, the run includes `checkpoint_check` in place of the
unchecked `recovery` listing. [Python returns the same check](script-v1.md#check-recent-training-checkpoints).
Its `format` is `tuldok_checkpoint_check_v1`. It includes the full
`run` ID, published `count`, `omitted` older slot count, `byte_limit`,
`status` and a `checkpoints` list. Each entry records a step and status.
The optional `unpublished_writes` count covers names reserved for
in-progress saves. The check never opens them. Cancellation during
a save may leave such an entry. It has no verified step or identity
and cannot be selected. Only published slots affect `count`, `omitted`
and the verification status.

The reader checks the published step numbers and the number of
in-progress saves again before returning. If they change during the
check, wait for the transfer or restore to finish and retry. This
also applies to steps outside the selected range. A result describes
the saves at inspection time. Continuation still has to verify the
selected identity during staging.

| Status | Meaning |
| --- | --- |
| `verified` | Manifest, run binding, size and state digest agreed. Includes `identity` and `bytes`. |
| `invalid` | Incomplete, malformed or changed checkpoint |
| `wrong-run` | Run identifier missing or different |
| `unsupported` | Unknown checkpoint format |
| `unavailable` | Could not open, lock or read safely |
| `over-budget` | State exceeds the remaining budget |

The CLI exits 0 only for overall `verified`, when at least one
checkpoint exists and all published slots verified. For `empty` or
`incomplete` it still returns the report and exits 1. An earlier
verified slot can appear in an incomplete report. The text preview
pins one such identity explicitly with `--continue-from`. Review
the step and lost work before deciding. No fallback is automatic.
Verification checks local consistency. It cannot authenticate an
untrusted trainer, prove compatibility or guarantee that the files
will remain intact. Approval and staging checks still apply.

If you already know which identity to expect, pin it from the start
using the full run ID and the step and identity from the same entry.

```sh
tu run FOLDER RUN --json
tu plan FOLDER recipes/NAME --continue-from RUN STEP IDENTITY --save-review FILE
tu build FOLDER --review FILE
```

Keep FILE outside the project and its Git repository. A direct
`tu build FOLDER recipes/NAME --continue-from RUN STEP IDENTITY` also
displays the choice before confirmation. For the service, pass the same
`continuation` object with `run` (32 lowercase hex digits), `step` (integer)
and `identity` (64 lowercase hex digits) to `plan` and `request_build`,
along with the plan's `review` on the request. The selection is part of
the approval. Ordinary builds, retries and study replay never choose a
checkpoint automatically.

**Continue after changing the trainer.** By default, the current committed
trainer must still match the interrupted run's declared dependencies.
To resume with the original code, copy the full `commit` from
`tu run FOLDER RUN --json`. Use **Review with original code** in Train,
set `continuation.parent_commit` in Python or the service, or run

```sh
tu plan FOLDER recipes/NAME --continue-from RUN STEP IDENTITY \
    --parent-commit COMMIT --save-review FILE
tu build FOLDER --review FILE
```

The choice is part of the approval. Only the interrupted run's own commit
is valid, using all 40 or 64 lowercase hex digits. Its Git object must
remain available locally. Tuldok runs from the verified archive. You can
keep staged edits, uncommitted files and later commits in place. This
choice covers code in the archive. The project definition, connected
runtime and recorded input runs must still match. Declare all code and
data dependencies. An arbitrary program can still read outside the archive.

If the recipe already has a current product, that product stays selected.
Inspect the new attempt with `tu run FOLDER NEW_RUN --json`. Its
`product.current` is false. If there was no current product, the new
product becomes current. Status still evaluates it against today's
checkout and can report it as out of date.
Use [products --from-run](#saving-an-earlier-run) to copy the new
result without changing the selection.

In the workspace, open the interrupted recipe run under **Train**.
Under **Continue training**, choose a checkpoint and select **Review
continuation**. The initial choice is empty. Check the step, byte count
and full identity against the intended save. The address holds the
selection so a reload can request a fresh plan for the same checkpoint.
Review only reads the plan. **Request build** submits the selected plan.
Use **Save for approval** to hold it for a later decision. The request
drawer shows the parent run, step and identity. The `build_requests`
listing includes `continuation` only on requests with a checkpoint
selection. The full request keeps the choice in `covers.continuation`.
Open the request on Train to approve it. A fresh plan from a cancelled
continuation keeps that choice. Use the CLI for steps above
9,007,199,254,740,991, which the browser cannot represent reliably.

The Python client also carries this selection through retries. As with
other local Python requests, the owner reviews it before a worker can run.

```python
from tuldok_project import v1

with v1.Project(folder, request=True) as project:
    selected = dict(run=run_id, step=step, identity=identity)
    preview = project.plan("recipes/fit", continuation=selected)
    request = project.submit(preview, key=request_key)
```

Use a fresh 32-character lowercase hex request key for a new decision.
Keep the same preview and key to reconnect after a lost reply.

The source attempt must have ended as failed, cancelled, timed-out,
over-disk or unknown with no live processes detected. Choose a command
recipe with the same definition and exact input runs already built. A
continuation without `parent_commit` also requires pending work.

A continuation plan warns when this process would inherit a different
`PATH`, `HOME`, `USER`, `LOGNAME`, `LANG`, `LC_ALL` or `TZ`. It names
added, removed and changed settings without printing values. For
example, a parent launched in an isolated environment can have no
`LC_ALL` while the current shell supplies it. Check how the original
trainer was launched. Never copy untrusted environment values into a
shell. A setting supplied by the recipe overrides inheritance. The
actual launcher checks the full runtime again and refuses a mismatch
before copying a checkpoint. Review and execution can happen in
different processes.

Keep the recorded sources, settings, environment and runtime variables.
An unrelated commit can change the snapshot ID. Tuldok checks declared
dependencies, so declare every file the trainer reads. The trainer still
checks its own compatibility key. This operation excludes scratch builds,
adopted inputs, sweeps, private local inputs and environment overrides.

After approval, Tuldok stages an independent verified copy in the new run
directory. Allow enough space in the run's disk budget for that copy as
well as logs, checkpoints and outputs. With at least two available CPU
cores, staging can use one helper thread to verify the source while copying
payloads of at least 64 MiB. Both readers use the same pinned file. Tuldok
checks the completed copy independently before starting the trainer.

The trainer receives three extra
arguments, `--resume-from DIRECTORY --step STEP --identity IDENTITY`.
Reserve those flags in the recipe. Read the checkpoint from DIRECTORY
through `open_checkpoint` and restore all training state before proceeding.
Write `{output}/continuation.json` as a regular UTF-8 JSON object of at
most 4096 bytes containing the selected `parent_run`, `parent_checkpoint`
and integer `restored_step`. Additional fields such as `restore_seconds`
are allowed. This is the trainer's assertion of restoration. Only a
trajectory comparison can test a trainer's numerical behavior.

Tuldok checks the staged state again when the command ends, including
failure, timeout and cancellation. A damaged copy or missing or mismatched
confirmation prevents product publication. The new run records the
selection under `continuation` even if it failed. Follow `continuation.run`
to see the preceding attempt in the workspace or with `tu run`.

Run details in the service and `tu run FOLDER RUN --json` can include a
`restoration` object when the builder has finished. Its `status` is
`not-staged` if copying could not finish, `damaged` if the post-run check
failed, `unconfirmed` if the copy was made but restoration could not be
confirmed, or `confirmed` if both the copy and the trainer's report passed.
This is separate from the command's own outcome.

- `checkpoint_bytes` gives the selected state size. `staging_seconds`
  measures preparation of the copy including integrity checks.
  `verification_seconds` measures the final check of the staged state.
  `restore_seconds` comes from the trainer. Omitted, invalid or unmeasured
  durations appear as null. These times exclude queueing and retraining.
- A trainer can additionally report `construction_seconds` in
  `continuation.json` for model, optimizer and scheduler setup. Measure
  wall time and exclude that same interval from `restore_seconds` when
  setup overlaps verification. For example, 0.8 seconds of construction
  concurrent with 0.5 seconds of verification, followed by 0.2 seconds
  of loading, gives 0.8 seconds of construction and 0.2 seconds of
  additional restore time. If the field is absent it stays absent in
  run details. Invalid values appear as unknown. Both fields are
  trainer observations. Neither determines checkpoint acceptance.
- `last_logged_step` comes from the last complete line in a bounded read
  of the parent's training metrics. `logged_step_gap` subtracts the
  selected step. The gap is null if the last step is unknown or earlier
  than the checkpoint. With sparse logging or unfinished updates the
  amount of work repeated can exceed the gap. Staging also records
  `logged_interval_seconds` from the same read of the parent log.
  This can differ from the preview if the log changed before staging.
- A confirmed continuation can also include `first_after_checkpoint`
  and `first_after_parent`. Each records the first observation of a
  logged `step` strictly above that threshold and the elapsed `seconds`
  from the start of staging. The clock includes waiting for the GPU,
  command startup, restoration and work through the observation. It
  excludes review and planning. The parent threshold is its last
  logged step and requires a known gap.

The builder reads the last complete metric on launcher ticks (normally
about half a second apart) and once when the launcher returns. It stops
reading once it has seen the applicable thresholds crossed. For example,
after restoring step 24 from a run that logged through 26, seeing step 25
still leaves repeated work. Seeing 27 crosses both thresholds if that
was the first reading. Sparse logging, scheduling and cleanup can delay
observation. The timings cannot establish exact update durations or
prove the use of new samples. A missing observation is null. Older records
and unconfirmed restorations omit these fields.

For confirmed continuations, compare these observations with
`first_logged_after_checkpoint` and `first_logged_after_parent`
in the run's `restoration` object. Each gives the first recorded
`step` above that boundary and `log_seconds` from the metric's `time`
field. Tuldok's Logger starts this clock when the trainer creates it.
For example, a child restored at 600 can log 601 first, while the
launcher first sees 609. If the parent logged through 750, the first
metric past the parent might be 751. Sparse logging can skip earlier
optimizer steps. Do not subtract the trainer's log time from the
launcher's staging clock to estimate recovery cost.

After the child exits, the builder reads up to the first 128 KiB
and examines at most 1,024 complete metric lines in order. It stops at
an invalid step or time, repeated or decreasing step, or decreasing
time. A missing boundary, unsafe file or insufficient prefix leaves
the corresponding answer null. The check never fills gaps from later
samples. Older reports omit the fields. Inspect both readings using
`tu run FOLDER RUN` or the restoration details in the workspace.

To continue again from an interrupted child, select a later save than
the restored step. The child's confirmation must still match. A recorded
verification failure rules out that child even if someone later edits
its confirmation. For older runs or a builder that disappeared before
recording the result, Tuldok also requires the child's retained staged
copy and verifies it before launch. If that copy is gone, choose an
earlier verified attempt. Published products retain the
usual freshness checks. Replay of an experiment can reuse a current product
or build the declared recipe from the beginning. A portable evidence
receipt does not grant access to the author's private training state.

### Verify the selected checkpoints behind a result

Start with the run ID of a successful evaluation or a committed
fit. To get the evaluation ID, look for the benchmark row in
`tu cases` or the matching subject in `tu products`.

```sh
tu run project SCORE_RUN --verify-restores
tu run project SCORE_RUN --verify-restores --json
```

This includes `--lineage`. The reader follows original input IDs,
even after later training replaces a product. It closes the project,
then hashes the exact selected states in the interrupted attempts.
It checks the manifest identity, producing run, step, size and content
digest, and reopens each slot after all hashes to detect replacement.
The reader neither runs model code nor deserializes trainer state.

Read `restore_check` in JSON. `verified` means all recorded selections
had confirmed restoration reports, matching trainer confirmations
and intact selected checkpoint files.
`empty` means the complete lineage recorded no restores. `incomplete`
means the evidence was insufficient. Only `verified` exits zero.
A truncated or unavailable history prevents all file checks.
Inspect `lineage_state` and `issues` first. The bounds are 64 input
runs, 64 checkpoint selections and 8 GiB of state across all selections.
Tuldok charges this budget in the order shown. With multiple CPUs
available it can check two states of at least 64 MiB each at once.
It rechecks the selected files after both readers finish. Changing a
file during verification can invalidate that selection. Always verify
again before continuing training.

Each check identifies the successful `fit`, the restoring `child`
and the interrupted `run` that supplied the state. The child can
itself be an interrupted attempt. A verified file includes its
`bytes` and `manifest_parent`. That digest can point to an earlier
save in the same attempt, even one since retired. Trace the recorded
selections to follow actual continuations across attempts.

Each check separates three kinds of evidence.

* `restoration` gives the historical database record.
* `confirmation` checks the restoring child's retained
  `output/continuation.json`. A value of `matched` means the parent
  run, checkpoint identity and integer step matched the selection
  before and after the state checks. The file identity and contents
  were stable across the two reads. `unavailable` includes missing
  historical confirmation, unreadable or mismatched evidence, links
  and files larger than 4,096 bytes. `changed` means the second read
  failed or differed. Inspect the named child's original output or
  recover it from a verified backup. Rerun the check after repair.
* `status` describes the selected parent checkpoint file.

A file can pass while the overall check is incomplete. Earlier
readers omitted `confirmation` and relied on the historical report.
Recheck old results before claiming the confirmation is still present.
The check cannot establish that the file never changed before the
first read or that it will remain available after the second.

For the checkpoint itself, a missing slot or busy file may be `unavailable`.
A partial slot or changed state may be `invalid`. An unexpected
producer or manifest gives `wrong-run` or `wrong-identity`.
`unsupported` and `over-budget` mean the file could not be checked
under this format or budget. Inspect the named run and retain the
original receipt. No alternative step is chosen.

Use `--verify-checkpoints` separately on a stopped recipe to inspect
recent saves for recovery. Verifying the history of a score does
not check unrelated slots, confirm the score or prove the trainer
restored its internal state correctly.

### Distinguish CPU work from time waiting to run

When updates slow down, time the same part of each update with the
optional host probe. Include `tuldok_log/probes.py` in the trainer's
declared sources. This context needs no PyTorch import. Use the
existing logger and inspect the three series beside loss in Training.

```python
from tuldok_log.probes import host_timing

with host_timing() as clocks:
    loss = train_one_batch()
log.log(step, loss=loss, **clocks)
```

| Scalar | Seconds measured |
| --- | --- |
| `host_elapsed_s` | Elapsed host time across the block |
| `host_thread_s` | CPU time used by the calling thread, excluding other workers |
| `host_runnable_s` | Increase in the calling thread's recorded Linux scheduler wait while ready to run |

Enter and leave on the same thread. Read the dictionary after a
successful exit. Missing, malformed or decreasing scheduler counters
give a null wait. A zero means no recorded increase. Counter support
and resolution vary by system. The clocks are sampled separately and
can disagree near the boundaries, especially over short blocks. Do
not treat their difference as a measurement of data loading or IO.

Compare repeated windows at the same batch size and sequence length.
Increasing runnable wait can help explain a slowdown without identifying
the competing task. Thread time includes Python and native work on
that thread. It cannot tell you why that work changed. The probe
never synchronizes the device. On an asynchronous accelerator the
host can finish dispatching long before the device finishes computing.

### Inspect one optimizer update

The optional `tuldok_log.probes` module runs inside a trusted eager
PyTorch script. For example, after restoring a verified checkpoint,
run an update with your usual forward, backward, clipping and optimizer
step inside the context.

```python
from tuldok_log.probes import observe_update

with observe_update(model, optimizer, modules=['blocks.0'],
                    parameters=['blocks.0.output.weight']) as observation:
    train_one_batch()
print(observation['parameters']['blocks.0.output.weight']['delta']['l2'])
```

Select exact names from `named_modules()` and `named_parameters()`.
Choose up to 16 of each, including at least one parameter. Each selected
module must run once and return one dense floating-point tensor. Each
activation and the combined parameter selection are limited to
4,194,304 values. For an update with multiple forwards or recomputation,
select only parameters by passing `modules=[]`. The context requires one
step without an optimizer closure. It removes the hooks on exit.

The result contains output activations, gradients presented to the
optimizer, parameters before the step, changes across it, learning rates
and any recorded Adam first and second moments and step counters after
the update. Gradients can already be clipped. Summaries include shape,
dtype, mean, RMS, L2 norm and largest absolute value. The delta is
computed in FP64. Missing gradients, nonfinite values and invalid shapes
fail the diagnostic. Missing moment entries mean unavailable.

`attention_row(query, keys, allowed)` reconstructs one head at one
position using scaled dot products and a boolean mask in which true
allows a key. Supply a vector of up to 1,024 values, up to 4,096 key
vectors of the same width and one mask value per key. Results include
probabilities, eligible key count and entropy in nats. This describes
standard attention before dropout. Custom scaling, score biases and
other attention mechanisms require their own calculation.

These calls allocate temporary storage, use FP64 reductions and can
synchronize the device. They return plain data to the script. They do
not publish an artifact or prove which checkpoint was loaded. Record the
exact run, save identity and inputs with observations. For a worked
comparison see [the decoder study](../../examples/byte-decoder/README.md#inspect-an-intermediate-checkpoint).

### Find the first difference after a restart

Start from the ID of a successful resumed recipe or a benchmark run
that scored it. Supply a separate uninterrupted log from the same
experiment. Choose the final step in advance. For a 48-update decoder
run, keep the original control log outside every attempt's output
directory.

```sh
tu run FOLDER RUN --check-trace control.jsonl 48
tu run FOLDER RUN --check-trace control.jsonl 48 --trace-tolerance loss 1e-7 1e-6 --json
```

```python
from tuldok_project import v1

report = v1.check_restart_trace(folder, run_id, "control.jsonl", through=48,
                                tolerances={"loss": (1e-7, 1e-6)})
print(report["first_retained_mismatch"])
```

For a score, Tuldok follows only the recipe recorded for the original
benchmark subject. A newer fit can occupy the same recipe. The optional
`score` object identifies the benchmark run, reference, subject, commit
and original `fit` run ID. The top-level `reference` still names the
recipe. Constant subjects, missing links and inconsistent inputs cannot
select a fit. This checks the recorded assignment and the logs. It does
not verify evaluation results, weights or checkpoint payloads.

Each trainer writes `trace.jsonl` under its own output. Log one JSON
object per update starting at 1, or at the restored step plus one.
Include the integer `step` and the same 1–64 fields throughout.
Log the sample sequence or a digest alongside loss and optimizer
measurements so that a changed batch can be distinguished from a
numerical difference. For example, a run restoring step 26 could start
with this line.

```json
{"step":27,"offsets":[342,754],"lr":0.0002,"loss":2.314}
```

Use strings, booleans, integers, finite floats or flat arrays of
these values. Each UTF-8 line including its final newline must fit
in 64 KiB. All traces together must fit in 512 MiB. Use distinct
regular files. Keep each attempt and its restoration confirmation.
Tuldok reads each restoring run's `continuation.json` before comparing
the logs and checks its contents and file identity again at the end.
If a confirmation is missing, invalid or replaced, the check names
the affected run and returns no verdict. Restore that run's original
confirmation and retry. Keep the files stationary throughout the check.
The check requires a complete confirmed history with increasing
positive checkpoint steps before the final update. Missing or extra
control steps, incomplete retained steps and malformed logs fail
the check. Sparse progress logs cannot substitute for these traces.

The `tuldok_restart_trace_v1` result lists attempts from oldest to
newest with run IDs, commits, selected checkpoints, file digests,
retained ranges and counts. Each row past the selected checkpoint
counts as repeated work. If a parent logged through 30 and the child
restored step 26, both attempts are checked against control steps
27–30. Only the child's rows for those steps were retained.

- `first_difference` includes differences allowed by a tolerance.
  Comparison uses decoded values and types. Set absolute and relative
  tolerances only for scalar float fields. The larger of the absolute
  limit and the relative limit times the larger magnitude applies.
  All other fields, including arrays and integer offsets, must match.
- `first_mismatch` identifies the earliest step outside tolerance,
  breaking ties by oldest attempt. The CLI exits 3 for `different`,
  even when only discarded work changed. Exit 0 means `exact` or
  `within-tolerance`. Invalid evidence or usage gives no verdict.
- `first_retained_mismatch` isolates changes on the final training
  path. It is null when `retained_match` is true. Inspect the named
  fields and run before attributing cause.

The check reads trainer records without loading weights or executing
the trainer. Agreement covers only recorded values. Verify checkpoint
integrity and compare final models separately.

### Which objective changes the optimizer update?

When a trainer combines two losses, measure how removing each one
changes the step from the same state. A large gradient at a model
output can have little influence on a particular weight. In the
trusted training script, capture the same named parameters before
and after each one-step intervention.

```python
from tuldok_log.probes import step_effects

def snapshot(model):
    return {"weight": model.output.weight.detach().clone()}

report = step_effects(before, neither=zero_gradient_result,
                      first=first_loss_only, second=second_loss_only,
                      both=normal_update)
```

Each input maps names to **parameter values**. Supply one to 16
parameters totaling at most 4,194,304 values per snapshot. Keep each
parameter's shape, floating-point dtype and device fixed. Use dense,
nonempty tensors in separate storage for that name in each snapshot.
Clone them before another update can change them. The probe detaches
tensors and reduces in FP64, one parameter at a time. Allow memory for
the snapshots, temporary reductions and any trainer-owned state.
Device operations can synchronize.

The trainer must start every branch with the same weights, optimizer
moments, step count, buffers, random state, batch and schedule. Restore
any gradient accumulation or scaler state. Use the original coefficients
and clipping rule. In the zero-gradient branch set both coefficients
to zero with gradients present. An optimizer can skip a parameter with
a missing gradient. Preserve the ordinary update for continuation.
The probe only compares supplied values. It cannot establish their
provenance. For large models replay from a checkpoint sequentially and
save only the selected tensors.

The result gives the selected value count and these joint statistics.

| Field | Meaning |
| --- | --- |
| `update_l2` | Distance from the initial parameters to the normal result |
| `zero_l2` | Distance traveled even with zero loss gradients |
| `first_removal_l2` | Distance between normal and second-only results |
| `second_removal_l2` | Distance between normal and first-only results |
| `removal_cosine` | Cosine between the two removal vectors, null if either has zero length |
| `interaction_l2` | Norm of both minus first minus second plus neither |

The two removal distances need not add to the update length. Report
the training step and checkpoint alongside the numbers. The
[plume example](../../examples/plume-jepa/optimizer_effects.py) runs
the four branches on a small deterministic CPU model.
[See its results](../plans/single-computer-ai-research/m9-optimizer-effects.md).

### Separate shared forecast errors from response errors

Use two outcomes for the **same case**, such as the same initial frame
followed by two different commands. Match the order in predictions and
targets. The trainer owns the pairing and the choice of physical units.

```python
from tuldok_log.probes import paired_error

# One pair per call. Both tensors have shape (2, height, width).
row = paired_error(predicted, truth)
print(row['shared'], row['response'], row['total'], row['gain'])
```

Both inputs must have the same shape `(2, *sites)` with at least one
site axis. Use dense floating tensors on one device, at most 4,194,304
values per input. The probe detaches and reduces in FP64 on that device.
It returns ordinary numbers. Run it on selected cases since temporary
buffers and synchronization can slow training. Average rows across
cases to weight cases equally. Putting several examples on a site axis
pools their energies and changes the weighting.

For a pair of fields, the midpoint is their mean and the response is
half their difference. Divide squared errors by the mean squared norm
of the two targets. The ratio is dimensionless.

| Result | Meaning |
| --- | --- |
| `sites` | Number of elements in one outcome |
| `shared` | Normalized squared error in the midpoint |
| `response` | Normalized squared error in the response |
| `total` | Sum of squared errors divided by sum of target energies. Equals shared plus response up to rounding |
| `gain` | Predicted response projected onto the true response divided by its squared norm. One reproduces that component |
| `off_axis` | Part of response error perpendicular to the true response, with the same normalization as total |

To see which sites contributed, pass `regions` as a dense int64 tensor
on the same device. Supply one label from 0 through 15 per site with
exact shape `target.shape[1:]`. Both outcomes use the same labels.
For instance, a false response can occur entirely in empty space.

```python
import torch
from tuldok_log.probes import paired_error

target = torch.tensor([[1., 0.], [2., 0.]])
forecast = torch.tensor([[1., 1.], [2., -1.]])
row = paired_error(forecast, target, regions=torch.tensor([0, 1]))
empty = row['regions'][1]
assert empty['signal'] == 0 and empty['response'] == row['response']
```

The optional `regions` list has one row per observed `region` in ascending
label order. Read the label from the row since unused labels are omitted.
The `sites`, `shared`, `response` and `total` values sum to the respective
whole-field values up to rounding. All regions use the same whole-field
denominator, even when one has zero target energy. Each region's `signal`
is its squared true response divided by that denominator. Divide it by
the sum of regional signals to obtain its share when the sum is positive.
A region can dominate the error simply because it contains most of the
change. [The plume example](../research/jepa-response-regions.md) tests
for that distinction. Region reductions use extra temporary storage and
device synchronization. Sample cases when running inside a trainer.

When the targets coincide, gain and off-axis error are undefined
(`None`). The full response error still measures any spurious change.
Zero total target energy, a target response lost to underflow, nonfinite
results and incompatible shapes raise `ValueError`. These are squared
ratios. They differ from averaging relative L2 errors of separate
forecasts. [See the controlled JEPA experiment](../plans/single-computer-ai-research/m10-paired-errors.md).

### Measure movement across periodic boundaries

For two scalar fields on the same periodic grid, estimate how far the
center moved along each axis. A peak moving from cell 7 to cell 1 of an
eight-cell ring travels two cells in the positive direction.

```python
import torch
from tuldok_log.probes import periodic_displacement

pair = torch.zeros(2, 8)
pair[0, 7] = pair[1, 1] = 1
axis = periodic_displacement(pair, min_concentration=0.15)['axes'][0]
assert axis['state'] == 'measured' and abs(axis['cells'] - 2) < 1e-10
```

Use a dense floating tensor of shape `(2, *sites)`, one to three spatial
axes of at least three cells each, at most 4,194,304 finite values total.
The probe detaches and reduces in FP64 on the input device. It returns
ordinary values in tensor axis order. Each axis has its size, two
concentrations, state and displacement in cells from field 0 to field 1.
Only the shortest signed shift is identifiable. Larger shifts wrap.

Concentration is the magnitude of the first circular moment divided by
the sum of absolute field values. Choose a minimum from 1e-12 to 1 for
the application. An axis returns `cells=None` if either field is zero
(`empty`, with missing concentration for that field), either concentration
falls below the minimum (`weak`), or the direction is ambiguous within
1e-12 radians of a half turn (`half-period`). Multiple peaks can cancel.
Negative values retain their signs, so the resulting phase can differ
from the center of a physical density. Check sensitivity to that choice
as in the [steering study](../research/jepa-command-strength.md).

### Trace feature errors through a linear readout

If a model predicts features, check how their errors affect a
particular output. For example, take one row of a frozen linear layer
and the corresponding target. Supply the predicted features and the
reference features from the true sample at the same sites.

```python
from tuldok_log.probes import readout_error

row = readout_error(predicted, reference, target, layer.weight[0],
                    bias=layer.bias[0] if layer.bias is not None else None)
print(row['output_mse'], row['interaction'], row['aligned_fraction'])
```

Use dense floating-point tensors on one device, at most 4,194,304
values each. Both feature tensors have identical shape
`(*sites, features)` with at least one site axis. Move channels
last for images. The target has exactly the site dimensions, the
weight is a vector and the optional bias is a scalar tensor. Values
are detached and reduced in FP64. Temporary allocations and device
synchronization can be significant. Probe selected batches offline.

For one site, let `p` be the dot product of the weight with the
feature error (prediction minus reference). Let `r` be the output
on the reference features minus the true scalar target.

| Result | Interpretation across equally weighted sites |
| --- | --- |
| `projected_mse` | Mean of p² |
| `reference_mse` | Mean of r², the reconstruction error with reference features |
| `interaction` | Mean of 2pr. Negative values indicate cancellation |
| `output_mse` | Actual mean squared prediction error, equal to the sum of the three terms up to rounding |
| `aligned_fraction` | Fraction of feature error energy along the weight direction. Undefined (`None`) for zero error or zero weights |
| `feature_rms`, `weight_l2` | RMS error per feature value and Euclidean weight norm |
| `sites`, `features` | Number of positions and width of each vector |

These are descriptive measurements on a linear output before any
nonlinearity. Reference features can use information unavailable at
inference. Record the checkpoint, readout, case identifiers and split
with the result. See the [JEPA calibration experiment](../plans/single-computer-ai-research/plan.md#m8-results)
for an example where a better forecast had higher reconstruction error.

### What a training script logged

A run's own script may log its training into `training/` of its output
directory (`{output}/training/`), by hand or through the helper `tuldok_log`
(the package of that name at the top of the Tuldok repository, standard
library only, PyTorch only for `autolog`). Every file is optional. Tuldok
reads them; it never runs, imports or unpickles anything of the project's.
Unlike the reads above, these read a run **in any state** that has a
directory, while it runs as well as after: a file being appended to is read
up to its last complete line (a partial last line is left for the next read),
and what has been read is kept with its offset, so reading again reads only
what was appended. A file that became shorter, or was replaced, is read again
from its start. JSON is UTF-8, one object per line; `NaN` and `Infinity` are
read as non-finite.

- **`training/metrics.jsonl`**, one line per log:
  `{"step": 120, "time": 14.2, "epoch": 3, "loss": 0.0213, "lr": 0.001}`.
  `step` an integer of 0 or more, `time` seconds since the run started (0 or
  more) are required; `epoch` is optional. Every other key whose value is a
  number is a scalar series of that name (1 to 200 characters); `null` or a
  non-finite number is a gap, counted as `nonfinite`. Keys whose value is not
  a number are kept and listed by name (`other_keys`), not drawn.
- **`training/histograms.jsonl`**, one line per tensor per log:
  `{"step": 100, "time": 12.1, "name": "encoder.0.weight", "kind": "weights", "edges": […], "counts": […]}`.
  `kind` is `weights` or `gradients`; `edges` n + 1 finite numbers in order,
  `counts` n numbers of 0 or more, 1 ≤ n ≤ 1,024; optional `nonfinite`.
- **`training/samples.jsonl`** and the files under `training/samples/`: one
  line per sample, `{"step": 120, "time": 14.2, "name": "prediction", "path": "samples/000000120-prediction.png"}`,
  `path` relative to `training/` and under `samples/`. A `.png`, `.jpg`,
  `.jpeg` or `.webp` is an image; an `.npy` an array (read as `array_slice`
  reads one). A sample's file is written whole before its line.
- **`training/checkpoints.jsonl`**: `{"step": 1000, "time": 120.5, "path": "checkpoints/step-1000.safetensors", "loss": 0.012}`,
  `path` relative to the output directory; the other numeric keys are the
  checkpoint's figures. Listed and marked on the curves, not opened. A run's
  final weights are still its declared outputs (see [A model's weights](#a-models-weights)).
- **`training/training.json`**: `{"format": "tuldok_training_v1", "started_at": "<ISO 8601>"}`.
  An optional `final_step` gives the absolute last step the trainer
  expects to log. Use `Logger(output, final_step=1200)` when creating
  a fresh run, even when continuing from step 900 to 1200. The target
  must be a positive signed 64-bit integer. Existing metadata is retained.

The `training` operation returns `pace` once it has at least five
complete metric lines. Both step and elapsed time must increase strictly
across the log. Damaged or truncated metrics suppress the estimate.
`seconds_per_step` divides elapsed time from `from_step` to `last_step`
by the change in step number. The window covers the latest `intervals`
logged gaps, up to 24. Sparse logs can cover many more steps.

For a running job below its declared `final_step`, `remaining_seconds`
projects the recent rate from the last reading to that step.
`average_remaining_seconds` uses the first to last reading once there
are more than 24 intervals. Unavailable values are null. Both assume
the corresponding pace continues, including any pauses between readings.
They exclude work after the final step. They do not count down between
readings or predict future stalls, checkpoint schedules or exit time.

A line that is not as above is counted (`bad_lines`) and reported with its
file and number (the first 20, `problems`); the rest are read. Bounds: 64 KiB
a line (256 KiB in `histograms.jsonl`), 1,000,000 metrics lines and 1,000,000
histogram lines (`truncated` beyond), 200 series, 2,000 tensor and kind
pairs, 100,000 samples, 10,000 checkpoints.

| Operation | Arguments | Result |
| --- | --- | --- |
| `training` | `run` | `run` (`id`, `state`, `active`), `present`, `started_at`, `series` (`name`, `points`, `nonfinite`, `first_step`, `last_step`, `last`, `min`, `max`), `lines`, `last_step`, `last_time`, `pace`, `other_keys`, `histograms` (`name`, `kind`, `rows`, `first_step`, `last_step`), `histogram_lines`, `samples` (`name`, `count`, `last_step`), `sample_lines`, `checkpoints` (the last 200), `recovery`, `problems`, `bad_lines`, `truncated` |
| `training_series` | `run`, `series` (1 to 16 of `{name, size, since}`), `most` (default 1,000, at most 4,000) | `series` (`name`, `points`, `nonfinite`, `size`, `first`, `buckets`), `lines` |
| `training_histograms` | `run`, `name`, `kind`, `most` (rows, default 120, at most 500), `bins` (default 48, at most 128) | `name`, `kind`, `rows` (`step`, `time`), `stride`, `low`, `high`, `bins`, `counts`, `totals`, `nonfinite` |
| `training_samples` | `run`, `name`, `offset`, `limit` (at most 200) | `samples` (`index`, `step`, `time`, `name`, `path`, `kind`, `bytes`, `problem`, and `url` for an image), `total` |
| `training_sample` | `run`, `index` | `sample` and `content`: an image's `width`, `height` and `url`; an array's slice (the last two axes, at most 128 by 128) as `array_slice` answers |

A series of n points is sent in **buckets** of `size` consecutive points,
`size` the smallest power of two that makes at most `most` buckets (1 while
n ≤ `most`); a bucket is `[first_step, last_step, last_time, mean, min, max]`
of its finite values (null when it has none). A caller that holds buckets
sends the `size` it holds and `since`; when the size is still the same the
answer begins at bucket `since` (`first`), otherwise at 0. A tensor's
histogram rows are chosen evenly past `most` (the first and the last kept),
and each is re-binned onto `bins` equal bins between the lowest and highest
edge of the chosen rows, a bin's count shared by overlap. A run with no
directory answers `training` with `present` false and the other four
`not-found`. `GET /api/project/file` serves a file under `training/` of a run
in any state that has a directory; any other file only of a finished run.

### A dataset's embeddings

A product may hold **embeddings** of records: a vector per record, written by
a project's own script or by the step `embed` (see
[Steps Tuldok provides](#steps-tuldok-provides)). Tuldok computes no
embedding; it reads them to draw a dataset as a map and to search it for
near-duplicates, outliers, thin regions and leakage between splits. A set
named `<name>` (1 to 64 of `a-z 0-9 . _ -`, starting with a letter or digit)
is two files under `embeddings/` at the top of the product:

- **`embeddings/<name>.npy`**: shape `(rows, dimensions)`, floats (`float32`
  as written by Tuldok; `float16` and `float64` are read too), C order, every
  value finite, no row all zeros.
- **`embeddings/<name>.json`**, the index, UTF-8 JSON of at most 16 MiB:

```json
{"format": "tuldok_embeddings_v1",
 "records": ["a1", "a2", "a3"],
 "dimensions": 256,
 "metric": "cosine",
 "model": {"name": "embeddinggemma-2", "model_id": "unsloth/embeddinggemma-2-GGUF", "profile": "embed-gpu",
           "capability": "text_embedding", "via": "pumas"},
 "prefix": "task: clustering | query: ",
 "source": {"dataset": "datasets/photos", "run": null},
 "projection": {"file": "photos.map.npy", "method": "umap"},
 "notes": []}
```

`records` are the record ids in row order (1 to 50,000 different ids of 1 to
600 characters without control characters, as products name records); `dimensions` 1 to 4,096; `metric` is `cosine`;
`model` an object with a `name` (1 to 256 characters) and other short facts;
`prefix` the text put before each record's text, or null; `source` which
records the rows are: `dataset` (null for the product's own records) and
`run` (null when the script cannot know it). `projection`, optional, names a
`(rows, 2)` `.npy` beside the index that the script made (any method); Tuldok
draws it instead of its own map. `notes`, optional, at most 64 sentences.
Other keys are ignored. At most 40,000,000 values a set and 64 sets a
product are read.

A dataset's sets are found in its own current products and in those of every
dataset whose `run.inputs` names it (a script that embeds its input writes
`source.dataset`). The records a set describes are those of `source.run`
when given; else of the product holding it when they are its own; else of the
run that the holding run recorded for that input.

Tuldok makes the rows unit length (cosine is their dot product) and computes,
in 64-bit floats with the standard library, the mean and up to eight leading
principal components of an evenly spaced sample of the rows (at most
`max(256, 2^19 / dimensions)` of them) by subspace power iteration on the
sample's covariance; the map is every row's coordinates on the first two.
The pair searches use each row's coordinates on all of them and the length of
what they leave out, which bound the distance of two rows from below, to rule
pairs out without reading them, and compute the rest exactly: what they list
is never approximate. Each search examines rows in a fixed shuffled order and
stops after 20,000,000 comparisons of coordinates or 400,000,000 values
multiplied exactly. Each query finishes before the budget is checked again.
For duplicates and outliers, `complete` says whether every row was examined.
Leakage uses only held-out rows as queries and also checks record coverage.
The workspace can reuse results while the files and the rows' roles are unchanged.

| Operation | Arguments | Result |
| --- | --- | --- |
| `embeddings` | `dataset` | `dataset`, `run` (its current product, or null), `sets`: each `run` (holding it), `holder`, `name`, `rows`, `dimensions`, `model`, `prefix`, `source`, `records_run`, `current`, `projection` (its method), `notes`, `problem` |
| `embedding_map` | `run`, `name`, `records_run` (default `run`), `colour` (`split`, `kind`, `annotation:<task>`, `field:<key of meta>`), `cells` (8 to 64, default 24), `thin` (0 to 1, default 0.25) | `name`, `rows`, `dimensions`, `model`, `method` (`pca` or the script's), `explained`, `sample`, `ids`, `x_f32`, `y_f32`, `bounds` (`[x0, x1, y0, y1]`), `missing` (rows whose record is not in the records' product), `colours`, `colour` (`by`, `type` `category` with `categories` and `codes_u16` (65535 for none), or `number` with `low`, `high` and `values_f32`), `grid` (`cells`, `counts`, rows from the lowest y), `thin` (cells holding some points but at most `thin` times the median count of the cells holding any: `cell`, `count`, `x`, `y`, `records`) |
| `embedding_neighbours` | `run`, `name`, `records_run`, `record`, `limit` (default 12, at most 200) | `record`, `neighbours` (`id`, `cosine`, `split`, `kind`), most alike first |
| `embedding_duplicates` | `run`, `name`, `records_run`, `threshold` (0.5 to 1, default 0.98), `limit` (default 200, at most 1,000) | `threshold`, `pairs` (`a`, `b`, `cosine`, `a_split`, `b_split`), `total`, `groups` (records in some pair), `complete`, `examined`, `rows` |
| `embedding_outliers` | `run`, `name`, `records_run`, `k` (1 to 50, default 5), `limit` (default 50) | `k`, `outliers` (`id`, `distance` (one minus the cosine to its k-th nearest), `nearest`, `split`), farthest first, `median`, `complete`, `examined`, `rows` |
| `embedding_leakage` | `run`, `name`, `records_run`, `threshold` (default 0.95), `train` (default `train`), `limit` | `threshold`, `train`, `splits`, `pairs` (`record` of another split, `split`, `near` (the training record), `cosine`), `total`, `leaked`, `complete`, `examined`, `rows`, `status`, `coverage`, `truncated` |

In **Map → Leakage**, choose the training split and a cosine threshold.
Each embedded record assigned to another split is a held-out query.
`rows` counts all embeddings. `examined` counts finished queries.
`coverage.training` and `coverage.held_out` count embeddings matched to
records on each side. The remaining coverage counts are `missing` (no
record for the vector), `unassigned` (a matching record without a usable split),
`unembedded` (a record without a vector) and `record_problems` (diagnostics
from reading the record index). For leakage review, label each split with
1 to 200 printable characters without surrounding whitespace. The read
counts the literal `unassigned` as a gap even if a freeze deliberately
used that name. Use a distinct name for an evaluation split.

| Leakage status | How to interpret zero matches |
| --- | --- |
| `unavailable` | There are no eligible queries or no training candidates. Check split labels and the selected training split. |
| `partial` | The search hit its computation limit or has coverage gaps. Other records could still match. |
| `complete` | All held-out queries were checked with full record coverage. No pair reached this cosine threshold in this embedding set. Other forms of contamination remain possible. |

Only the last status sets `complete` to true. Even a partial search reports
the matching pairs found. `total` counts all such pairs and `leaked` counts
distinct held-out records with a match. The read retains the top `limit`
pairs by cosine, breaking ties by held-out then training row order.
`truncated` flags additional matches beyond this display limit. Use source
groups when freezing to keep known related material together.

A set that breaks a rule is listed by `embeddings` with its `problem` and
refused `unsupported` by the reads (`too-large` past a bound); a record not
in the set is `not-found`.

### Annotating

The five operations on annotations (see [Annotations in the database](#annotations-in-the-database))
name a task by `task`, its name or its reference `annotations/<name>`, and
answer it as the reference. A task that the project does not have (or has
removed) is refused `not-found`. The records are those of the current product
of the task's dataset, read as `records` reads them; the reads find the product
with the project open for a moment and read it after, as the reads above do.

**`annotation_tasks`** takes nothing and answers `tasks`, by name, each with
`task`, `title`, `dataset`, `type` (the task's `task`), `vocabulary` (empty for
`review` and `text`), `run` (the dataset's current product, or null),
`records` (how many records it has, or null), `counts` and `unsaved` (how many
records have an unsaved change). `counts` has `unannotated` (records of the
product without an annotation), `draft`, `accepted`, `needs-work`, `rejected`
(annotations by state, stale ones included), `stale` and `invalid`.

**`annotated_records`** takes `task`, `state` (one of the names of `counts`;
absent for all), `kind`, `offset` and `limit` (at most 200, 50 by default),
and answers `task`, `run`, `records` (the page), `total` (after the filters)
and `counts`. The records are those of the product in its order, each as
`records` gives it with `in_product` true, followed (unless `kind` is given)
by the annotated records the product does not have, by id, with `in_product`
false and null `kind`, `path`, `bytes`, `split`, `rights`, `origin`, `meta`
and `sha256`. Each has `annotation`: null, or `state`, `value`, `note` (null
when there is none), `by`, `at`, `stale` and `unsaved`.

**`annotation`** takes `task` and `record` and answers `task`, `record`,
`annotation` (the line as it now is, as an object with the keys of the
annotations file, or null), `saved` (the line in the file, likewise, or
null), `unsaved`, `stale` (null when there is no annotation or no product)
and `sha256` (the hash of the record's content now, or null).

**`set_annotation`** takes `task`, `items` (1 to 200, each
`{record, state, value?, note?}` or `{record, remove: true}`) and `from`
(optional, an object written as every item's `from`), and answers `task`,
`set`, `removed` (how many annotations went) and `unsaved` (how many of the
task's records now have an unsaved change). Every item is checked before
anything changes: the record must be in the product (refused `not-found`
when the dataset has none), named once, and its line must be one the
annotations file allows, its value checked against the task, the vocabulary
and the record's kind, and, where the product makes it cheap to know, an
image's size, a text's length (a file of at most 16 MiB) and a WAVE sound's
length. One item that does not check refuses the call `invalid`, with one
problem per such item whose pointer is `/items/<n>`. The line takes `sha256`
from the record now, `by` from the caller (`owner`, or `agent:` and the
credential's name cut to 80 characters; never its id, token or scopes) and
`at` from the clock. Setting an annotation again takes the record's hash
again, which is how a stale annotation that is still right is put right.
Removing a record that has no annotation does nothing.

**`revert_annotations`** takes `task` and `records` (optional, at most 10,000)
and answers `task` and `reverted`: how many of those records (all the task's,
without `records`) had an unsaved change and now have their saved line
again, or no annotation when the file has none.

Each call of `set_annotation` and `revert_annotations` writes one activity
row whose target is the task's reference and whose detail says how many
records it set, removed or reverted.

**`suggestion_models`** takes `task` and answers `task`, `type`, `address`
(the machine's endpoint, or null), `kinds` and `problem` (why nothing could
be asked: no endpoint, or the endpoint's reason; else null). `kinds` maps
each kind of record the product has that the task annotates to the served
models that can suggest for it now: `{model, profile, capability}`. It is
empty for a kind no model fits, and for every kind of a `review`, `boxes`,
`spans` or `segments` task and of a point cloud, mesh, array or file.

| Task | Record | Asked as |
| --- | --- | --- |
| `text` | image | `image_to_text`, `image_messages` with the instruction and the image |
| `text` | audio | `audio_transcription`, the `audio` input (a 16-bit PCM WAVE of at most 30 s, sent as `pcm_s16le`), no options |
| `text` | text | `chat_generation`, `messages`: the instruction as system, the text as user |
| `class`, `tags` | text, image, audio | `decision` where an available one takes the record's modality: one `choice` over the vocabulary for `class`, one `noul` per term for `tags` (kept above 0.5); else, for text and images, `chat_generation` or `image_to_text` asked to answer with terms only, kept only when the answer is made of terms |

**`suggest_annotation`** takes `task`, `record`, `model`, `profile` (needed
when the endpoint serves the model with more than one) and `instruction`
(optional, at most 4,000 characters; a caption and a summary have a default)
and answers `task`, `record` and `suggestion`: `value`, in the task's form,
and `from`, `{model, profile, capability}`. Nothing is stored and no activity
row is written; a person who keeps the value passes `from` to
`set_annotation`, so that its line in the annotations file names the model.
It is refused `not-found` for a record the product does not have,
`unavailable` when no endpoint is set, the endpoint does not answer or
refuses, or the model cannot suggest for this record now, `invalid` for a
record that cannot be sent (an image not PNG or JPEG or over the client's
bounds, a sound not such a WAVE), and `unsuitable` for an answer that is not a
value of the task, the model's words quoted. The record is read and the
endpoint asked outside the service's lock; an answer not given within 300 s
is given up.

### Serving a model

A recipe that declares `serve` can be served while Tuldok runs: the owner's
`serve_start` (or an agent's, once the owner approves it with `serve_approve`)
starts the project's own entry point in the environment, with the recipe's
current product, from the committed code at HEAD (or the code as it is with
`scratch`), and `POST /api/serve/<name>/predict` answers through it. The
entry point supplies two project functions. The supervisor checks the approved
product run, its dependency chain, module and serving environment before use.
It checks again after a prediction waits for its slot and before returning
its answer. If the module changes, stop the old session and start a new one.
Only training dependencies require a new fit.

```python
def load(product):            # once, with the product directory; what it returns is model
    ...
def predict(model, inputs):   # per request: inputs is the request's object, outputs any JSON
    ...
```

Tuldok runs them in a separate process through its adapter
(`tuldok_project/serve_adapter.py`, run with `-I` by the environment's
interpreter); Tuldok's server never imports the project's code. Standard
output and standard error go to the session's log. The process gets
`TULDOK_PRODUCT`, `TULDOK_SERVE_MODEL` and `TULDOK_RUN_ID=serve-<session>`,
and `CUDA_VISIBLE_DEVICES` empty unless `gpu`. With `serve.gpu` enabled,
the session reserves the [GPU lock](#the-gpu-lock) before starting its
adapter. If the GPU is busy, check the failed session's `problem` and retry
when it is available.

**The endpoint.** `POST /api/serve/<name>/predict` on Tuldok's own address
(loopback by default; nothing new listens), with Tuldok's credential (a bearer
credential, or the page's session with a same-origin request) allowed to
`inspect`; no contract header. The body is `application/json`,
`{"inputs": {...}}`, at most 8 MiB, nested at most 64 deep. An **array** is an
object of exactly `array` (`"float32"`), `shape` (0 to 8 integers) and
`base64` (the little-endian float32 values in C order, 4 × the product of the
shape bytes, at most 2²⁴ values); `predict` receives it as a NumPy float32
array when NumPy is in the environment, else as nested lists. Nested lists of
numbers pass as they are. In the outputs, NumPy arrays are encoded as arrays
and NumPy scalars as numbers. The answer is
`{"model", "session", "outputs", "timing": {"queue_ms", "model_ms", "total_ms"}}`;
refusals are 400 `invalid`, 401 or 403, 404 `not-served`, 409 `not-ready`,
413 `too-large`, 422 `predict-failed` (the function raised), 502 `serve-failed`,
503 `busy` (eight requests already wait), 504 `timed-out` (the session fails).
One request is in the process at a time.

**Sessions.** States `awaiting-approval` (an agent's start; expires after an
hour), `starting`, `ready`, `failed`, `stopped`, `declined`, `expired`. A
session stops when asked (`serve_stop`), after `idle_minutes` without a
request, or when Tuldok stops; it fails when `load` raises or takes more than
`start_seconds`, when a request takes more than `request_seconds`, or when the
process ends. At most `serve_most` models are starting or ready on the
machine (settings file, default 2), one session a model. Under the local home,
`serving/<session>/` holds `session.json`, `output.log` (its first 4 MiB) and
`requests.jsonl`: per request `n`, `at` (Unix time), `ok`, `status`,
`queue_ms`, `model_ms`, `total_ms`, `bytes_in`, `bytes_out` and `error`.
`serve_session` adds the timing summary: count, answered, failed, span,
throughput, and the mean, p50, p95, p99 and max of each time.

**As a benchmark subject.** `serve_values` writes a session's requests as a
values file (one case `request-000001`, … per request; a failed request is a
`null` value with its error as the reason) for a subject of a benchmark whose
`recipe` is the served one, filling the metrics named in `metrics` (metric id
to `total_ms`, `model_ms`, `queue_ms`, `total_s`, `model_s` or `queue_s`;
by default each metric whose id is one of these), and imports it as
`import_values` does. A benchmark of served latency may be one whose run is
the project's own load script, or one marked `earlier_work.rebuild` `no`
whose values come only from sessions.
### Sweeps

A build of a sweep (`request_build` with the sweep as its only target) is
planned as what its recipe needs and one step of kind `sweep`, built, or
blocked when the recipe cannot be built for a reason other than its own
`earlier_work` label; what a request covers holds the recipe's text too. The
worker runs it trial after trial with one snapshot of the code and one plan
id, so Cancel on the request stops the trial running. While a trial runs
Tuldok reads its `training/metrics.jsonl` (as `training` does)
and stops it through its cancel file when halving prunes it or the
budget's minutes are spent; the run then ends `cancelled`, its problem saying
why. The request succeeds when the sweep finished (its schedule or a budget
spent). What each run of a sweep did is kept in the database (the tables
`sweep_runs` and `sweep_trials`), never in the folder.

### Inspect a budgeted search

The scheduler normally checks a trial's log every 250 ms. If a time
budget applies or enough prior scores at any one rung could lead to
pruning, the scheduler checks the log and the supervisor checks the
cancel file and wall time at intervals of about 50 ms each. Linux
file notifications can wake the supervisor sooner and prompt a
halving trial to read its log earlier. The watcher still checks
the actual scores and the supervisor checks the cancel file. If a
notification is lost or unavailable, polling continues. GPU
monitoring and process scans keep their usual cadence. These intervals
do not bound cancellation time. Logging, scheduling, I/O and process
shutdown can all delay a stop. A fit that finishes first can still
have a recorded decision outside the cutoff.

`tu build PROJECT sweeps/NAME` prints an inspection command for the
specific search it launched. A finished schedule can contain failed or
pruned trials. Check their states before using the result. Inspecting a
sweep uses the project's local database and starts no training.

```sh
tu sweep PROJECT
tu sweep PROJECT NAME
tu sweep PROJECT NAME --run SWEEP_RUN_ID --json
```

In a trusted local Python script the same reads are available through
`v1.sweeps` and `v1.sweep`. Their JSON results match the corresponding
operations below. A missing search name or unknown ID raises `v1.Error`
when selecting a sweep. A sweep without history has a null `run`.

```python
from tuldok_project import v1

for row in v1.sweeps("project")["sweeps"]:
    if row["run"]:
        report = v1.sweep("project", row["reference"], run=row["run"]["id"])
        for trial in report["trials"]:
            print(trial["number"], trial["state"], trial["reused"], trial["run_id"])
```

Use a full **sweep run ID** with `--run`. A trial's `run_id` is the
individual fit for `tu run`. The recent history lists up to 20 runs.
An exact ID can retrieve an older run of that same sweep while its
definition and history remain available. The elapsed time belongs to
the selected search. A reused trial's final logged step describes earlier
work. A running score is provisional. Only completed trials compete for
best and frontier. A skipped step means no exact score was available.
For a pruned trial with a recorded crossing, the CLI shows any positive
gap between the step that triggered the comparison and the last logged
step. The gap is measured in step numbers. Unlogged work is unknown.
Try the [CPU decoder example](../../examples/work-budget/README.md#inspect-a-learning-rate-sweep).

**`sweeps`** takes nothing and answers `sweeps`, each with `reference`,
`title`, `recipe`, `strategy` (its kind), `objectives`, `budget`, `state`
(`not-built`, `running`, `built` when its last run finished with the sweep and
its recipe as they are now, or `failed`) and `run`: null, or the latest run's
`id`, `state` (`running`, `finished`, `cancelled`, `failed`), `ended`
(`schedule`, `trials`, `minutes`, `cancelled`, `failed`), `started_at`,
`finished_at`, `counts` (trials by state: `running`, `completed`, `pruned`,
`stopped`, `failed`) and `best` (`number`, `reference`, `value` of the first
objective among the completed trials, or null). The run includes its recorded
`recipe`, `strategy`, `objectives` and `budget`. The `sweep_sha256` and
`recipe_sha256` fields identify the exact texts used at launch. The outer
fields describe the current definition. The winner always uses the recorded first objective.

**`sweep`** takes `sweep` (its reference or name) and an optional `run` (an id;
default the latest) and answers the sweep's `reference`, `title`,
`description`, `recipe`, `parameters`, `strategy`, `objectives`, `budget` and
`state`; `changed` (the run shown ran another text of the sweep); `request`
(the newest build request naming it alone: `id`, `state`, `requested_by`,
`requested_at`, or null); `run` (as in `sweeps` with `problem`, `seconds`,
`trials`, `request_id` and `parameters`); `runs` (the last 20: `id`, `state`, `started_at`,
`trials`); `trials` (each `number`, `reference`, `values`, `state`, `reused`,
`run_id`, `started_at`, `finished_at`, `seconds`, `rungs` (each `rung`, `at`,
`value`, `n`, `kept`, `goes_on`), `objectives` (by metric; a running trial's
as far as it has logged), `latest` (`step`, `time`, `values`), `problem` and
`defined`); `best`; `frontier` (the numbers of the completed trials on the
frontier of two objectives, the second across); `rungs` (the rung points up to
the last reached and one more); and `axes`, the trials as `benchmark_axes`
answers a benchmark's subjects: `metrics` the objectives, `settings` the
parameters, `subjects` the trials (`subject` and `recipe` the trial's
reference, `number`, `state`, `metrics`, `settings`). Rankings, objective
values, frontier and rungs use the selected run's recorded rules.

The selected halving run includes `run.cutoff_review` in the sweep
read, CLI JSON and Python. All counts are trials within this run.
`scored` counts completed trials with a primary score. Among those,
`compared` counts trials with at least one recorded rung where the
number of scores reached the factor. `outside` counts those that fell
outside a cutoff. `best_count`, `best_compared` and `best_outside`
repeat those counts for all exact ties at the best primary score.
`example` is null unless a best trial was outside. Otherwise its
`number` and zero-based `rung` identify the first affected trial and
comparison. `at` is the scheduled threshold in the rule's unit.
Inspect that trial's recorded score and observation point.

These counts describe the record so far. Scores from running, failed,
stopped and pruned trials cannot establish their final ranking. Skips,
older logs without decisions and too few competitors can all leave a
winner untested. The review never launches work or alters a decision.

New rung records also give `observed_step` and `observed_time` for
the score and `crossed_step` and `crossed_time` for the log line
that triggered the comparison. Times use seconds. Old records can
lack these fields. With exact observations, `latest.skipped_rungs`
lists any missed comparisons as zero-based `rung` and target step
`at`. A skipped comparison adds no score. The table numbers rungs
from one. A false `goes_on` describes the decision. Only trial state
`pruned` confirms cancellation by this rule. Reused fits and fits
already finished when the log is read can remain `completed` even
when a score fell outside the cutoff.

`run.parameters` gives the approved ranges and choices, including untried
ones. The axes describe observed trial values. For older runs without a
retained definition, `run.parameters` is null. If the definition changed,
only observed trial paths supply their setting axes.

**`map`** answers a group per sweep that has trials (`id` the sweep's
reference, `title` its title, `parent` the group of its recipe, `sweep` true),
after the folder's groups, and a trial's model gains `sweep` (the sweep's
reference) and has its sweep's group as `group` in the answer. Other groups
and models are answered as before, without `sweep`.

## The Pumas endpoint

Generation, suggestions and embeddings go through a Pumas endpoint, reached by HTTP
only: nothing of Pumas is part of Tuldok. The address is a setting of the
machine, `pumas_endpoint` in the settings file (see
[The project directory on this machine](#the-project-directory-on-this-machine)),
never in the folder or in a definition. Every offer and every check comes from
what the endpoint says it serves at that moment (`GET /v1/served-models` of
the Pumas 0.8.0 contract); an output Tuldok cannot keep as a record (anything
but `text` and `png_base64`) is not offered. Every call is bounded in time
and bytes as Tuldok's client bounds it and is made outside the service's lock.

**`endpoint`** takes nothing and answers `address` (or null), `answered`,
`version` (what its `/.well-known/pumas` reports, or null), `models` and
`problem` (null when it answered). Each model is one served (model, profile):
`model`, `profile`, `profile_required`, `model_id`, `provider`, `load_state`,
`context_tokens`, `modalities` (`input`, `output`), `capabilities` (each with
`capability`, `available`, `reason`, `input_formats`, `output_formats`,
`input_modalities`, `output_modalities` and `option_bounds`, option to
`{minimum, maximum}`) and `makes`: what a `generate` can make with it now,
each `{make, capability, options (the options it takes, with their bounds),
seed (whether it takes one)}`.

**`set_endpoint`** takes `address`, or null to clear the setting. An address
is asked once what it serves and kept only when it answered; it must be the
numeric-loopback HTTP address Pumas 0.8.0 serves on, such as
`http://127.0.0.1:8765`, without a path (refused `invalid` otherwise, and
`unavailable` when it does not answer). It answers as `endpoint` does, and
writes an activity row (`set` or `cleared`).

`endpoint` and `set_endpoint` also answer `embedder`: the machine's
`model`, `profile` and `prefix` (the default prefix when none is set),
`named_by` (`setting` or `default`), `default` (`embeddinggemma-2`),
`chosen` (the served `model`, `profile`, `model_id` and `capabilities` it
resolves to now, or null), `problem` (why none, or null) and `embedders`
(every served model and profile with an embedding capability available:
`model`, `profile`, `model_id`, `capabilities`, `dimensions`).

**`set_embedder`** (owner) takes `model` (an alias, or null for
EmbeddingGemma 2), `profile` and `prefix` (null for the default), keeps them
in the settings file once the endpoint serves the model with an embedding
capability (refused `not-found` otherwise), writes an activity row (`set` or
`default`), and answers `embedder`.

**`experiment_notes`** takes no arguments and returns the
[committed report list](script-v1.md#find-earlier-experiment-notes).
Only an explicit owner request reads these files. This operation
does not open the product store or assess the claims.

**`find_endpoints`** takes nothing and answers `endpoints`, each `{address,
version, component}`, the Pumas endpoints that advertise themselves on this
machine's loopback listeners, and `rejected`, `{server_url, reason}` of those
that answered with an advertisement Tuldok refuses.

## The project directory on this machine

Everything a project keeps on one machine alone (installed environments, code
snapshots, run directories and products) is in its local home,
`<project directory>/<project id>/`. The project directory is, first that
applies:

1. the environment variable `TULDOK_PROJECT_HOME`, when it is set and not empty;
2. `project_home` of the settings file;
3. `~/.local/share/tuldok/projects`.

The settings file is `~/.local/share/tuldok/settings.json`, or the file the
environment variable `TULDOK_SETTINGS` names. It is strict JSON as in
[JSON rules](#json-rules), at most 64 KiB, and has no other fields:

```json
{"format": "tuldok_settings_v1", "project_home": "/absolute/path", "pumas_endpoint": "http://127.0.0.1:8765",
 "embedding_model": "nomic-embed", "embedding_prefix": "task: clustering | query: "}
```

`project_home` is optional and must be absolute. `pumas_endpoint` is optional,
an `http` or `https` address of at most 2,048 characters with no spaces; it is
set by `set_endpoint` (see [The Pumas endpoint](#the-pumas-endpoint)). `embedding_model` (1 to 256
characters), `embedding_profile` (1 to 128) and `embedding_prefix` (at most
1,000) are optional and set by `set_embedder`: the embedder of an `embed`
that names none, in place of EmbeddingGemma 2, and the text put before each
record's text. `serve_most` (1 to 16, default 2) and `serve_idle_minutes`
(1 to 1,440, default 30) are optional: how many models this machine serves at
once, and the idle time of a served model whose `serve` names none. The file is read only when
the environment variable does not decide. A settings file that cannot be read
or is not valid stops the command with a message naming the file and the
fault, exit status 2, and stops the app's start-up; Tuldok never falls back to
the default then.

| Command | Does |
| --- | --- |
| `home [--json]` | Prints the project directory, where it came from (the environment variable, the settings file or the default), the free space on its disk and how many project directories it holds. Needs no database. |
| `home --set PATH [--json]` | Saves `PATH`, which must be absolute, as `project_home`. `PATH` is made with its parents when missing and must be a directory this user can write. The settings file is written through a temporary file renamed into place, mode 0600. Says when the directory the setting or the default gave before holds project directories (they are not moved), and when `TULDOK_PROJECT_HOME` is set and so overrides the setting. |

```
$ .venv/bin/python -m tuldok_project home
directory  /mnt/data/tuldok/projects
from       the settings file /home/me/.local/share/tuldok/settings.json
free       812 GB on its disk
projects   2
```

## A new project

`new FOLDER --name NAME [--code-root PATH] [--json]` makes `FOLDER`, which must
not exist or must be an empty directory, and writes `tuldok.json` in it with
the format, a new random id, the name and `code_root` (`.` when not given). It
writes nothing else and needs no database. A name or code root that
[`tuldok.json`](#tuldokjson) does not allow is refused with exit status 2, and
nothing is made.

## Adopting existing files

Some files were made before Tuldok could build them and cannot be made again,
such as an earlier model's weights. `adopt` makes such files the product of a
dataset, recipe or step, so it is `built` and what uses it can be built. It is
a command-line action only, since a manifest names files anywhere on the
machine.

The manifest is strict JSON, at most 16 MiB:

```json
{"format": "tuldok_adoption_v1",
 "products": [
   {"reference": "recipes/pilot-a",
    "note": "Tuldok run acb748bc of 2026-10-21",
    "files": {"weights.npz": "/absolute/path/to/the/file",
              "history.json": "/absolute/path/to/another"}}
 ]}
```

| Field | Rule |
| --- | --- |
| `products` | 1 to 5000 entries; a reference appears once |
| `reference` | a dataset, recipe or step of the project, not removed |
| `note` | optional, 1 to 400 characters; kept as the run's problem text, where a run's remark is shown |
| `files` | 1 to 1024 entries. Each key is a relative path in normal form where the file goes in the product. When the definition declares outputs, the key is the `path` of one of them or a path under one; when it declares none, its product is the directory as a whole (what a step that uses it as an input is given) and any relative path is accepted. No key may have another under it. Each value is the absolute path of an existing regular file this user can read; a link is refused |

Unknown fields are refused. Every entry is checked before anything is
adopted: one refused entry stops the command, every problem is printed, and
nothing is adopted. Declared outputs without a file are reported as missing,
and the entry is still adopted. An entry whose definition already has a
current product is skipped, unless `--replace`.

Adopting an entry makes `<local home>/runs/<run id>/output/` holding the files
at their keys, as hard links to the sources; a source on another filesystem
is copied, and `--copy` copies always. The directory is made under a temporary
name and renamed into place. Then a run is recorded in state `adopted`, with
no commit and no command, the definition's text as it is now, the note, all
three times set to now and the total size of the files; and its product, made
current, with the declared outputs that have a file and the size of each. A
product that was current before stays in the database, no longer current.
Adoption records the same tree digest as a build. Tuldok never writes to an
adopted file. Use `--copy` if later edits to the original should be independent.

A definition with intact adopted files is normally `built`. Its text, settings,
inputs and code are not compared. A missing adoption restores applicable
rebuild blocks. Plans for assessed benchmarks and charts require a managed,
committed build along each affected input chain. This also replaces scratch
products when the chain can be rebuilt. Otherwise `plan` shows an intact adoption as
`built` (noting `adopted, not built here`) and plans nothing it uses. A
benchmark subject whose recipe has a current product runs even when the
recipe's own label is `no` or `needs-work`. `runs` and `run` show the state
`adopted`; `products` and `run` mark the product `(adopted)`, and their JSON,
like `status` entries and the app's `runs`, `run` and `products` results,
carries `adopted: true`. A real build of the definition replaces it like any
other product.

| Command | Does |
| --- | --- |
| `adopt FOLDER MANIFEST [--dry-run] [--copy] [--replace] [--json]` | Checks the manifest and prints what it would do: the entries to adopt, those skipped because they have a product, the declared outputs missing, the files and bytes, and whether they are linked or copied. Without `--dry-run` it then does it and prints the same, with each new run id. |

Exit 0 means done or checked. Exit 1 indicates refusal, invalid content
or a copy or link failure. Exit 2 indicates a usage error or an unreadable
manifest. If copying stops, check `products` for entries already adopted.

```
$ .venv/bin/python -m tuldok_project adopt FOLDER manifest.json --dry-run
Would adopt 1 entry, skip 0 that already have a product.
1 file, 61 B: 1 to be linked, 0 copied.

adopt  datasets/numbers  1 file  61 B  linked

Nothing was changed (--dry-run).
```

### Reuse saved outputs

To use weights from another study, select a file in a trusted
`products --save-to` directory. Create the receiving definition first.
For example, to copy weights into an existing recipe in a new project,
preview the selection and repeat without `--dry-run` to apply it.

```sh
tu adopt project --from-products saved --dry-run \
    --take recipes/forecast-jepa-s71 model.safetensors recipes/frozen-jepa-s71 weights.safetensors
```

Each `--take` gives the saved run, its relative file path, the
destination definition and the new relative path. Use a unique
reference or at least six leading characters of a saved run ID.
Repeat the option for other definitions or multiple files such as a
SafeTensors index and its shards. For one destination use the same
source selector and distinct destination paths. Use normal relative
paths with no links. The usual declared output, count and `--replace`
rules apply. Omit the manifest. This mode always copies.

Tuldok checks the inventory and each selected run's complete contents
before adoption, including on preview. It checks the staged copies
against the selected file digests before installing each product.
Keep the inventory and directory stable between preview and import.
Anyone who can change both the files and their inventory can replace
the evidence. Store the inventory or its digest separately.

The new run is marked adopted. Inspect **Imported from** in the Map
or read `product.saved_origin` in the import run's JSON for the source
record without file paths. Its note records the source project,
run, revision when available, origin type and tree digest. Keep the
`--json` receipt privately for the full `saved_product` record, source
paths and per-file `saved_sha256` digests. A scratch run may include
changes outside its recorded revision.

Imported weights support local exploration. They cannot attest to
training in the receiving project. When `tu save` leaves a changed
summary in the local database, it names the benchmark. With `--json`,
the optional `results_held` object maps each such name to
`unverified-inputs` or `assessment`. Preserve the outputs with
`tu products project --save-to new-directory` and keep the source
project and receipts with them.

## What the format does not do yet

A project folder can be made with `new`, files made elsewhere can be adopted
as products, and the folder is checked, can be opened, edited and saved through the database
copy, its results can be read and drawn, its environments can be connected,
checked and installed, and its definitions can be planned, estimated and
built on this machine, one build at a time per step, from the command line
or, through build requests, by the Tuldok app that serves the folder. Tuldok
does not yet install an environment or measure estimates from the app,
delete old products, run directories or code snapshots, use `cpu_threads` or
`memory_gb` (they are shown, not enforced), or read the contents of notes.

Background: [the design notes for this format](../plans/definition-first-projects/).

## Portable comparison

[evidence and resume examples](../agent-quickstart.md#hand-off-a-deterministic-comparison)
use the [v1 JSON schema](../../tuldok_project/schemas/replay.schema.json).
A receipt is an ordinary Git file outside the project definitions.
Overview prefers the optional `notes/validation-case.md` decision.
When absent, the owner can read the repository's committed `HANDOFF.md`
on Overview if the project at that revision has the same ID and its
code root is the Git root. Use a regular UTF-8 file up to 256 KiB.
A report is unchecked even when it includes a valid receipt.
The owner can explicitly check that receipt or, when none is embedded,
choose a separate local JSON or Markdown receipt. Overview passes
the selected text and scope to `project.resume`. The file contents go
to the workspace only on a check. A separate receipt has no automatic
binding to the prose. Compare the displayed targets with the author's
instructions. Each result describes local files at the time shown.
Check again after a build or change of inputs.
Other [study notes](script-v1.md#validation-study-handoff) can coexist
in `notes/`. Name them in the delivery and review their prerequisites
individually. The [export review](script-v1.md#local-export-review)
checks named notes as well as the default decision.
Keep local paths, data, credentials and the resume response private.
Each runs key is a step reference or a benchmark reference followed by
a hash sign and subject name. It records the producing run and revision
and a digest per named file. Validation steps can include an optional
[trial citation](script-v1.md#trial-citations). Maximum 50 distinct targets in total and
256 KiB per receipt. Treat receipts like source code. They are unsigned
and can be replaced. Neither the panel names nor dependency checks can
establish how arbitrary code uses private data. Review the split and
the project code. Pin external data in project code.

Replay supports deterministic command chains, regular named output
files, all benchmark subjects and one Git repository for definitions
and sources. Committed recovery rules check local products, current
measurements and provenance. Per-panel input fingerprints cover target
roles, exact selected definition texts, selected code root and paths,
and the declared and discovered dependencies in the committed snapshot.
An unrelated note or new variant can travel on a later commit.
An input change fails with stale. Restore the original inputs for
comparison or review the variant as new work. Built-in operations and
annotations require separate review. Use plan and assess for work
outside this contract. The receipt cannot approve or publish anything.

Resume checks the receipt first. Its `coverage` object reports validation
and final separately. Each selected panel is unchecked until the full
selection is ready, then matched or different according to all its files.
Final is omitted for an excluded final panel, undeclared when the
receipt contains none. The top-level state still describes only the
selection. For a final claim require a match on both panels. Selecting
final work requires explicit opt-in even if all its products exist.

A receipt may also include [case counts](script-v1.md#record-a-case-count).
Use the recorded rule to identify each claim and require a matched
count check before quoting it. A file match alone leaves open whether
the claimed total is correct.

Resume also returns an `assessments` array
for explicitly selected benchmarks with assessment criteria. It omits
dependencies and unselected final targets. Each report uses the reviewed
Git revision. Read `statistics` for the summary fields compared, `metrics`
for differences and `objectives` for scientific decisions. Complete
objectives include the total `misses` across all required cases. Pending
or incomplete objectives report null. Examples are bounded. The array is
empty for ordinary steps. A matching file state and a matching publication
can coexist with a missed prediction. A changed receipt digest alone
does not change the local comparison against Git.

The CLI prints these reports after the file state. Inspection exits 1
on a file mismatch and can preview missing jobs successfully. With
`--build` it requires a match after rebuilding. Scientific misses leave
these statuses intact. Use `assess --require-objectives` for a separate
scientific gate. Older clients can replay the same receipt and run
`assess` separately.

**Earlier local evidence.** After a different build replaced the current
products, use [historical inspection](../agent-workflows.md#inspect-an-earlier-local-build)
with the original checkout and receipt. The optional project.resume
argument `from_plans` accepts 1 to 50 distinct local plan IDs, each
32 lowercase hexadecimal characters. Each must contribute a successful
committed run for a selected target. Across those plans require one
producer per selected step and benchmark subject. Follow the recorded
input run IDs through earlier plans automatically. Ambiguous selections,
missing runs or files, scratch or adopted inputs and stale evidence
refuse the inspection. No fallback to current products.

Historical inspection returns `from_plans` alongside the comparison.
The plan describes the selected evidence and has no review token.
Use the file comparison and assessment in this response. Separate
`assess` calls use current products. Historical benchmarks require
temporary tables in the project database. No product becomes current
and no measurement is saved. To build, repeat the ordinary preview
without `from_plans` and review the resulting plan. The receipt format
and default exclusion of final work are unchanged.

The [saved study history](script-v1.md#saved-study-history) route
uses the same selection rules for validation. In `project.saved_case`,
send `check` with the study checksum and `history: true` to list
candidate metadata, or with `from_plans` to check files. Add
`against_plans` to compare another complete selection for this study
in the same read. Each list follows the same full ID and coverage
rules. The sets must differ and can share plans. A single selection
can include a saved view. Discovery without a checksum reads the note
alone. See [paired results](script-v1.md#two-validation-selections).

For a single-file handoff use the inspect-only `project.handoff`
operation with the evidence selection and optional `variables` list
of external variable names. It returns a `markdown` string. The CLI
prints that text. Append it once to the author's HANDOFF.md in the
Git root. The first example previews validation without a runtime
connection. The second builds missing validation work after confirmation.
Both use paths from the Git root, as do the JSON definition references.
A separate preview is optional. Each build reviews current inputs.
A project path outside the simple name syntax
uses an explicit PROJECT variable. The generator does not inspect
external values or infer cache requirements. Describe prerequisites,
input identities and scientific decisions yourself. The instructions
explain how to interpret a miss. Assessment outcomes are computed
locally when reading the handoff.

Pass the UTF-8 document as the receipt to resume. It must contain a
single line of three backticks immediately followed by tuldok-replay-v1,
the receipt object, then three backticks on a line by themselves.
The whole document must fit in 256 KiB. For longer notes keep a
separate receipt. Only the receipt object selects work. No surrounding
instructions, environment values or commands in the text are executed.
Inspect the definitions in Git before granting authority. On the local
CLI, --connect, --env and --yes require --build. A preview rejects
those options before opening the project. The --connect option can
bind an unbound runtime before plan review. It never replaces another
interpreter. Declining the build leaves that explicit connection in
place. Delegated callers can inspect a handoff and request approval
through the ordinary plan.

A staged note or a tracked edit inside the configured source paths
can produce `dirty`. Review and commit the changes or check from a clean
worktree. A scratch build cannot establish a committed comparison.

To read one JSON or Markdown file without opening the project, use
[resume --summary](script-v1.md#read-a-named-receipt). The named file
can differ from the committed bytes reviewed in export.

Ordinary resume returns validation and final arrays, a plan with the
usual review token, state and files. By default only validation is selected.
Validation cannot depend on any declared final target. With include_final,
the plan covers both panels. The owner still reviews before execution.

| State | Meaning and next action |
| --- | --- |
| needs-build | Missing, damaged or exploratory work. Review the plan and connect local prerequisites before building. Files is empty. |
| matched | Every selected digest agrees. Check the scientific decision separately. |
| different | A current file differs. Inspect the paths and hashes before taking further action. |

Each files row identifies the target, subject (empty for steps), name,
local path, run and producing Git commit. The original object gives the
other run, source, commit and path. Earlier versions omit original and
the local commit. A receipt source cites the unsigned run and commit
from the handoff with a null path. A local trial check supplies a
verified product path and either working-files with a null commit or
git with the recorded commit for a committed control. Keep paths private.
A reused control can have the same run on both sides.

For a receipt comparison the optional file field `producer` is
`cited-run` when the local run and commit match the citation for
the same target and subject. A different run ID yields `different-run`
regardless of the digest. A matching ID with contradictory commits
raises conflict. Check the original receipt and the local run record.
This identity check does not authenticate an author or establish an
independent reproduction. Working-file trial comparisons omit this field.

After verification each distinct different producer can appear in
[`input_history`](script-v1.md#saved-study-history). Tuldok follows
recorded input IDs from that producer and the cited run in this store.
It reports shared input runs with their shortest distance from each
producer. An unavailable or incomplete history cannot establish separate
inputs. These derived rows stay out of the Git receipt and have no
effect on the file verdict, coverage or permission to run work.

The comparison field specifies how to read expected (original) and
sha256 (local). Both are SHA-256 hex digests.
The bytes comparison covers every byte. For benchmark outputs with
role results, observations covers the decoded JSON in sorted-key compact
ASCII form, omitting only top-level commit and produced. All case IDs,
groups, values, flags, timing metrics and row order matter. The local
product still passes the original full integrity check. Use assess
separately for registered numerical tolerances and objectives.
Inspection exits successfully for matched or needs-build. With --build
only matched succeeds. A difference, refusal or failed check exits
nonzero. Missing or changed files never produce a successful match.

## Review a captured script

In Overview, editors can choose **Import captured script**. Use the
JSON from [tu capture](../agent-quickstart.md#capture-an-existing-python-environment)
or a saveable script preview for this project. A file selection or
paste stays in the tab during review. The browser accepts UTF-8 JSON
up to 1 MiB. Expand **Capture notes and original JSON** to check
warnings and all fields. Remove secrets before making a capture.

Check the files on disk. The receipt binds the declaration and
project manifest. Source bytes can change and a digest alone cannot
establish who created the receipt. Finish other pending edits first.
Use **Change capture** to replace a draft or **Keep script** to send
the original JSON for validation. A mismatch requires a fresh preview.
For a preview with pinned local inputs, use the owner CLI to reselect
each file.

Keeping stages a new step or benchmark and its environment as
unsaved edits. A matching environment can be reused. Keeping
doesn't run the interpreter, install packages or request work.
Save after checking all unsaved edits. Commit the reviewed files,
connect the environment and review a plan before requesting a build.
For a working-file experiment, see [local trials](#local-trials).

## Local trials

A trial adds one new Python step through the ordinary script writer.
See [a first trial](../agent-quickstart.md#get-a-validation-result).
For a script with NumPy and a local data variable, use the
[local data example](script-v1.md#local-data-arguments) or
the following Python example.

```python
import os
from tuldok_project import v1

def review(proposal: v1.TrialReview) -> bool:
    print(proposal)
    return input("Run this exploratory command? [y/N] ").strip().lower() == "y"

answer = v1.trial("project", "baseline", ["python", "fit.py", "{output}", "--baseline"],
                  interpreter=os.environ["CPU"], use=["numpy"], outputs={"cases": "cases.csv"},
                  extra_env={"DATA": os.environ["DATA"]}, confirm=review)
print(answer["state"], answer["run"], answer["problem"], answer["outputs"])
```

The local operator explicitly selects a trusted interpreter and package
names. For Python alone use `trial --cpu "$CPU" --stdlib` or
`v1.trial(..., interpreter=cpu, stdlib=True)`. Omit --use in this case.
The isolated metadata probe runs before the script review.
Nothing is installed. The interpreter binding stays local. Definitions
hold exact versions. If the runtime is already connected, omit interpreter
and use. To change an existing binding, explicitly review and connect the
replacement. Avoid secrets and machine paths in scripts and arguments.
Keep logs and results local. User code can print private data.

### Device selection for ordinary scripts

CPU is the default. `tu trial --cuda /absolute/path/to/python --use torch`
selects CUDA and pins the installed torch version. Add other packages with
repeated `--use`. Reuse a connected runtime with `--device cuda`. For
`tu script`, use `--device cuda` and exact `--package torch=VERSION` pins
for a new environment or an offline preview. A named `--environment`
selects the definition, independently of the device choice. It defaults
to the device name. Existing CPU definitions and old CPU preview receipts
keep their meaning. Choose a fresh name if the device or pins differ.

For [a JAX script](../../examples/jax-trial/) use `--use jax --use jaxlib`
and pin the installed CUDA plugin and PJRT packages as well. For an
offline preview pass the equivalent `--package NAME=VERSION` flags.
With JAX selected, CUDA probes, training and GPU serving use
`JAX_PLATFORMS=cuda` and `XLA_PYTHON_CLIENT_PREALLOCATE=false`.
The check requests local CUDA devices explicitly. A CPU fallback
fails the check. These settings avoid [the default up-front memory
reservation](https://docs.jax.dev/en/latest/gpu_memory_allocation.html).
Allocation can still grow and fragment. Keep the workstation limits
enabled. Select visible devices before starting Tuldok. Remove
conflicting step or trial overrides. Explicitly check the result
device in your code, since a trusted script can change its own settings.

CUDA commands created this way declare `run.resources.gpu: true`. They
default to 60 seconds per launch, including CUDA steps, recipes and
benchmarks created in the workspace form. Use `--seconds` or change the
time limit on the form for longer work. Existing definitions keep their
own limits. Handwritten and advanced JSON definitions still control
the runtime and GPU request independently. Set both for CUDA training.

For a local trial, set `CUDA_VISIBLE_DEVICES` in the calling process before
starting Tuldok. The isolated package inventory hides CUDA. A first trial
connection needs the [GPU slot](#the-gpu-lock) for its device check. If
busy, the step is already saved. Wait, connect the named environment and
review the step with `tu plan project steps/NAME --scratch`. A connected
trial can wait for the slot like other builds. A local CUDA trial refusal
leaves no trainer process. For a failed check, fix the environment and
use `tu check-environment project cuda` with the appropriate runtime name.

Once a CUDA command holds the slot, Tuldok checks availability with the
launch mask, verifies the declared package versions and compares the
interpreter and device report to the recorded check. A mismatch stops
launch. Check the environment again before reviewing new work. The device
name alone cannot distinguish two boards of the same model. Queue and
interpreter checks are outside the command's wall limit. This procedure
cannot prove that arbitrary code places every tensor on CUDA. The script
owns placement. See [GPU memory checks](#gpu-memory-checks) for optional
device monitoring.

### Reviewing a trial

The trial saves definitions and the local binding before confirmation.
Review the proposed working files, selected runtime, inputs, commands,
output roles, variable names and limits. Unknown costs stay unknown.
`TrialReview.device` names the environment device. `cuda` carries the last
CUDA report or null. TrialReview.seconds and disk_gb can include fractional values.
The plan supplies the exact run-directory threshold in bytes.
Limits apply to the new command. The launcher checks elapsed time
and disk usage periodically. One requested CPU thread is advisory.
No sandbox is implied. The callback must return True to start. Source
and plan changes observed on confirmation stop the trial. Keep working
files fixed during execution. Only declared and detected sources are
tracked. Check external input identity in the script. A variable name
alone does not identify a dataset.

`v1.capabilities()["local_trial"]` lists the fields and states.
TrialResult gives target, state, run ID, elapsed seconds and problem,
a mapping from output names to local paths, and stdout and stderr.
Each TrialLog carries text, byte offset, size if available and bytes
skipped. The tail is bounded at 8,192 bytes. Decline returns no run
or logs. A successful trial remains exploratory. For failed, timed-out,
over-disk, cancelled or unknown attempts, inspect the retained run.
A stale review, unready input or conflict raises v1.Error. Inspect
status and runs before retry. The same step name cannot schedule a
second trial. For a saved step review its plan and build explicitly.

Use `tu run FOLDER RUN_ID --logs` to read the recorded outcome and
the last 8,192 bytes at most of each local log. With `--json` this adds
a `logs` object containing `stdout` and `stderr` text plus the total
file sizes `stdout_bytes` and `stderr_bytes`. A missing size is null.
A zero size indicates an empty file. Logs may contain private data.
Omit `--logs` to leave them out of the response. This command reads
the selected attempt even if a later attempt succeeded.

This is a trusted local owner interface. No delegated credential gains
direct execution. Use the workspace request and approval flow for
delegation. Use script to save without running. For an existing study,
build --connect ENVIRONMENT=INTERPRETER preserves the same binding
rule even when execution is declined.
