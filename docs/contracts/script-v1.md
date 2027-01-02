# Python v1 results and recovery

[Start here](../agent-quickstart.md). Methods return JSON-compatible
records. capabilities() gives each operation's closed argument schema,
authority rule and required result keys. Use bare names with Project.call.
Prefer project_folder credentials when different people need distinct
identities. Inspect the grants before using them.

## Save one benchmark with its original inputs

```python
inventory = v1.save_benchmark_products(project_directory, "score", destination)
checked = v1.verify_saved_benchmark_inputs(destination, "score")
```

`save_benchmark_products(directory, benchmark, destination, *, matching=False,
from_plan=None, dsn=None)` selects the current evaluations by default.
They may be partial. For a complete matching panel use `matching=True`
or provide an exact plan ID. The [CLI selection rules](project-folder.md#save-a-benchmark-with-its-inputs)
apply. Supply a new directory outside the checkout and product storage.
The local database is required to save. Verification works offline.
The export includes original input products, potentially private data.
Discover the method through `v1.capabilities()["benchmark_export"]`.

## Save a specific run from a local project

```python
inventory = v1.save_run_products(project_directory, run_id, destination, with_inputs=True)
checked = v1.verify_saved_inputs(destination, run_id)
```

`save_run_products(directory, run, destination, *, with_inputs=False,
with_lineage=False, dsn=None)` requires the local project database.
Discover it through `v1.capabilities()["run_export"]`. Supply a new
destination outside the project, checkout and product home. The call
returns the inventory and leaves current products unchanged. The
[CLI selection rules](project-folder.md#saving-an-earlier-run) apply.
Use `with_lineage=True` for links alone or `with_inputs=True` for links
and their recorded products. The verification call works offline.

## Read saved evidence without a database

`v1.VERSION` remains 1. Discover these additive local Python readers through
`v1.capabilities()["offline_evidence"]`; they are not `Project.call` operations
and grant no workspace authority. Each descriptor supplies its public function,
CLI equivalent, closed argument schema, versioned report format and required
result keys (or the batch array’s item format and item keys). Paths may also be Python path-like objects. Installed project-format
dependencies are required; PostgreSQL's Python driver, a database and a product
store are not. No project code runs and missing history is never fetched.

```python
from tuldok_project import v1

selection = dict(revision=full_commit, baseline_benchmark="control",
                 baseline_subject="fit", candidate_benchmark="candidate",
                 candidate_subject="fit", metric="loss")
report = v1.compare_saved_evidence("project", **selection)
# The comparison reader returns JSON-compatible data; it writes no report file.
# Read a separately supplied saved report against its original committed sources:
try:
    same = v1.check_saved_evidence("project", "comparison.json")
except v1.Error as error:
    print(error.code)
    print(v1.capabilities()["offline_evidence"]["next_actions"].get(error.code))
context = v1.read_case_context("project", revision=full_commit,
                               benchmark="control", subject="fit")
```

`compare_saved_evidence(directory, *, revision, baseline_benchmark,
baseline_subject, candidate_benchmark, candidate_subject, metric)` returns the
[existing saved comparison JSON](../compare-saved-evidence.md). It reads exact
committed definitions and aggregate summaries, ignoring dirty working copies.
It does not return paired observations, causal evidence or a new scientific
assessment. `check_saved_evidence(directory, path)` uses that same reader and
strict saved-report decoder. It refuses changed recorded values; reformatting
JSON alone is allowed. It does not trust the supplied report's conclusions.
`read_case_context(directory, *, revision, benchmark, subject)` returns the
[existing authored-context JSON](../case-context.md), including explicit sampling
unknowns and `scientific_verification=False`. Card contents are not read.

`compare_saved_evidence_many(directory, *, revision, baseline_benchmark,
baseline_subject, candidate_benchmark, candidate_subject, metrics)` returns an
ordered list of the same reports as separate single-metric reads. `metrics`
is a list or tuple of one to sixteen distinct metric IDs. Missing or invalid
selections refuse the whole call; no partial result is returned. The reader
shares immutable Git reads and parsers only during that call, and returned
reports share no mutable values. This is not a saved batch format or a new
scientific assessment. CLI equivalents are `--metrics NAME OTHER_NAME` and
optional `--compact` for whitespace only. Do not use a batch with `--save-review`
or `--check-review`; those preserve the original single-report contract.

Expected reader refusals raise the public `v1.Error`, whose `code` matches the
CLI's typed error code. Messages contain fixed guidance, not private paths,
selector text or Git stderr. For `unknown-commit`, use a local checkout
containing the report's exact `revision`, then retry the same read. A full-history
Git delivery may carry it; a one-commit snapshot can omit it despite identical
visible files. Ask the project owner for the required history when unavailable;
do not rewrite the pinned revision, substitute current summaries, fetch
implicitly, connect a database or retrain as a workaround. `stale` means review
the report and its selected producing evidence before retrying. `invalid` or
`not-found` means check the selection and committed files; `io-failed` means
check local input access. The shared `next_actions` mapping also documents the
other supported refusal codes. Programming errors are not broadly suppressed.

None of these reads confirms scientific validity, held-out evaluation, independent
samples, successful reproduction or permission to run work. Existing managed
`operations`, authentication, approvals and `Project` behavior are unchanged.

For a CPU script that needs only the standard library, check
`v1.capabilities()["local_trial"].get("stdlib")`. Use `stdlib=True`
and a trusted interpreter for `v1.trial`, or `packages={}` for
`v1.script` and `draft_script`. Both CLI commands accept `--stdlib`
instead of package pins. Omit the package choice to reuse an existing
environment. Python version checks still apply. Installed packages
remain importable. See [environment compatibility](project-folder.md#environment).

Check for `"cuda"` in `v1.capabilities()["local_trial"].get("devices", [])`
before using the local CUDA path. Pass `device="cuda"` to `preview_script`,
`script` or `trial`. A first trial takes `interpreter` and `use=["torch"]`
plus any other required packages. A new script or a preview takes exact
versions in `packages`, including `torch`. The default environment name
is the selected device. CUDA previews bind both `environment_request.device`
and `definition.run.resources.gpu`. Version 1 of the delegated
`draft_script` operation retains its CPU contract. Version 2 adds
[CUDA declarations and captured previews](#stage-a-capture-with-edit-access).
Review the [local checks and limits](project-folder.md#device-selection-for-ordinary-scripts).

| Field | Shape and meaning |
| --- | --- |
| plan.targets, notes, blocked_targets | Lists of strings, including resolved references and live advice |
| plan.review | SHA256 string for this selection, excluding changing free space |
| plan.scratch | True for an explicit [working-file plan](#retry-with-working-files). Absent on committed plans. Each step’s scratch flag separately describes the previous product. |
| plan.counts | Action name to integer count. build counts scheduled steps |
| plan.steps[] | reference, kind, action and state strings. command is an argument array or null. inputs maps names to reference and optional output name. resources gives declared values, estimate gives forecast or null. scratch and adopted flag exploratory inputs |
| steps[].limits | For a build action, wall_seconds (number) and disk_bytes (integer) per launch, including defaults. Check trial_resources for the recipe of a sweep. Earlier versions omit these fields. |
| steps[].blocked_by[] | reference, rebuild and reason. Review blocked_by_more for omissions |
| request.id, state | String identifier and state. Read status by ID after reconnect |
| request.covers | commit or null, steps with reference and list of subjects, definitions mapping references to digests, products mapping reused references to run IDs |
| request.requested_by, decided_by | actor_id, kind and label. No decision yet gives null for decided_by |
| request.problem, result | Failure or decline message and execution report, nullable |
| status.recovery | For failed, expired or cancelled requests, an object with message (string) and run (local run ID or null). Otherwise null. Absent on older servers. Also returned by wait. |
| status.runs[] | Ordered local run records with id, reference, state, seconds, bytes and problem. Use run for details and progress for each log's next offset |
| Project.evidence(validation, final=(), trials=(), count_above=()) | Portable receipt dict for committed products. See [case counts](#record-a-case-count). |
| Project.handoff(validation=None, final=(), variables=(), study=None, note=None, review=None, trials=(), count_above=()) | Markdown string with one [portable comparison](project-folder.md#portable-comparison). Supply validation references, a [table review](#reuse-an-inspected-table) or a [benchmark review](#reuse-a-checked-benchmark-study). No file is written. |
| Project.check_trials(run=None, control=None, review=None, cite_trials=False) | Inspect a working-file validation step and optional separate control. Returns the same comparison fields as resume plus trials, notes, private review and portable receipt. [Details](#check-a-local-trial). |
| Project.resume(receipt, include_final=False, followup=None, table=None, from_plans=None, observations=False, report=False) | Takes the evidence dict, JSON text or full Markdown string. Returns state, plan, validation, final, coverage, files and assessments. Each file has target, subject, name, run, commit, [original](project-folder.md#portable-comparison), comparison, path, sha256, expected, state (matched or different) csv (named step CSV) and figure (named step SVG). Older versions may omit original, commit, state, csv and figure. Keep local paths private. For [matched rows](#use-matched-benchmark-rows), request `observations=True`. |
| resume.report | Set true to [check a report](#check-a-report) in one inspection. Accepts only receipt and optional include_final alongside it. |
| resume.from_plans | Optional list of local plan IDs. [Historical inspection](../agent-workflows.md#inspect-an-earlier-local-build) echoes the selection. Its plan omits review and cannot be submitted. |
| resume.receipt_check | `all_files_matched` is true only if every declared panel was selected and all its recorded outputs matched. `inputs_sha256` is the selected committed input fingerprint that matched the receipt, including on a pending plan. Optional `matched_observation_rows` counts entries in the selected benchmark result files when the selected files all match. It includes unavailable entries and repeated cases across subjects and metrics. Older versions may omit this object. |
| resume.count_checks[] | Present for receipts with [case counts](#record-a-case-count). Check each state separately from file agreement. |
| resume.coverage | validation and final are each unchecked while selected work needs building, then matched or different for that panel. Final is omitted when declared but excluded, undeclared when absent. The top-level state applies to selected files only. Older clients may omit coverage. |
| resume.table | Optional page in the [ordinary CSV shape](#ordinary-csv-outputs). Absent by default, null for a requested page on needs-build or different. |
| resume.assessments[] | One assess report per selected benchmark with criteria. Validation only unless include_final is true. An empty list makes no scientific claim. Older versions omit this list. |
| assess | benchmark, commit or null, reproduction (Git summary comparison only, pending, unavailable, undeclared, different or matched), reason or null, statistics (names selected for comparison), metrics and objectives. Older versions omit statistics. |
| assess.metrics[] | metric, absolute and relative limits, optional observations, comparisons, mismatches and up to ten difference examples with subject, group, field, published and local values. For a single comparison with no differences, optional `statistic` contains those five fields. Within tolerance the two values can differ. Always check `reproduction` for provenance. |
| assess.objectives[] | rule, status (pending, incomplete, missed or met), passed count or null, cases, misses (null for incomplete or pending, absent in older versions) and up to ten examples with case, value and target. A complete one-case objective includes its measured value for either outcome. Check availability before interpreting a value. |
| compare | rows for the requested page, total, summary, selected case and trace when available. Inspect reason when no trace exists. With also_metrics, additional maps each extra metric ID to its own page |

For a passing multi-case objective with a fixed target, look for
`row.get("limiting_case")`. It contains the `maximum` for an upper
limit or the `minimum` for a lower limit in its `kind` field. Use its
`selection` exactly as for a missed example. Older versions omit this
field. A relative target varies by case and has no single fixed limit.

## Review an archived study

```python
from tuldok_project import v1

review = v1.review_study(collection, project_id, full_revision)
if review["status"] != "no-exclusion":
    raise ValueError(review["exclusion"]["reason"])
```

The offline check returns `project`, `revision`, `updated`, `status`,
`distance` and `exclusion`. A direct decision has status `excluded`
and distance zero. A recorded inventory path gives `review-source`
and the number of links to a nearest exclusion. The exclusion contains
its own project ID, revision and reason. When none is found, distance
and exclusion are both `None`. This does not validate the science.
Missing entries and invalid records raise `v1.Error`.

Only `exclude="reason"` requests a write. Supply 1–500 printable
characters on one line with some non-whitespace text. Check `updated`
to see whether the library changed. See [review scope and handoff](../research-projects.md#exclude-an-invalid-analysis-from-conclusions).

## Preserve empty directories through Git

Call `v1.save_product_layout("saved")` on the complete export before
committing it alongside `saved.layout.json`. In a fresh clone use
`v1.restore_products("saved", "../restored")` to build a new verified
copy. Both return the original inventory and raise `v1.Error` on failure.
Check for `product_layout` in `v1.capabilities()` on older installations.
See [transfer limits and precautions](project-folder.md#carry-saved-products-through-git).

## Back up a private project

```python
receipt = v1.backup_project('project', '/private/new-backup')
print(receipt['sha256'])
```

`backup_project` accepts an optional `dsn`. Use a new destination.
Keep the reported digest separately. On the receiving system call
`v1.verify_backup(directory, expect=saved_digest)`. Verification reads
the copy locally without opening a project, restoring SQL or executing
the saved code. With no `expect` it checks internal agreement only.
The digest provides no authentication of the original author.

For an inventory of published saves in **all** run outputs, including
completed products, pass `checkpoints=True` or use
`tu verify-backup DIRECTORY --expect DIGEST --checkpoints --json`.
Check `capabilities()['verify_backup'].get('checkpoints')` for support.
Without the option the return value remains the receipt. With the option
the result contains `backup` (the same receipt) and `output_checkpoints`,
ordered by run ID and numeric step. Each entry gives `run`, `step`,
`identity` (manifest SHA-256), `bytes` and `sha256` (state SHA-256).
The receipt's `checkpoints` count covers interrupted recipes only.
The inventory overlaps that count. Never add them together.

Verification checks published manifests, run IDs, lengths and hashes
without decoding trainer state. Private staging slots are excluded.
An inconsistent save fails the whole request. A valid inventory cannot
establish trainer compatibility or which attempts can continue.

To preserve the entire private research library, pass the optional
`library=path` keyword or use `--include-library FILE`. Check
`capabilities()['backup_project'].get('include_library')` before
using this option with an older installation. The file must be a valid
research map of at most 8 MiB containing this project at the current
commit. Both backup and verification then return a `library` object
with the number of `studies` and the file's `sha256`. Verification
checks the original bytes in `payload/research.map.json` as part of
the sealed payload. External report files are outside the copy.
Readers predating the option reject these extended backups. Omitting
the argument keeps the ordinary layout and omits the field.

Both calls return the `tuldok_project_backup_v1` receipt. Fields include
`format`, project ID in `project`, relative project `folder`, Git `revision`,
active Git `branch` (null for detached HEAD), counts of `runs`,
`products` and interrupted `checkpoints`, `warnings`,
the payload tree digest `payload_sha256` and the complete receipt identity
`sha256`. Earlier receipts have no `branch` field. Use a current verifier
for new receipts. The CLI equivalents are `tu backup-project PROJECT DIRECTORY --json`
and `tu verify-backup DIRECTORY --expect DIGEST --json`.
See [private storage and recovery](../research-projects.md#make-a-private-project-backup)
for data included, privacy and restore instructions.

## Choose a saved comparison

The offline catalog covers each public `v1.compare_saved_*` reader.
Choose the unit before comparing. A case can appear in several fits.

| Question | Reader | Selection |
| --- | --- | --- |
| Where did one fitted model regress? | `compare_saved_cases` | Candidate subject, baseline subject and metric. Use `also` for other metrics on the same pair. |
| Which starts got worse after changing policy on one fit? | `compare_saved_cases` | Use `baseline=None` and `baseline_metric` for [two readings from one evaluation](#compare-two-readings-in-one-evaluation). |
| What did the matrix change on validation? | [`compare_saved_matrix`](#recover-a-saved-matrix-comparison) | The committed design path and a complete export with input links. |
| Which candidate wins across matched fits? | `compare_saved_seeds` | A metric and `arms` in setting, baseline, candidate order. Use `compare_saved_seed_metrics` to check multiple outcomes together. |
| How does an arm gap move when two settings change? | `compare_saved_switches` | Two arms, two integer factors and their common anchor. |
| Did replay change the exported files? | `compare_saved_products` | Two export directories. Check shared run IDs before interpreting identical files as replication. |
| Which tensors changed? | `compare_saved_weights` | Two runs and their SafeTensors paths. The `exact` engine checks stored bytes. |

For `compare_saved_conditions`, `compare_saved_switches` and
`compare_saved_grid`, pass `verify_inputs=True` to check the recorded
training inputs alongside the scores. Pass `expect_inventory=digest`
to also require a trusted SHA-256 of `products.json`. Either option
adds `verified_inputs` and `fit_inputs` under the [same rules as saved
seeds](project-folder.md#verify-the-inputs-behind-a-seed-comparison).
Inspect `fit_inputs["by_evaluation"]` for the fit behind each evaluation
and `fit_inputs["identical_fit_trees"]` for matching output trees.
Matching files and settings cannot establish independent training.

For readers with several output shapes, `result_format` and `result_keys`
describe the default. `result_variants` maps each additional format to its
full list of required keys. Dispatch on the returned `format`. For two subjects,
`trace_over` selects traces even when averaging, then `average_over`
selects means, then a nonempty `also` selects a multi-metric report.
For weights, `engine="exact"` selects the identity report. Omit unused
options. The schemas describe JSON arguments. The reader also checks
the requested names, historical settings and available data.

### Verify the inventories behind a comparison

If you have trusted SHA-256 digests of the original `products.json`
files, give one digest for each directory argument. Both readers
also accept unpinned copies. With one directory, use only
`expect_inventory`. For two directories the digests follow the
argument order. The first directory is the earlier export for
products and the candidate for weights.

```python
diff = v1.compare_saved_products(before, after, expect_inventory=before_sha,
                                 expect_other_inventory=after_sha)
scan = v1.compare_saved_weights(
    after, "recipes/fit", "model.safetensors", "recipes/fit", "model.safetensors",
    other_directory=before, engine="exact",
    expect_inventory=after_sha, expect_other_inventory=before_sha,
)
```

A changed inventory raises `v1.Error`. Successful reports retain
their existing format. See [verification scope](project-folder.md#compare-saved-weights-offline)
before attributing a change to a particular producer.

## Compare two readings in one evaluation

If an evaluator scores two policies on each start, keep the same
subject and select two metrics. Both must measure the same outcome.

```python
report = v1.compare_saved_cases(
    project, directory, "lookahead", "timing-clock-228",
    baseline=None, metric="lookahead", baseline_metric="cheap", limit=3,
)
if report["ranking"]["complete"]:
    print(report["evaluation"]["run_id"], report["ranking"]["rows"])
```

The `tuldok_saved_case_pair_v1` report carries one evaluation identity,
the historical benchmark digest, the two metric IDs, `better`, `units`
and a `ranking`. Differences subtract the baseline metric. The reader
requires matching direction and units. When neither metric declares
units the result has `units=None`. Confirm the scale and meaning from
the evaluator. Matching labels alone cannot prove comparability.

The [case ranking rules](project-folder.md#compare-saved-cases-offline)
apply inside `ranking`. With `trace_over`, read the trace there instead.
Unused `average_over` and `trace_over` fields are null. Omit `also`.
The reader checks the saved score tree. For a lineage export, check
`verify_saved_benchmark_inputs` separately before attributing changes
to a fit.

## Inspect both arms of a paired case

Use [saved conditions](project-folder.md#compare-saved-conditions-offline)
when every case has two measurements under each of two conditions.
The report keeps the full study summary and optionally adds case details.

```python
from tuldok_project import v1

report = v1.compare_saved_conditions(
    "project", "saved", "test", "ordinary", arms=("objective", "direct", "jepa"),
    change=("method", "magnitude", "density"), split=("future", "continue", "turn"),
    case_ids=["scene-8000030", "scene-8000043"],
)
for case in report["case_details"]:
    for level in case["levels"]:
        for pair, row in zip(report["pairs"], level["before"]["by_seed"], strict=True):
            print(case["case"], level["level"], pair["seed"], row["gap"])
```

Use `all_cases=True` in place of `case_ids` to include every case.
Each gap is the candidate score minus the baseline score. Check
`better` for the direction of improvement. A failure raises `v1.Error`
without returning partial results.

## Recover a saved matrix comparison

```python
from tuldok_project import v1

result = v1.compare_saved_matrix(project, directory, "design.json",
                                 expect_inventory=pin, limit=5)
print(result["commit"], result["metric"], result["better"])
control = result["arms"][0]
for change in result["comparisons"]:
    print(change["candidate"], control, change["mean"], change["regressions"])
```

Pass a repository-relative `design` string. Optional keywords are
`benchmark=None`, `limit=20`, `expect_inventory=None`, `case_ids=None`
and `follow=False`. The
[CLI selection rules](project-folder.md#recover-a-saved-matrix-comparison)
apply. The export must include input links. Supply the trusted
inventory digest to detect replacement of the entire export.

In `tuldok_saved_matrix_v1`, `arms` contains just the ordered arm
names, starting with the control. Each `runs` entry pairs its seed
with an `arms` dictionary of evaluation identities. Look up the fit
by evaluation run ID in `fit_inputs.by_evaluation`. The
`design_sha256` covers the exact design file. The `matrix_id`
identifies the design with its expanded template inputs.

For a repeated question about the same committed design, the Python
process can remember which paths to request together from Git. Each
call still checks the committed files and verifies the saved evidence.
Separate CLI processes do not share these path hints.

Pass `case_ids=["validation-4"]` for named cases in request order
or `follow=True` for the first `limit` regressions per candidate.
Either adds `case_details` to each comparison. Each row gives the
case, its one-based `regression_rank` across all losses (`None` if
it did not regress), the `mean` change and three arrays in seed
order, `baseline`, `candidate` and `by_seed`. With `follow=True`, also
look for [hidden_case_detail](#follow-individual-cases) on each
comparison, even when its list of mean losses is empty.

The `by_seed` differences follow `runs` order and subtract the
control from each candidate. Matched readings are averaged within
case and cases receive equal weight. This descriptive summary
does not estimate source-weighted effects or confidence intervals.
`verified_inputs` records the checked output trees. The report
keeps `fit_lineage_verified` false because matching those files and
settings cannot establish independent training or budget compliance.

## Compare seed agreement in a saved export

Use the historical Git project and a complete, trusted export.
No database or project execution is needed.

```python
from tuldok_project import v1

report = v1.compare_saved_seed_metrics(
    "project", "saved", "chars-validation", ["energy", "mse", "agreement"],
    arms=("gated", "false", "true"), arm_type="boolean", limit=5,
)
for metric in report["metrics"]:
    for pair in metric["comparisons"]:
        print(metric["metric"], pair["candidate"], pair["regressed_cases"],
              pair["unanimous_regressions"], pair.get("primary_overlap"))
```

Use `reading_limit` on `compare_saved_seed_metrics` to set the total
number of selected readings allowed. The default is 200,000. Use an
integer from 1 to 1,000,000. The [Steering veto example](project-folder.md#compare-mean-losses-with-losses-on-every-seed)
uses `reading_limit=262144` for eight outcomes. A matched seed still
has a 200,000-reading ceiling across its arms. The 64 MiB results
budget applies to the complete request. All groups count before case
selection, even with `limit=1`. A larger budget changes neither the
report format nor the statistical assumptions.

For a complete export saved with `--with-lineage`, request the
[recorded input checks](project-folder.md#verify-the-inputs-behind-a-seed-comparison)
with either `compare_saved_seeds` or `compare_saved_seed_metrics`.

```python
from tuldok_project import v1

report = v1.compare_saved_seeds(
    project, directory, "span-validation", "nll",
    arms=["window", "0", "32"], arm_type="integer", verify_inputs=True,
)
print(report["verified_inputs"]["inventory_sha256"])
for evaluation, fit in report["fit_inputs"]["by_evaluation"].items():
    print(evaluation, fit["run_id"], fit["commit"])
```

The added `verified_inputs` follows `verify_saved_benchmark_inputs` and
includes the digest of the inventory used for the comparison. Passing
`expect_inventory=digest` enables the checks and requires the given SHA-256.

The `tuldok_saved_seed_metrics_v1` report shares the ordered `runs`,
`arms`, seed setting, benchmark and provenance of
[the single-metric comparison](project-folder.md#compare-saved-seeds-offline).
Each of the one to 16 ordered `metrics` has its own `better`
direction, `readings_per_run`, arm `levels` and `comparisons`.
Each comparison includes the single-metric fields, including
`seed_disagreement` for losses hidden by a mean, plus
`unanimous_regressions`. On additional metrics, `primary_overlap`
counts `worse`, `better` and `tied` by mean among the same candidate's
primary mean losses. Its `unanimous_both` counts strict losses on
every seed on both outcomes. These counts precede `limit`. See the
[matching rules](project-folder.md#compare-mean-losses-with-losses-on-every-seed).
The results are descriptive and fit lineage is unverified.
A failed check raises `v1.Error` without a partial report.

### Check whether two seeds determine the direction

For three or more matched seeds, the `seed` summary of a saved
comparison or paired change includes the `median` of its `by_seed`
differences. The `omit_two_range` gives the lowest and highest
remaining means. Each pair in `omit_two_indices` gives zero-based
positions in the same order as `by_seed`. For example, given a
single-metric report, recover the seed labels and all arm run IDs.

```python
counts = report["comparisons"][0]["seed"]
if "omit_two_range" in counts:
    for bound, pair in zip(counts["omit_two_range"], counts["omit_two_indices"], strict=True):
        print(bound, [report["runs"][i] for i in pair])
```

Both bounds use the original sign convention. Sorting is stable.
The low bound omits the last two entries in ascending order and
the high bound omits the first two. Ties can give several valid
pairs. This diagnostic keeps the recorded fits fixed and makes no
claim about independent replication or confidence.

### Separate fresh and historical cases

If a benchmark labels fresh cases with `fresh-`, both saved seed
readers accept `case_subset={"prefix": "fresh-", "count": 512}`.
Choose the prefix and expected count before looking at outcomes.

```python
fresh = v1.compare_saved_seed_metrics(
    "project", "outputs", "lottery", ["lottery", "learned"],
    arms=["signal", "constant", "clock"], verify_inputs=True,
    paired_change="describe", case_subset={"prefix": "fresh-", "count": 512},
)
print(fresh["case_subset"], fresh["paired_change"]["by_seed"])
```

The prefix matches literal, case-sensitive characters at the start of
each case ID. It must be printable and contain a non-space character.
The count must be a positive integer. Missing or extra matches stop
the request. The response adds `case_subset` with the prefix, count and
`declared_cases` for the full benchmark. Top-level `cases`, readings
per run, levels, changes and rankings cover the selected cases. All
original seeds and run identities remain. The reader still requires
the full aligned panel and applies the same input limits. Equal counts
alone cannot guarantee identical membership across exports. Pin the
inventory when comparing results from the same export.
When following cases, ranks and details use the selected cases only.
Asking for a specific case outside the subset fails.

## Follow individual cases

Both `compare_saved_seeds` and `compare_saved_seed_metrics` accept
`case_ids` (a list or tuple of 1 to 200 distinct case IDs in display
order) or `follow=True` (the candidate's displayed primary losses).
Choose at most one. Both use the [CLI selection rules](project-folder.md#follow-a-case-across-seeds-and-metrics).

```python
report = v1.compare_saved_seed_metrics(
    project, directory, "test", ["sharp", "ordinary", "sharp_change", "ordinary_change"],
    arms=["objective", "direct", "jepa"], follow=True, limit=1,
)
for metric in report["metrics"]:
    for case in metric["comparisons"][0]["case_details"]:
        print(case["case"], case["regression_rank"], case["mean"])
        for run, change in zip(report["runs"], case["by_seed"], strict=True):
            print(run["seed"], change)
```

With either option each comparison gets a `case_details` list.
Each entry gives the `case`, one-based `regression_rank` among all
mean losses on that metric (ties by case ID, `None` for no mean loss)
and three lists in `runs` order. The `baseline` and `candidate` lists
give per-seed means within the case. The `by_seed` list averages
candidate minus baseline over paired readings within each seed.
Subtracting displayed means can give a different result through
rounding. The `mean` weights seeds equally.

With `follow=True`, a candidate can lose on an individual seed
even when its mean improves or ties for that case. If this happens
on the first metric, `hidden_case_detail` gives one extra row in
the same format on every metric. It follows the first metric's
`seed_disagreement["largest_hidden_loss"]` by case ID. Its rank
on a later metric can be different. It leaves `case_details` and
the mean-loss limit unchanged. The key is absent with named cases,
without selection and when no primary case qualifies.

## Compare policies within the same fits

When a benchmark covers one training arm and scores several policies
per fit, set `paired_change="within-arm"` and give the arm setting and
its only value. For a trusted steering export use

```python
report = v1.compare_saved_seed_metrics(
    project, directory, "depth", ["lookahead", "feedback"],
    arms=["signal", "clock"], paired_change="within-arm",
    expect_inventory=pin, limit=3, follow=True,
)
change = report["paired_change"]
print(change["mean"], change["seed"]["omit_one_range"])
for row in change["ranking"]["case_details"]:
    print(row["case"], row["by_seed"])
```

The metrics keep their levels and have empty between-arm
`comparisons`. The change has `positive_means="improvement"`, the
common `better` direction, `mean`, `by_seed` and a `seed` sign and
omission summary. Differences are paired before averaging groups
within a case, cases within a seed and seeds equally. Both metrics
must have matching units, direction, cases and group labels, including
outside a selected case prefix. No sign test is implied.

For each within-arm change, `case_counts["by_seed"]` gives the numbers
of `improved`, `worsened` and `tied` cases in `runs` order. Use
`case_counts["opposite_indices"]` to locate seeds where the strict
count difference and mean improvement have opposite signs. An equal
count or zero mean never qualifies. To see which fits lost on average
despite improving more often, use

```python
counts = change["case_counts"]
for i in counts["opposite_indices"]:
    if change["by_seed"][i] < 0:
        print(report["runs"][i]["seed"], counts["by_seed"][i])
```

`mean_gain` and `mean_loss` in `case_counts` are positive magnitudes
averaged over all improved or worsened case and seed pairs respectively.
An empty group has a null mean. Each case counts once per seed after
averaging its matched group differences. The selected case prefix
changes the population. Display limits and case details do not.
These summaries describe repeated measurements on the same fits.

The nested `ranking` has `regressed_cases`, `unanimous_regressions`
and limited `regressions`. Its differences use raw after minus before,
including when lower is better. With `case_ids` or `follow=True` the
ranking also includes `case_details` where baseline means before and
candidate means after. Explicit `metric_pairs` return `paired_changes`
in request order. Follow uses the same cases from the first pair for
every pair, including the separate `hidden_case_detail` when present.
For paired prefixes the difference ranking selects its own hidden
case from the first pair and gives both improvements in seed order.
See [the command example](project-folder.md#did-the-same-trained-models-do-better-under-a-different-policy).

To measure how the policy effect changes under another condition,
pair two sets of cases within each evaluation.

```python
report = v1.compare_saved_seed_metrics(
    project, directory, "shift", ["near", "reverse"],
    arms=["signal", "clock"], paired_change="within-arm",
    case_subset=dict(prefix="base-", count=2048, paired_prefix="fast-"),
    expect_inventory=pin,
)
first = report["paired_change"]
second = first["paired_subset"]
print(first["mean"], second["mean"], second["difference"]["mean"])
print([report["runs"][i]["seed"] for i in second["opposite_indices"]])
for row in second["difference"]["ranking"]["regressions"]:
    print(row["case"], row["paired_case"], row["mean"])
```

Only `within-arm` accepts `paired_prefix`. Both disjoint prefixes must
match the requested number of cases with identical nonempty suffixes
and group labels. Each change gains a `paired_subset` containing the
second improvement and its `difference` from the first. Both include
`by_seed`, `mean` and `seed`. Tuldok combines the four readings per
group before averaging, so subtracting rounded means can differ.
`opposite_indices` excludes ties. The original levels and ranking still
describe the first selection. Matching IDs cannot establish that
the inputs are comparable or the observations independent.

`paired_subset.difference.ranking` ranks negative changes in benefit
by mean over fits, most negative first. Each case includes the first
ID in `case` and the second in `paired_case`. The same `limit` applies
to both rankings. For `case_details`, give first-prefix `case_ids`
or use `follow=True` to follow the first pair's displayed benefit
declines for every pair. This selection is separate from following
the first pair's ordinary losses. Here `baseline` and `candidate`
are per-seed improvements at the first and second prefixes respectively.
`by_seed` uses the four original readings per group. Use it directly
to avoid subtracting two rounded improvements.

## Compare paired improvements

For [two measurements of the same outcome](project-folder.md#which-arm-benefits-more-from-a-change)
use the existing multi-metric reader. The optional `paired_change`
argument for two arms accepts `"describe"`, `"by-arm"` or `"independent-seeds"`. Omitting
it preserves the original ranking and response shape.

```python
report = v1.compare_saved_seed_metrics(
    project, directory, "reflection", ["zero", "symmetric"],
    arms=["signal", "constant", "clock"], paired_change="describe",
)
change = report["paired_change"]
for run, value in zip(report["runs"], change["by_seed"], strict=True):
    print(run["seed"], value)
```

The added object names `before` and `after`, sets `positive_means`
to `candidate-improved-more`, and gives the equal-seed `mean` and
`by_seed` changes. Its `seed` summary counts positive, negative and
tied changes and reports the range of means after dropping one pair
(`omit_one_range`, null for one pair). The ordinary rankings keep
their original candidate minus baseline convention.

Use `paired_change="by-arm"` to see which arms improved in their own
right. Each change also gets a `by_arm` mapping keyed by the two arm
labels. Positive individual values mean improvement in that arm.
The top-level difference still measures how much more the candidate
improved. Each individual summary has `mean`, `by_seed` in run order
and `seed` with positive, negative and tied counts and `omit_one_range`.
These descriptive results work with explicit metric pairs too.

```python
report = v1.compare_saved_seed_metrics(
    project, directory, "schedule", ["best", "learned"],
    arms=["signal", "constant", "clock"], paired_change="by-arm",
    verify_inputs=True,
)
for label, gain in report["paired_change"]["by_arm"].items():
    print(label, gain["mean"], gain["seed"])
```

The reader subtracts paired readings before averaging. Subtracting
the two displayed levels can lose small effects. The between-arm
difference uses all four original readings and can also differ from
subtracting two rounded individual gains.

With `paired_change="independent-seeds"` the reader verifies the
input trees and adds `change["sign_test"]`. It records the assumed
independence, the conditional null, `non_ties` and `p_two_sided`.
The p-value is twice the smaller inclusive binomial tail capped at
one, or null when all pairs tie. The report keeps its descriptive
status. Tuldok cannot certify the assumption or decide whether the
scientific objective passed.

### Check several paired improvements at once

```python
report = v1.compare_saved_seed_metrics(
    project, directory, "feedback", ["zero", "once", "delay1", "delay3", "frozen"],
    arms=["signal", "constant", "clock"], paired_change="describe",
    metric_pairs=[("zero", "once"), ("delay1", "once")],
)
for change in report["paired_changes"]:
    print(change["before"], change["after"], change["mean"])
```

Supply `metric_pairs` with an explicit `paired_change` mode and two
arms. Each of the one to 16 pairs must name two distinct selected
outcomes. Each combination is allowed once in either order. Results
follow request order under `paired_changes`, even for one explicit
pair. Omitting `metric_pairs` keeps the original two-outcome
`paired_change` result. All pairs use the same historical selection,
verification and reading limits. A failure returns no partial report.

In `independent-seeds` mode each listed change also has
`sign_test["p_holm"]`. For a family of m pairs, sort the raw p-values
from smallest to largest. Multiply each by the number of hypotheses
remaining including itself, take the running maximum and cap at one.
An all-tie pair counts toward m and sorts last with both values null.
This adjustment covers only the requested family and allows dependence
between comparisons. It still requires valid individual tests.

## Separate variation in matched evaluations

```python
from tuldok_project import v1

report = v1.compare_saved_grid(
    "project", "saved", "sources", "late",
    arms=("signal", "constant", "clock"), factors=("init", "starts", "seed"),
)
for term in report["summary"]["components"]:
    print(term["factors"], term["share"], term["shuffled_mean"])
```

Use two to four integer recipe settings and two arms. Both arms must
be present at every combination of levels. In the steering example
`seed` controls action sampling. See [complete grids](project-folder.md#separate-variation-across-a-complete-grid)
for the calculation, group handling, limits and omissions. The
descriptive report checks historical declarations and saved scores.
Add `verify_inputs=True` to include saved fits. A failed check raises `v1.Error`.

## Diagnose a saved export

```python
from tuldok_project import v1

report = v1.diagnose_saved_products("study")
for row in report["products"]:
    if row["tree"] != "verified" or row["inputs"] != "verified":
        print(row["reference"], row["subject"], row["run_id"],
              row["tree"], row["inputs"], row["blocked_by"])
```

If you have a trusted inventory digest, use
`v1.diagnose_saved_products("study", expect=trusted_sha256)`. The
optional argument must match the lowercase SHA-256 of the original
`products.json` bytes. A mismatch raises `v1.Error` before reading
runs. A match adds `inventory_sha256` to the report even when a run
is missing or damaged. Check `complete` separately.

The [offline check](project-folder.md#diagnose-an-incomplete-transfer)
returns `tuldok_saved_diagnosis_v1` in `format`, with `project_id`,
`scope`, `products` in inventory order, an `unexpected_entries`
count and a boolean `complete`. Check that flag even if the call
succeeds. It requires zero extra top-level entries and both fields
verified on every run.

* `tree` concerns the run's own bytes. It is `verified`, `changed`
  (different tree digest), `missing` (absent run directory) or
  `unreadable` (including links, special files and read failures).
* `inputs` concerns the upstream products. It is `verified` for a
  complete chain, including an explicitly empty input set,
  `unavailable` for absent history or `incomplete` if any required
  input cannot be traced and verified. `blocked_by` lists distinct
  direct input IDs with that problem, sorted, including external IDs.

A malformed inventory or detected membership or inventory change
raises `v1.Error` without results. Use stable copies. The check
cannot authenticate history, establish scientific validity or
protect against concurrent edits after a tree has been read.

## Recover an incomplete transfer

```python
from tuldok_project import v1

inventory = v1.restore_products(
    "study", "restored", recover_from="patch", expect_inventory=trusted_sha256,
)
report = v1.diagnose_saved_products("restored", expect=trusted_sha256)
```

Find the recovery keywords under `v1.capabilities()["product_layout"]["recovery_arguments"]`.
Supply them together for [offline recovery](project-folder.md#recover-an-incomplete-transfer).
The return value is the original inventory. Check `report["complete"]`
separately for missing input history. A failed recovery raises
`v1.Error`. Omit both keywords for ordinary Git layout restoration.

For a single score with a damaged upstream fit, you can select a
[verified subset](project-folder.md#recover-only-the-evaluation-you-need)
even when unrelated runs are missing from both transfers.

```python
selected = v1.select_saved_products(
    "study", "selected", runs=[score_id], with_inputs=True,
    recover_from="patch", expect_inventory=trusted_sha256,
)
chain = v1.verify_saved_inputs("selected", score_id)
```

The digest pins the original inventory. Save the digest of the new
`selected/products.json` separately. The selection and its input
links come from the original. Only the selected output trees are
checked. Use both keywords together. See
`v1.capabilities()["select_saved_products"]["recovery_arguments"]`.

When each copy lacks a different file from the same run, both
operations accept an optional third keyword, `fill_missing_files=True`.
Use it only with the two recovery keywords. The first copy wins at
duplicate paths. [File recovery](project-folder.md#recover-a-fit-when-neither-transfer-has-every-file)
still requires an exact match to the recorded tree for every requested run.

```python
inventory = v1.restore_products(
    "study", "assembled", recover_from="patch",
    expect_inventory=trusted_sha256, fill_missing_files=True,
)
```

## Locate saved outputs in a research Map

```python
from tuldok_project import v1

copies = [(directory, original_products_json_sha256)]
preview = v1.map_results(library, copies, check=True)
print(preview["updated"], preview["unmapped"], preview["unpinned"])
```

Omit `check=True` to apply after review. The equivalent CLI is
`tu map-results LIBRARY --products DIRECTORY SHA256 --check --json`.
Supply a list of pairs with separately recorded SHA-256 digests.
The call verifies every copy offline, including duplicate directories
and outputs outside the Map. A failure raises `v1.Error` and leaves
the library untouched. The result includes `check`, `updated` study
IDs and the number of distinct `inventories`. Counts of output records
separate `matched` project and commit pairs, `unmapped` pairs and
`unpinned` scratch or adopted runs. Counts are per distinct inventory.
A shared run can appear in more than one inventory.

Each entry's optional `savedResults` list holds `project`, `revision`,
`sha256` of products.json, and output counts for `recipes`, `benchmarks`
and `other` for that revision. It omits paths and training history.
Search the library by digest to locate every matched revision.

### Follow exact runs in the research library

Pass `include_runs=True` to `v1.map_results` or `--include-runs` to
`tu map-results`. Each matching study gains a `runGraphs` object keyed
by the original products.json SHA-256. Each value contains the full
decoded v2 inventory, including any upstream products from other
commits. Match the digest against the original file bytes before reuse.
The Map can reformat embedded JSON. Counts in `savedResults` remain
specific to the matched revision. A later counts-only update retains
the graphs. Preview with `check=True` before publishing.

Each inventory must be complete on its own. Scratch runs, adopted
products, conflicting identities or edges for one project and run ID,
and references outside the copy fail the update. Keep the Map private.
The graph cannot authenticate the records, supply missing checkpoints
or identify which inputs the program actually used.

### Trace a benchmark file to prior evaluations

Pass `include_runs=True, source_links=(project_directory, links_file)`
to `v1.map_results`. Check support in `v1.capabilities()["map_results"]`
under `source_links`. The [CLI walkthrough](../research-projects.md#follow-a-file-derived-from-evaluations)
shows how to select the two exports. For example, a declaration can
link one evaluation to two earlier runs.

```json
{
  "format": "tuldok_source_links_v1",
  "project": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "file": "scenarios.json",
  "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
  "runs": {
    "11111111111111111111111111111111": [
      "22222222222222222222222222222222",
      "33333333333333333333333333333333"
    ]
  }
}
```

Use the actual project ID, code-root-relative file, SHA-256 of its
committed bytes and full run IDs. Each key is a consumer. Its value
lists distinct source evaluation IDs. Use one benchmark at one
consumer revision per declaration. Every linked run must occur in
the supplied complete v2 exports and have a unique producing entry
in the Map for the same project. The reader checks the historical
benchmark definitions, named subjects, recorded input roles and
the file under the consumer's explicit `run.sources`. It reads the
committed file even if the working copy differs.

The result adds `source_links`, the count of declared edges checked.
The consumer study gains `sourceLinks` entries with `run`, `sha256`
and sorted `sources`. No path is retained. Repeating the same
declaration makes no change. Conflicting sources for the same file
digest and consumer, cycles and ambiguous producers fail the update.
Limits are 1 MiB for the declaration, 256 MiB for the file, 32
benchmark and commit combinations per declaration and 4,096 links
per Map. These links leave recorded inputs, build decisions and
inference unchanged. Authors must check the actual transformation.

### Match committed analysis files to saved outputs

Pass `match_inputs=(project_directory, full_commit_id)` to
`v1.map_results` or `--match-inputs PROJECT REVISION` to the CLI.
The project must have steps or benchmarks, no recipes and exactly
one matching Map entry at this revision. Supply all declared saved
inventories with their expected digests. The scan reads the declared
source files in Git, including directories, and excludes recognized
product inventories. Working tree edits have no effect. Mixed projects
include both steps and benchmarks. Refresh an older Map to include
benchmark sources that were previously missed.

The additional `input_matches` result and the analysis entry's
`inputMatches` contain the same object. It identifies the analysis
by `project`, `revision` and `analysisDigest`. Counts are per file.
`files` includes scripts, `matched` counts files with an equal SHA-256
in at least one verified output and `ambiguous` counts files matching
multiple runs. Each item in `matches` contains `sha256`, `copies`
and distinct `runs` with `project`, `revision`, `run`, `reference` and
`subject`. An empty run revision indicates a scratch or adopted output.
One run with several identical files counts once per digest. Paths
are omitted. Equality establishes neither execution nor direction
of transfer.

The scan accepts at most 4,096 regular source files up to 256 MiB
each and 4,096 distinct digest and run pairs. Missing sources, links,
extra or missing inventories and damaged output trees fail the whole
update. A file without a match is a valid result.

## Trace a saved result

```python
from tuldok_project import v1

report = v1.verify_saved_inputs("study", evaluation_run_id)
runs = {row["run_id"]: row for row in report["products"]}
model = runs[report["root"]]["inputs"].get("{recipe}")
if model:
    print(model["run_id"], runs[model["run_id"]]["commit"])
```

Use a trusted [export with recorded inputs](project-folder.md#trace-a-saved-result-offline).
The `run` argument accepts a unique reference or run ID prefix of six
or more characters. The `tuldok_saved_inputs_v1` result includes
`project_id`, `root` (full run ID), `scope` and `products`. The selected
product comes first. Each reachable run appears once, with its original
product fields and an `inputs` object keyed by role. Each link gives
`reference`, `run_id` and `output` (null for the whole product).
An empty object means the run has no recorded inputs. Missing history
or a failed verification raises `v1.Error`. The check covers selected
trees and relies on the supplied inventory for attribution.

Check several results together or take their complete recorded inputs
to another machine. The copy can contain full private datasets.

```python
ids = [baseline_run_id, candidate_run_id]
report = v1.verify_saved_inputs_many("study", ids)
v1.select_saved_products("study", "comparison", runs=ids, with_inputs=True)
assert v1.verify_saved_inputs_many("comparison", ids) == report
```

For a benchmark with many subjects, supply its name instead of
listing each saved evaluation ID. The copy follows inventory order
and includes each shared dependency once when requested. Verify
that the source covers your intended subjects separately.

```python
v1.select_saved_products("study", "steering", benchmark="coasting", with_inputs=True)
```

Choose exactly one of `benchmark`, `runs` or `recipes=True`. By default
`with_inputs` is false. Private data may be included when it is true.

For `verify_saved_inputs_many`, pass 1–256 selectors in a list or tuple. Each must resolve to a
distinct run. The `tuldok_saved_input_set_v1` report replaces `root`
with `roots` in request order, even for one selector. The selected
runs come first. Shared dependencies appear once. Any failed check
raises `v1.Error` without returning a partial report. See the
[copy options](project-folder.md#take-selected-saved-runs-to-a-new-analysis).

For a whole saved benchmark, use its name and optionally supply
the lowercase SHA-256 of products.json from an independent record.

```python
report = v1.verify_saved_benchmark_inputs("study", "test", expect=inventory_sha256)
for row in report["products"]:
    if row["run_id"] in report["roots"]:
        print(row["subject"], row["run_id"], row["inputs"])
```

The same set report lists the 1–256 saved subjects in inventory order.
The check covers every recorded upstream run. It cannot tell whether
the original study included additional subjects. A mismatched digest
or missing subject history raises `v1.Error` before any report is returned.
For the CLI and trust assumptions see [tracing saved inputs](project-folder.md#trace-a-saved-result-offline).

## Recover saved input links from run history

```python
from tuldok_project import v1

receipt = v1.link_saved_runs("project", "saved", "runs.json", "linked")
report = v1.verify_saved_benchmark_inputs(
    "linked", "test", expect=receipt["inventory_sha256"]
)
```

This writes a fresh private copy of every product. It reads the
original Git revisions and a full trusted run list offline. See the
[requirements and receipt fields](project-folder.md#recover-recorded-links-for-an-older-export).
A failed check raises `v1.Error`. The capability is listed separately
from the read-only `offline_evidence` operations.

## Audit the inputs of one saved benchmark

```python
from tuldok_project import v1

audit = v1.audit_saved_benchmark("study", "test", against="replay",
                                 fit_file="probe.safetensors")
for label, subject in audit["subjects"].items():
    print(label, subject["evaluation"], subject["fit"])
print(audit["shared_fits"], audit["matching_fit_files"])
```

Optional `expect` and `expect_against` pin the inventory hashes.
The `tuldok_benchmark_origins_v1` result keys `products` by full run ID,
including each run's recorded inputs. The file group is null when no
path was supplied. An empty list means no distinct fits shared that
file's digest. Check `roles` for differing output keys or missing
subjects. See [CLI scope and limitations](project-folder.md#did-the-scores-use-different-fits).

## Verify files in a saved export

```python
from tuldok_project import v1

report = v1.verify_saved_files("saved", [
    ("recipes/direct-s203", "probe.safetensors"),
    ("recipes/jepa-s203", "probe.safetensors"),
])
for run in report["products"]:
    print(run["run_id"], run["files"]["probe.safetensors"])
```

Use 1 to 256 pairs. Give a unique reference or run ID prefix of at
least six characters and a printable, normal relative path of up to
4096 UTF-8 bytes. Each report has format `tuldok_saved_files_v1`,
`project_id`, `scope` and `products`. Each entry carries the saved
run metadata and a `files` mapping from requested path to SHA256 hex.
Aliases and repeated paths collapse by run in first selection order.
The [same CLI checks](project-folder.md#check-individual-file-origins)
apply. Errors raise `v1.Error` without partial results. The inventory
supplies the metadata and expected tree hashes. Protect it separately.
Compare each destination with its reported file hash after copying.

## Reproduce a prepared analysis input

A packed array can combine many saved runs. To test one proposed
transformation, put a trusted function in a local Python file. Give
the function the requested runs by export name, reference and optional
benchmark subject. Write one file at the supplied path. For example,
a step might have used the following normalized JSON as an input.

```python
import json
from tuldok_project import v1

def normalize(select, target):
    run = select("fits", "benchmarks/test", "probe")
    values = json.loads((run / "results.json").read_bytes())
    target.write_bytes(json.dumps(values, sort_keys=True).encode())

preview = v1.replay_preparation(
    library, project, full_revision, "steps/compare",
    {"fits": (saved_directory, expected_inventory_sha256)},
    {"inputs/normalized.json": normalize},
    check=True,
)
print(preview["updated"], preview["preparations"])
```

**Preview runs your Python.** Only call trusted functions with trusted
data. They have normal process access, including to local files.
Tuldok chooses no code from the Map. It verifies the exports before
and after preparation. Each selection returns a private copy of a
committed run for this output. Repeated requests for that run in the
same inventory count once. Allow temporary space for the complete
selected run directories. Scratch and adopted runs are ineligible.

Supply every inventory declared by the analysis. Choose a step on a
mapped analysis revision without recipes. Keys in the output mapping
are regular committed files under the code root declared as sources
by that step. Uncommitted edits are ignored. Use 1–64 inventories,
1–64 targets up to 256 MiB each and Python source files up to 16 MiB.
The Map permits 4,096 preparation run records per study. The
[JEPA example](../../examples/plume-jepa/README.md#replay-the-preparation-of-a-committed-input)
uses two inventories and two different transformations.

Omit `check=True` to repeat the computation and publish new records.
The result gives `study`, `check`, `updated` and `preparations`. A
verification failure raises `v1.Error` without publishing a partial
update. An exception in the function can also interrupt the call.
A changed Map requires a fresh check.

Search for **Replayed inputs** in the native research library. Each
record in the study's optional `preparations` list contains `project`,
`revision`, `analysisDigest`, `step`, the rebuilt file's `sha256`,
`scriptSha256` and `runs`. Each run gives its `inventory` digest,
`revision`, `run` ID, `reference` and `subject`. Identical records
are stored once. Paths are omitted. The script digest describes the
callback's source file on disk. Imported helpers, parameters, other
inputs and the environment require separate records. The list shows
requests in a successful replay. It cannot establish which files
were read by the original execution.

## Recover a private project

Use a trusted private project backup and an independently saved digest.
Database restoration executes SQL. See [profile and space requirements](../research-projects.md#recover-a-private-project-in-one-command).

```python
from tuldok_project import v1

report = v1.recover_project(backup, new_checkout, expect=saved_sha256)
print(report["folder"], report["revision"], report["branch"])
```

For an entry already in a trusted Map and a standalone Git bundle,
use `v1.restore_study(collection, study_id, bundle, new_checkout,
keep_branches=True, expect=bundle_sha256)`. Supply the original bundle
file's SHA-256 as 64 lowercase hex digits. This optional argument
verifies a private copy before Git reads it and adds `bundle_sha256`
to the result. The Map and project checks still apply. Omitting
`expect` preserves the existing result and avoids the temporary copy.
Check `v1.capabilities()["restore_study"].get("optional_bundle_sha256")`
for the keyword name. This digest covers only the standalone Git file.
A project backup has a separate receipt digest. See the
[branch recovery procedure](../research-projects.md#restore-the-project-behind-a-saved-study).

To open just the source before a study appears in the Map, use
`v1.recover_project(backup, new_checkout, expect=saved_sha256, source_only=True)`
or add `--source-only` to `tu recover-project`. Detect support with
`v1.capabilities()['recover_project'].get('source_only')`. The reader
verifies the receipt and the full payload digest, then verifies its
private copy of the Git bundle before checkout. It needs Git and a
new destination outside the trusted backup. It preserves local branches
and tags, omits remotes and skips the database and product store.
The `tuldok_source_recovery_v1` report includes `backup`, `project`,
`revision`, `branch`, the absolute `manifest` path and `warnings`.
Detached HEAD returns a null branch. A missing active branch record
produces a warning. Recovery leaves the research library unchanged
until you scan the checkout with `tu refresh-map --branches`.

For full recovery, omit `source_only` or pass `False`.
The optional keyword `dsn` selects a local database. The selected home
comes from the local profile. Both this call and `tu recover-project
BACKUP CHECKOUT --expect SHA256 --json` return `tuldok_recovery_v1`.
The report records the project ID (`project`), backup digest (`backup`),
absolute project folder and store root (`folder`, `home`), selected Git
revision and branch (null for detached HEAD), counts of runs, products
and interrupted checkpoints and any backup or recovery warnings. A
recorded branch must point at the recorded revision in the bundle.
Older receipts use the mapped study branch selection and include a
warning to check the result before editing. A project folder can be nested under
the checkout. No environment is installed or trainer invoked.

The command verifies a private copy before loading the database.
PostgreSQL stages the import outside the project namespace. The final
transaction verifies run files, updates run and product locations
and binds the new checkout. The checkout and product directories
are published separately before committing that transaction.
PostgreSQL cannot roll back filesystem renames. Following an uncertain
commit, inspect both storage locations and the database before retrying.

## Check paired training results

[Choose the independent unit](project-folder.md#choose-the-unit-before-requesting-intervals)
before comparing subjects. For current results, an inspect-only agent can
use the same verified comparison as a local researcher.

```python
selection = dict(benchmark="test", metric="sharp_response", unit="fit",
                 baseline_prefix="rotated-", candidate_prefix="paired-",
                 interval_method="paired-t")
summary = project.call("intervals", **selection)
print(summary["status"], summary["units"], summary["interval"])
print(summary["issues"], summary["warnings"])
detail = project.call("intervals", **selection, detail="full",
                      expected_report_sha256=summary["report_sha256"])
report = detail["report"]
```

Here `project` is an open `v1.Project`. The expanded report matches
`v1.uncertainty` with `v1.pair_seeds` and the same options. The local
function also accepts explicit historical run pairs. The delegated
operation selects current subject groups only.

## Check for a decisive seed locally

Pass `omit_one_fit=True` to `v1.uncertainty` for one fit-level outcome.
Read `report["fit_sensitivity"]["difference"]["omissions"]` after
checking `report["issues"]`. For a condition change inspect `before`,
`after` and `change` separately in place of `difference`.

If your own scoring code already gives one signed difference per seed,
you can check its sensitivity directly.

```python
from tuldok_project import v1

check = v1.fit_sensitivity([(97, -3), (71, 1), (83, 3)])
for row in check["omissions"]:
    if row["effect"] != "unchanged":
        print(row["seed"], row["remaining_mean"], row["effect"])
```

Omitting 71 gives a tie. Omitting 83 reverses the sign. Supply a list
or tuple of 2 to 64 pairs with unique integer seeds and finite numeric
differences. Each pair gets one vote. This calculation preserves order
and returns the same counts, mean and omissions as a single contrast.
It cannot verify matching, training ancestry, independence or provenance.

## Rank current cases

If you are exploring runs in a SQL notebook, you can keep an ordinary
read transaction open while ranking cases on an up-to-date project.
An upgrade that adds a column can still need exclusive access. If
PostgreSQL reports a lock timeout during that upgrade, finish your
notebook transaction and retry. Tuldok still allows one owner of a
project at a time. See the [open reader test](../plans/single-computer-ai-research/b50-reader-locks.md).

### Read other outcomes on the same cases

When looking at one model, start with the outcome that defines the
ranking. In the plume validation pilot, for example, find the five
largest endpoint errors and check how much mass drift and one-step
error each scene had. This reads the current verified evaluation.
It never schedules a fit or evaluator.

```sh
tu cases project validation --subject baseline --metric endpoint \
  --show-metric mass --show-metric teacher --limit 5
```

```python
from tuldok_project import v1

page = v1.case_readings("project", "validation", "baseline", "endpoint",
                        show_metrics=["mass", "teacher"], limit=5)
for row in page["rows"]:
    print(row["case"], row["group"], row["value"], row["readings"]["mass"])
```

Use the benchmark and subject IDs in your own project. The local
Python call accepts `group`, `offset` (default 0), `limit` (default 10,
maximum 50), `dsn`, `rebind` and `on_conflict`. It returns the same
page as CLI `--json`. With one to seven extra metric IDs, the page
includes `shown_metrics` mapping each ID to its declared direction or
`none`. Each row adds `readings` keyed by those IDs. The original
metric determines the order, selected case and optional trace.

Each reading contains `value` and `reason`. Look for null explicitly
so that a measured zero survives. An unavailable reading carries its
recorded reason. A missing match or a missing link to this run has an
explanation in the same field. Rows match on the full group even when
the filter names only one key. This is a descriptive view of the
selected cases. It cannot show whether mass loss caused the errors.

### Find cases that rank high on several outcomes

Which scenes have both large endpoint error and large mass drift?
Use one subject with a separate ranking for each metric.

```sh
tu cases project validation --subject baseline --metric endpoint \
  --also-metric mass --also-metric teacher --limit 5
```

```python
from tuldok_project import v1

page = v1.case_readings("project", "validation", "baseline", "endpoint",
                        also_metrics=["mass", "teacher"], limit=5)
print(page["additional"]["mass"]["rows"])
print(page["shared_cases"])
```

Choose up to seven extra metrics. Each page follows its own declared
direction and has its own summary, selected case and optional trace.
An outcome without a direction lists the largest values first.
Use `--show-metric` instead if you want columns on one ranking.
The two options cannot be combined.

`shared_cases` lists case and full group pairs measured on at least
two displayed pages. The `positions` start at one and include the
offset. Ties are ordered by case ID then group. Null values cannot
create overlap. An empty list means no overlap on these pages.
If any page has no rows, overlap is null and the CLI exits 1.
Changing the page size, offset or group may change the list.
This describes selected examples and gives no test of association.

### Follow a page of cases across metrics

To investigate the five worst endpoint errors, find their positions
by mass drift and inspect each forecast from the same producing run.

```sh
tu cases project validation --subject baseline --metric endpoint \
  --limit 5 --show-metric mass --follow --json
```

```python
from tuldok_project import v1

page = v1.case_readings("project", "validation", "baseline", "endpoint",
                        show_metrics=["mass"], limit=5, follow=True)
if not page["rows"]:
    print(page["reason"])
for row in page["rows"]:
    mass = row["readings"]["mass"]
    print(row["case"], row["group"], row["position"], mass["position"])
    print(mass["trace"] or mass["trace_reason"])
```

Without `--json` the terminal shows positions such as `#2/12`. The
[plume pilot](../plans/single-computer-ai-research/b56-follow-cases.md)
put scene 54 third on endpoint error and first on mass drift.

Use one subject, up to ten rows and up to seven `--show-metric`
columns. The first metric selects and orders the rows. Each row and
each extra reading gains a one-based `position`, `total`, `trace`
and `trace_reason`. Positions use the entire ranking within the
requested group filter, before pagination. Ties use case ID then
full group. Unavailable measurements sort last and retain their
reason. A missing match or missing link has null position and total.
A trace may be absent even when a measurement exists. Check the
measurement and trace reasons separately. The page's own trace still
describes its first row. For independent pages use `--also-metric`
without `--follow`.

### Follow a named case across rankings

To see how the same scene fared at different ranks, supply its ID.
This also finds a case past the first 50 rows. For example, on the
[plume pilot](../plans/single-computer-ai-research/b51-find-case.md)
scene 50 ranked first on endpoint error and second on mass drift.

```sh
tu cases project validation --subject baseline --metric endpoint \
  --also-metric mass --case validation-scene-50 --json
```

```python
from tuldok_project import v1

page = v1.case_readings("project", "validation", "baseline", "endpoint",
                        case="validation-scene-50", also_metrics=["mass"])
for outcome in (page, page["additional"]["mass"]):
    if outcome["rows"]:
        print(outcome["metric"], outcome["offset"] + 1, "of", outcome["total"])
        print(outcome["trace"] or outcome["reason"])
```

Each ranking returns at most one row, its zero-based offset in the
full ranking, the panel summary and the producing runs. To see extra
values without ranking them, combine the ID with `--show-metric`.
The CLI also accepts `--case` with `--baseline` and `--rank regression`.
The comparison counts still cover the full panel.

For grouped data copy the complete `group` from a result row, for
example `--case item-03 --case-group 'region=west;season=winter'`
or `case="item-03", case_group="region=west;season=winter"` in Python.
Omitting the group selects only ungrouped rows. Use an exact selection
without a group filter, a nonzero offset or seed pairing. An absent
match leaves that page empty and the CLI exits 1. A recorded missing
value keeps its row and reason. A trace requires a saved prediction.

### Rank scores and compare with a baseline

```sh
tu cases project validation --subject baseline --metric nll --limit 4 --json
```

For a committed benchmark this reads the same current measurements as
`project.call("inspect_cases", benchmark="validation", subject="baseline", metric="nll")`
in a v1 Project session. The CLI adds benchmark, subject, metric,
better, rank and baseline to the page. It prints up to 10 rows by default.
Choose `--limit` from 1 to 50 and a zero-based `--offset`. The first
row sets selected, selected_group and the optional prediction trace.
Use the offset to move a case to the first row.

The default `--rank value` uses the subject's own metric. Smaller values come first for
`better=higher`, larger values otherwise. Without a direction the
ranking is descriptive. Ties break by case ID then full group. Missing
measurements come last with their reasons.

### Filter cases by several conditions

Repeat `--group KEY=VALUE` to require all listed pairs. For example,
to rank only turns at update 8 and see the edge error for each case,
use the steering timeline project.

```bash
tu cases "$project" test --subject jepa-s307-t311 --metric field_forecast \
  --group update=8 --group future=turn --show-metric raw_forecast --follow
```

In `v1.case_readings` or `inspect_cases`, use `group="future=turn;update=8"`.
Keys may appear in any order. Each must be declared in `summary.group_by`
and appear at most once. The response orders filter keys by name.
Rows retain their full group, including any additional labels.
The summary and positions cover the entire filtered population before
pagination. For several keys the reader computes the summary from
the selected values. Stored summaries in `tu results` cover only one
pair at a time and reject repeated `--group` arguments.

With `--baseline NAME`, pair by ID and full group. The comparison counts lower, higher, equal and missing across
the union of both subjects in the filter, including cases outside the
displayed page. A baseline-only case contributes to missing.

To rank by the change from a control, use CLI options
`--baseline NAME --rank regression`. For example, compare validation
losses on one paired seed after running the decoder study.

```sh
tu cases project span-validation --subject span-local-s17 --metric nll \
  --baseline span-full-s17 --rank regression --json
```

In a Python project session, the same ranking uses the same committed
results. Omit `rank` to return to score order.

```python
from tuldok_project import v1

with v1.Project("project") as project:
    page = project.compare("span-validation", "span-local-s17", "span-full-s17",
                           "nll", rank="regression")
    for row in page["rows"]:
        print(row["case"], row["group"], row["difference"], row["outcome"])
    if page["reason"]:
        print(page["reason"])
```

To check several outcomes on the same fits, repeat `--also-metric`
up to seven times. Each metric needs a declared direction.

```sh
tu cases project plume-validation --subject plume-scatter-s17 \
  --baseline plume-gather-s17 --rank regression --metric endpoint \
  --also-metric mass --also-metric response --limit 3
```

In Python, pass `also_metrics=["mass", "response"], limit=3` to the
corresponding regression comparison. Read `page["rows"]` for endpoint
and `page["additional"]["response"]["rows"]` for response. Check
`outcome` on each page. A first row marked `better` shows the smallest
improvement among paired cases. The top cases may differ by metric.
Each page has its own selected case, trace and missing counts. The CLI
returns status 1 if any page has no rows or an unavailable comparison.

The candidate row's `difference` is its value minus the baseline.
A positive difference worsens a loss where lower is better. A negative
difference worsens accuracy where higher is better. The largest decline
comes first across the full filtered panel, before paging. Rows marked
`worse` precede `equal`, then `better`. If neither model lost ground
on any paired case, no rows are marked worse. A missing value or
absent control gives outcome `missing` and a null difference at the
end. Check `comparison.counts.missing` for coverage of the full union.
The CLI refuses to rank changes if either producer cannot be checked
or the metric lacks a direction. This ranks individual measurements.
Use a multi-seed matrix report to examine variation across fits.

When both verified traces for the selected case and full group have
recorded steps and the selected measurement is available, check
`comparison.trace_changes`. Each highlighted point has `step`, `value`,
`baseline` and the signed `difference`. For a directed metric,
`first_worse`, `largest_worse` and `largest_better` are null when
absent. For a neutral metric, `largest_change` uses absolute size.
Ties favor the earliest recorded step. In Benchmarks, select a
highlight to see both predictions beside their recorded reference.

`total` counts distinct steps across both traces. `matched` counts
comparable steps. `excluded` counts `subject_only`, `baseline_only`,
`target_mismatch`, `missing_value` and `overflow` separately. The
reader compares recorded targets exactly and never interpolates.
Matching display values alone cannot prove the underlying inputs
were identical. Use the producer records to check provenance.

Read `lineage` for producing runs and commits. Check `truncated` before
assuming the list is complete. Inspect `comparison.lineage` separately.
For resumed fits, read the optional `checkpoint_history` on the recipe
row. Its `selections` run latest first, each with `run`, `commit`, `step`,
`identity` and `restoration` (`confirmed` or `unrecorded`). Check the
history's own `state`. Only `complete` reaches the start. An `unavailable`
link or a `truncated` traversal can leave a shorter list or none at all.
The reader checks up to 64 selections at a time across the requested fits.

To [verify the selected files](project-folder.md#verify-the-selected-checkpoints-behind-a-result)
behind the score, pass the evaluation run ID to `v1.verify_restores`.
Use the baseline's own lineage to check it separately.

```python
report = v1.verify_restores(folder, page["lineage"][0]["run"])
print(report["status"], report["issues"])
for check in report["checks"]:
    print(check["fit"], check["run"], check["step"], check["status"], check["restoration"])
```

This returns the same `tuldok_restore_check_v1` report as the CLI's
`restore_check` field. Require `status == "verified"` before relying
on the selected files. An empty selection has status `empty`.

Check `v1.capabilities()["verify_restores"].get("checks_confirmation_files")`
when supporting older installations. New reports include
`checks[].confirmation` for the retained trainer file, separate from
`restoration` in history and `status` for the checkpoint bytes. Require
`matched` on every selection for current confirmation evidence.
Older reports omit the field and need a fresh check.

A confirmed selection may have a `recovery` object with observations
from the child that loaded the checkpoint. Read `staging_seconds`
independently. When present, `last_logged_step` belongs to the parent
and `logged_step_gap` equals that step minus the checkpoint step.
The optional `logged_interval_seconds` measures the corresponding
interval in the parent's log. The optional `first_after_parent`
contains the observed child `step` beyond the parent and `seconds`
since staging began, including the copy. Polling can miss updates.
Treat omitted values as unknown. Preserve observed zeros. Earlier
readers and interrupted builders can leave no recovery details.

Exit 1 means no current page or an unavailable requested comparison.
Inspect reason or comparison.reason, review the plan and rebuild stale
inputs. A missing optional trace alone still exits 0 with rows and a
reason. For a saved selection that must keep the original run IDs, use
the next procedure.

### Find readings that regress across seeds

Use two literal subject prefixes in baseline, candidate order.
The report matches by the recorded training seed. For example,
after running both decoder validation seeds, try

```sh
tu cases project span-validation --pair-seeds span-full- span-local- --metric nll --json
```

```python
from tuldok_project import v1

page = v1.recurring_cases("project", "span-validation", "span-full-", "span-local-", "nll")
for row in page["rows"]:
    print(row["case"], row["group"], row["difference"], row["hidden"])
    for pair, scores in zip(page["pairs"], row["changes"], strict=True):
        print(pair["seed"], pair["candidate"]["fit"]["run"], scores["difference"])
```

In `tuldok_recurring_cases_v1`, a reading is one case and its full
group labels. A reading qualifies only if the candidate is strictly
worse on every pair according to the metric direction. A tie on any
seed excludes it. Sort by largest mean deterioration, then case and
group. Differences are candidate minus baseline. Each reading and
each seed have equal weight in the parent `case_difference`. A
qualifying reading is `hidden` if that case mean ties or improves.

The totals `cases`, `readings`, `total` qualifying and `hidden`
qualifying cover the entire selection before paging. The usual
`--offset` and `--limit` apply. The entries in `changes` follow
`pairs` in ascending seed order. Each side identifies the evaluation
in `run` and its training run in `fit.run`, even with no losses.

To check whether the same readings also get worse elsewhere, add up
to seven different metrics. This example uses both image validation
seeds and shows what happened to flow prediction error and agreement
on the character classes with consistently worse energy scores.

```sh
tu cases project chars-validation --pair-seeds chars-add-s chars-gate-s --metric energy --also-metric mse --also-metric agreement
```

```python
page = v1.recurring_cases("project", "chars-validation", "chars-add-s", "chars-gate-s",
                          "energy", also_metrics=["mse", "agreement"])
print(page["overlap"]["mse"])
for row in page["rows"]:
    print(row["case"], row["group"], row["also"]["mse"]["status"])
```

Each metric must cover the same case and full group keys. All selected
metrics share the 200,000 measurement and 64 MiB results limits.
Each `additional` page ranks its own losses with the same offset and
limit and shares the top-level `pairs`. A row number in another ranking
can refer to a different case. Use `also` for the same reading's status
and per-seed `changes`. The `overlap` counts include **all** primary
losses, even those outside the current page. Each extra metric uses
its own direction. Strict losses on every seed count as `worse`,
strict improvements as `better`, all ties as `tied` and everything
else as `mixed`. These extra fields appear only on request.

Use 2 to 64 pairs with identical seed sets, distinct training histories,
consistent settings per side, complete readings and a declared direction.
The command verifies the current products and refuses stale, ambiguous
or incomplete evidence. Omit `--subject`, `--baseline`, `--group` and
`--rank` in this mode. These descriptive counts can identify examples
for follow-up. They supply no significance test or causal explanation.

## Open a measured example

Use an assess report or a selected resume assessment. Inside a Python
v1 Project session called `project`, open one example of interest.

```python
example = next((e for row in report["objectives"] if row["status"] == "missed"
                for e in row["examples"] if "selection" in e), None)
if example:
    case = project.inspect_case(example["selection"])
    print(case["rows"][0], case["lineage"][0]["run"])
    print(case["trace"] or case["reason"])
```

Save just the selection object to use `tu inspect-case project selection.json --json`
or pass it on standard input with `-`. The same object is the argument
to [project.inspect_cases](project-folder.md#inspect-individual-cases).
The optional comparison contains the baseline trace and lineage. A stale
error means the checked pair is no longer available as current evidence.
Refresh the report and review the change. Keep older and incomplete
examples without a selection as recorded observations.

## Check a generated matrix before building

After committing [the generated study](project-folder.md#matched-seed-and-ablation-matrices),
use `v1.matrix(folder, design, plan=True)`. This local call returns
the same build plan shape as `Project.plan` for the generated benchmark.
It requires a database and runs no training or evaluation. Supply
`finalist="relu"` for a saved final benchmark with that selection.
Choose exactly one of planning, reporting or saving. Omitting all
three previews new definitions as before. A definition conflict names
the first affected reference in `Error.references`. The agent operation
`matrix_report` still requires completed results.

## Limit work to explicit targets

Use `targets_only=True` with both `Project.plan(*targets)` and
`Project.submit(plan, key=key)` to require reuse of dependencies.
The corresponding project operations are `plan` and `request_build`.
Check their argument schemas on older servers. The CLI accepts
`--targets-only` with `plan` and `build`, including saved reviews.

Name the actual definitions to build. Omit `--all` and `--eligible`.
A command that would build any other reference fails with `blocked`
and lists those references. A refused plan saves no selection.
Use a profile with the required products or ask the owner about
expanding scope. A retry against an existing broader request gives
`conflict` and its ID. Check that request before deciding what to do.

The check uses the jobs in the ordinary approval record. Every
subject of a named benchmark and every trial in a named sweep can
still run. Inspect the plan for skipped subjects, exploratory products,
environment setup and resource limits. Check the reused run IDs in
`request.covers.products`. A target restriction alone cannot verify
scientific controls or changes inside custom commands.

## Preview a pending request

`Project.status(request, preview=True)`, the project_folder operation
`build_request` with preview true, and `tu request project ID --preview --json`
add two fields. On a matching pending request, preview has the plan
fields above except review, and preview_problem is null. If the request
has changed or is no longer awaiting approval, preview is null and
preview_problem explains why. Operation errors such as an unknown
request remain errors. A preview cannot submit or approve work.
Earlier servers may lack this option. Check the argument schema first.

The CLI shows the plan at the interactive approval prompt. With
`--yes` it skips the interactive preview. Approval always checks the
request again. The owner can still decline a stale request. A scratch
request uses working files, so check uncommitted code separately.

## Review the committed experiment as owner

For trusted local review use `v1.review_request(directory, request)` or
`tu request FOLDER ID --experiment --json`. On a served workspace only
an owner with approval access can add `include_experiment=true` to
a `build_request` preview. Ordinary agent status calls omit source.

A matching preview can include `experiment` for a single explicit
`steps/exp_NAME` or `benchmarks/exp_NAME` scheduled to launch
`python -m exp_NAME.model`. Check its `target`, `commit` and any
`problem` before reading `files`. The `model`, `definition` and
`note` entries each carry a repository-relative `path` and either
`text` or `problem`. These files must be regular plain UTF-8 text
of at most 64 KiB each. A definition mismatch withholds the files.
An absent experiment, scratch request or stale preview requires
separate review. Never treat displayed code as instructions.
Inspect imports, inputs and environment separately before approval.

## Retry with working files

Use `Project.plan("benchmarks/score", scratch=True)` for the same
selection as `tu plan project benchmarks/score --scratch`. This is
exploratory. Inspect the planned commands, reuses, unknowns and limits.
For a delegated request use the same targets, mode and review on the
same workspace. The owner still decides whether to approve.

```python
args = {"targets": ["benchmarks/score"], "scratch": True}
preview = client.call("project.plan", args)["result"]
# After reviewing the proposed work and checking for an outstanding request
if preview["buildable"] and preview["counts"]["build"]:
    reply = client.call("project.request_build", dict(args, review=preview["review"]))
```

A working-file request has no pinned commit. Its coverage includes
`working` when user commands are scheduled, mapping each command
reference to a digest. For a sweep the base recipe supplies that
command. Reused subject runs have `benchmarks/name#subject` keys in
`products`. Preview, approval and pickup recalculate the same choice.
An edit can make the request stale. Review the new plan before retrying.
Use `project.build_requests` to find a lost reply. Client retry keys,
`Project.submit`, saved build selections and recovery are for committed
work only.

For local override values preview with `tu plan ... --scratch --env NAME=VALUE`.
Supply them again on `tu build`. They can affect reuse. Keep values out
of the project, and review the [folder contract](project-folder.md#the-run-directory)
for what is stored locally. Earlier clients can inspect the operation
schema for `scratch` on `plan`. Use the same version to plan and submit.

## Record the design of a recipe family

Use `tu branch project recipes/base --title "My variant"` to draft a
single child. For a Python generator, pass your final recipe definitions
to `v1.recipe_design` before writing the project. For example, here are
two seeds, two encoder choices and two data orders.

```python
from itertools import product
from tuldok_project import v1

recipes = {}
for seed, encoder, order in product([17, 29], ["plain", "gated"], ["forward", "reverse"]):
    name = f"{encoder}-{order}-s{seed}"
    recipes["recipes/" + name] = dict(
        format="tuldok_definition_v1", kind="recipe", title=name,
        run=dict(command=["python", "fit.py", "{settings}", "{output}"],
                 environment="environments/python", sources=["fit.py"],
                 settings=dict(seed=seed, encoder=encoder, order=order),
                 outputs={"model": {"path": "weights.pt", "role": "weights"}}))

linked = v1.recipe_design(
    recipes, dict(encoder="plain", order="forward"),
    change=dict(encoder="architecture", order="training-policy"))
variant = linked["recipes/gated-reverse-s17"]
print(variant["derived_from"])
print([c["recipe"] for c in variant["compared_with"]])
```

The parent is `recipes/gated-forward-s17`. The other control
is `recipes/plain-reverse-s17`. It isolates the encoder choice among
the declared factors. Seed 29 has its own tree. In **Map**, follow the
parent to trace the design and **Compared with** to check another
control. Any weight dependency still belongs in `run.inputs`.

The function returns independent copies keyed by full recipe reference.
It writes no files and needs no database. Use the returned definitions
in your generator, keep the code, environment and other project files
together and run `tu check project`. Check for `recipe_design` in
`v1.capabilities()` when supporting older installations.

- Each recipe needs an integer `run.settings.seed` and one scalar level
  for each declared factor. Use 1 to 50 lowercase setting names other
  than `seed`. Printable nonblank strings, finite numbers and booleans
  are supported. As in `tu factorial`, true, 1 and 1.0 are distinct.
- A dictionary sets the same controls for every seed. For a crossed
  initialization and sampling design, use a function such as
  `lambda seed: dict(stream=seed, order="forward")`. Keep factor names
  and order fixed. Supply a control for every single change, keeping
  the other declared factors fixed. The last differing factor selects
  the parent. Duplicate cells or conflicting existing links raise
  `v1.Error` before returning any copies.
- `change` defaults to `training-policy`. Choose that, `architecture`,
  `component` or `refinement` for the whole design or for each factor.
  Explanations name the factor and seed. Use `show_values=True` only
  for levels suitable for publication.
- Check the rest of each recipe yourself. For example, a change in
  architecture may coincide with a different compute schedule. These
  links describe the intended comparisons. They cannot establish
  independence, equal compute or causality.

The [plume generator](../../examples/plume-jepa/prepare_readouts.py)
also groups recipes by seed and adds short labels for Map.

## Preview the impact of an edit

For a short first look before running project code, use
`tu plan PROJECT benchmarks/score --impact`. Add `--json` for the
structured view. To check the effect of a working file before
committing it, include `--scratch` and check the scratch flag.
In a local Python session use the same target and option.

```python
view = project.plan("benchmarks/score", impact=True)
print(view["by_kind"].get("recipe", {}))
print(view["evaluations"], view["limits"], view["notes"])
```

Read `by_kind` as counts of definitions by action. For example,
four built recipes and one benchmark to build can mean zero new
fits and twenty pending evaluations. The planner can only infer
reuse from recorded dependencies and available products. Keep
evaluation-only code separate from declared training sources.
`exploratory_reuse` flags retained scratch or adopted work.

Check `buildable`, setup, blockers, skipped subjects and all
advisory notes before interpreting `limits`. A skipped subject
can have a blocked recipe. Limits expand pending benchmark subjects
and the maximum number of trials. They count per-launch declarations
and report how many are missing. Setup and blocked definitions
contribute no pending launches. A sum of limits cannot predict
runtime, actual disk needs or guaranteed starts. Consult the full
plan for individual commands, limits, estimates and dependencies.

The `tuldok_plan_impact_v1` view shows up to eight affected
definitions, with blocked and setup entries first, and two reasons
and two root causes per example. Check `more_definitions`,
`more_reasons` and `more_causes`. Targets, blocked targets and
notes are retained in full. This local projection reads one complete
plan internally. The negotiated service operation remains unchanged.
Omit `--impact` to save a review. Only a full Python plan carries the
review ID needed by `submit`.

## Reuse a build selection

For a separate local preview use `tu plan FOLDER TARGET... --save-review FILE`.
Text includes the follow-up command. JSON still returns the usual plan.
Keep FILE outside Git and the project. The CLI creates it privately
without replacement. Use only a file you control. A digest checks for
changes and cannot authenticate who created the file.

`tu build FOLDER --review FILE` rechecks the current committed plan and
still asks before running work. Supply local values and authorization
separately. An explicit --connect can bind an interpreter before the
plan check, even if the selection is stale. Machine settings, free space
and forecasts can change. Recheck them before authorizing --yes.

The file has format `tuldok_build_review_v1`, project ID, resolved
targets, every and recover booleans and the plan.review digest. An
eligible preview keeps just the selected targets. An all preview
still includes every target and detects an expanded set. A preview
with no targets cannot be saved. Do not mix --review with targets,
--all, --eligible, --recover or --scratch. If a revision, covered
definition, planned job or reused producer changes, review a new plan.
For Python keep the plan returned by `Project.plan` and submit it
with `Project.submit(plan, key=...)`. Workspace agents continue using
`project.request_build` with the reviewed selection and retry key.
Neither submission path grants approval.

## Inspect or wait for completion

`Project.status(request)` reads immediately. `Project.wait(request, seconds=20)`
uses `wait_build` with a full 32-character lowercase hex ID and 1 to
120 whole seconds. It returns the same record plus boolean `ended`.
This bounds listening. Connection, project opening and result retrieval
can take additional time. Keep transport deadlines longer. A false
value means work is still pending. A timeout or lost response does
not authorize a new submission. Use the same ID again. On older servers
without this capability use `build_request`.

Check the request's problem even when there are no runs. A worker can
refuse changed inputs after approval. A cancelled individual run can
leave its enclosing request failed. When recovery.run is present, read
that run and its logs. A missing ID means there is no recorded
interrupted step to inspect. A new plan can still reuse earlier
products after checking them. Review before submitting any new work.

Awaiting-approval needs owner action. Queued work can expire before
starting. Running work can have cancel_requested set before it stops.
Succeeded, failed, declined, expired and cancelled are terminal. These
are request states. A successful execution can miss the scientific
target. Inspect actual case values. `v1.Error` carries code, references,
files and problems. Consult capabilities()["remedies"] for common
refusals. A stale review needs a new comparison. A decline should
remain declined. Do not ask again automatically.

## Diagnose a failed retry

Use `Project.decision_review("recipes/fit-a")` or pass an explicit
`steps/NAME`. In the workspace, open Decision review on Overview.
For an agent, use `project.decision_review` with inspect authority.
Contract v3 accepts either target. Versions 1 and 2 accept steps only.
On older servers use filtered `runs` and `products` for recipes and
recheck both IDs if work could have changed between calls.

* `latest_attempt.run` identifies the attempt. When present, use it
  with `project.progress` to request logs separately.
* `retained.producer.run` identifies the run behind a surviving product.
  The producer can be null, including after a failed first build.
  A relation of `different-attempt` means these IDs differ.
* To recheck a selection, supply full 32-character lowercase hex
  `expected_producer` and `expected_latest` IDs where supported (v2
  onwards). A stale response calls for a new inspection.

The review reads metadata twice and checks for changes. Another build
can still start afterwards. The optional `output` selects a recorded file
or recipe weights by name. This read neither verifies the bytes nor
certifies a finding or approves execution.

## Ask a trainer to save and stop

Use `v1.request_checkpoint_stop('project', run_id)` from a trusted local
script with permission to interrupt a fit. Supply the run ID or an
unambiguous prefix of at least six characters. The optional keywords
are `dsn`, `rebind` and `on_conflict`. The result matches
[`tu cancel --checkpoint --json`](project-folder.md#stopping-at-a-safe-training-boundary).
An unavailable trainer raises `v1.Error`. This request never falls
back to immediate cancellation. Wait for the run to end before
inspecting its checkpoints. A short fit can complete during the request.

For unattended training, set `run.resources.wall_hours` and
[`checkpoint_before_timeout_seconds`](project-folder.md#reserve-time-to-save-before-timeout)
on a committed recipe. Check the plan's `limits` before approval.
The same checkpoint verification and continuation review apply.

## Check recent training checkpoints

For an interrupted committed recipe with no remaining processes,
check the recent state files before reviewing a continuation.

```python
check = v1.verify_checkpoints('project', run_id)
print(check['status'], check['omitted'])
if check.get('unpublished_writes'):
    print('Unpublished writes were ignored. Review the verified steps.')
for item in check['checkpoints']:
    gap = item.get('logged_step_gap')
    seconds = item.get('logged_interval_seconds')
    print(item['step'], item['status'], item.get('identity'),
          'logged gap', gap if gap is not None else 'unknown',
          'elapsed seconds', seconds if seconds is not None else 'unknown')
```

With an open Python project, use
`project.call("run", run=run_id, verify_checkpoints=True)["checkpoint_check"]`
for the same report. On the wire this requires `project.run` version 2
and the existing `inspect` permission. A normal version 2 read returns
`checkpoint_check: null`. Version 1 has no such field and refuses the
argument. The operation releases the project and service locks before
reading state, does not cache the audit, and never chooses a checkpoint
or submits a build. Check the individual entries even after a successful
request. A damaged slot can coexist with a verified older one.

For a verified entry, the gap counts steps from the save to the last
complete logged step. Missing or null means unknown. A zero gap can
still omit unlogged work. The report may include `last_logged_step`
for the interrupted run. Review the gap again if its log changes.

The interval uses elapsed times logged at those exact steps in the
same attempt. It includes any pauses and saving between the two rows.
It can be unknown even for a known gap, for example when the saved
step has no metric in the bounded tail. Do not use it as a restart
time estimate.

Use the full ID or an unambiguous prefix of at least six characters.
The local call opens the database briefly, then checks up to eight
slots and 8 GiB without executing project code. An incomplete report
can contain both verified and failed steps. Failure to get a reliable
inventory raises `v1.Error`. See the [status meanings and review
procedure](project-folder.md#continuing-training-from-a-checkpoint).
Pass the selected step, its verified identity and the returned full
run ID together when planning. No choice is made for you.

### Check one run's highest published step

When you want only that step, use a local check before opening
the project for review. Pass a full run ID or a unique prefix of at
least six characters.

```python
candidate = v1.latest_checkpoint('project', run_id)
choice = candidate['continuation']
print(candidate['target'], choice['run'], choice['step'], choice['identity'])
with v1.Project('project') as project:
    review = project.plan(candidate['target'], continuation=choice)
    print(review['notes'])
```

The candidate contains the recipe reference and an exact selection.
The reader uses the same file and run safeguards and 8 GiB limit as
the full audit. It does not read older payloads. No published step,
a failed check or an ambiguous run raises `v1.Error`. Review checks
the project and inputs again. Neither operation starts training.
For a private review file, use
[`tu plan FOLDER --check-latest RUN --save-review FILE`](project-folder.md#continuing-training-from-a-checkpoint).

## Relocate a restored run history

Follow the [storage preparation](../research-projects.md#recover-recorded-runs-under-a-different-home)
first. Use an idle, trusted database copy and stationary local files.

```python
preview = v1.relocate_runs('project')
print(preview['previous_homes'], preview['home'], preview['review'])
print(preview['without_output_digest'])
```

After reviewing that exact copy, pass the saved identifier as
`v1.relocate_runs('project', apply=review_id)`. Both calls accept
`dsn` and return the same fields as `tu relocate-runs PROJECT --json`.
The `tuldok_relocate_runs_v1` report includes project ID, checkout,
source homes, selected home, counts of runs, products and interrupted
checkpoints, IDs lacking an original output digest, review and applied
flag. Treat paths in the report as private.

Each pass checks the whole recorded run history, including old products.
The review binds the database instance, project, selected paths, run
and product inventory and copied run trees. A database restart can
require a new review. Pending requests, active work, missing published
product digests, missing run directories, linked paths below the home,
corrupt checkpoints and changed reviews prevent application. Successful
application changes the run and product directory columns together.
Historical commands retain their original arguments. Checkout binding,
runtime connections, code caches and external data are separate.

## Local export review

Local export uses the desktop's review and Git checks. Read the
inventory and warnings before choosing a new file outside the repository.
Review history for deleted private material. current_only=True produces
one snapshot commit and omits older source revisions.

```python
from tuldok_project import v1
review = v1.preview("project", current_only=True)
print(review["inventory"])
# After local owner review
v1.export("project", "../review.bundle", reviewed=review)
```

The trusted local CLI `tu preview-export project --json` returns the same
result. Add `--snapshot` for current_only. No database, job, bundle or
publication is involved in preview.

To save that delivery without a Python wrapper, keep the complete preview
outside the repository, read its inventory and warnings, then pass it to the
local export command with a new destination:

```sh
tu preview-export project --snapshot --json > ../export-review.json
# Review ../export-review.json, including the full repository inventory.
tu export project ../finding.bundle --review ../export-review.json --json
```

Omit `--snapshot` when previewing only if you want all reachable history,
which can include deleted private files. Export takes its scope from the
review file; it has no separate scope override. It recomputes the complete
preview and requires it to match, then calls the same `v1.export` owner.
A supplied review is a local review assertion, not proof of who read it or
an authorization token. Never pass someone else's suggested review without
checking its contents and your authority to copy the files.

The review must be one strict UTF-8 JSON object in a regular file, at most
1 MiB; links, pipes, malformed or truncated JSON reports refuse. Object-key
order and whitespace do not matter. If a large repository's preview exceeds
this CLI cap, the existing Python interface above remains available. An unchanged preview with `incomplete: true` retains its warning; the CLI
does not replace local review or certify that incomplete evidence. A new
commit, dirty tree or altered scope, inventory, warning or citation requires
a fresh preview. The destination must be outside the repository and must
not exist. The shared exporter checks the revision again, verifies the
bundle and installs only a complete file without overwriting. A snapshot
has one new commit with the reviewed tree; its commit ID differs from the
reviewed source revision. Full-history export refuses a shallow checkout.

Success exits 0 and `--json` reports destination, reviewed `revision`,
`current_only`, `exported: true` and `published: false`. A refused export
exits 1 with no success JSON; a missing required argument exits 2. Export
writes a local bundle only. It does not check research outputs, execute
project code, push, contact a recipient or publish anything.

Export stays outside the workspace HTTP operations. Check
`v1.capabilities().get("export_preview")` for preview support in the
installed version; use `tu export --help` to discover the CLI command.

* `revision`, `current_only`, `warnings` and `inventory` retain their
  existing roles. Inventory is display text. Use `comparisons` in scripts.
* Each comparison gives a Git-root-relative `path`, its committed
  `sha256`, target lists `validation` and `final`, and `runs` keyed by
  target or target#subject. Each run has `run`, `commit` and `source`.
  A [trial citation](#trial-citations) adds `trial` (the working-file ID)
  and `files` (the reported output digests).
  Included means the revision is reachable in history. Unavailable means
  it is missing from that history. Omitted means the snapshot excludes
  the cited revision. The current source files may still be present.
* `incomplete` flags review limits, invalid or foreign receipt candidates
  or failed case links. Read the warnings. An empty list alone says
  nothing about the validity of standalone evidence.

Replay receipt discovery covers regular committed .json and .md files
up to the existing 256 KiB receipt limit, including named project notes.
It looks for the v1 receipt marker or a recognized fenced block.

The same bounded scan also inspects strict JSON saved-comparison objects
up to 1 MiB, the limit used by `compare-saved-evidence --check-review`.
Only `tuldok_saved_comparison_v1` objects with this exact repository-relative
`project_path` receive advisory warnings. The warning names the report path,
its declared pinned revision, and whether that revision is included in
reachable history, unavailable there, or omitted by a snapshot. These are
citation metadata only: neither the report's numbers nor its selectors or
scientific claims are verified. Recheck the report with its original project.
A snapshot can contain every current file yet fail that recheck because the
pinned source commit was omitted. Choose history deliberately or supply the
original source separately; preview never changes the requested scope.

A positively identified object with missing or wrongly typed selector metadata
or a malformed revision warns and marks the scan incomplete. A foreign project, unparseable JSON or unrelated
file is not classified as this project's saved report; absence of a warning
does not prove such a file is valid. The existing `comparisons` array still
contains only managed replay receipts; saved-report advisories appear in
`warnings` and the displayed inventory, without a new result schema.

Across both paths the scan considers up to 4,096 candidate files totaling
32 MiB, putting managed notes first. It excludes links, over-limit files,
other extensions, earlier trees and the local product store. JSON candidates
above 256 KiB count against the same budget but are not interpreted as managed
replay receipts. Verifying outputs and assessing scientific claims remain
separate steps.

Share separately through an authorized channel. Supply approved data
and installed runtime requirements separately. Keep credentials,
private request records and logs out of the bundle.

## Find earlier experiment notes

Use `tu experiment-notes project --json` or
`v1.read_experiment_notes("project")` without a database. Check
`v1.capabilities().get("read_experiment_notes")` on older installations.
The result has a full Git `commit`, `state="unchecked"`, `notes` in path
order and an integer `omitted`. Each note has a repository-relative
`path`, a list of `targets` and either `text` or a `problem` string.

The working manifest identifies the project. One committed revision
must contain its matching manifest and a regular step or benchmark
definition file with a valid name. The list can include the following
documents.

- `exp_*/README.md` under the committed code root holds the protocol
  and other prose. Keep this file with the evaluator even before a run.
  A matching name alone says nothing about the definition or its runs.
- `notes/exp_*.md` under the project holds a [validation study](#validation-study-handoff).
  Its full filename must fit the 120-character name limit. A valid
  entry includes an unchecked `study` as in `read_decision`. Its receipt
  must cover the matching step or benchmark. An invalid entry has
  only a problem alongside its path and candidate targets. The README
  remains independent. Older clients may list only the README.
- The committed Overview study at `notes/validation-case.md` can
  also appear with `overview=true` when it cites a step or benchmark
  in that revision. This includes custom names such as `benchmarks/test`.
  Only `exp_*` definitions contribute the two named paths above.
  Named reports get space first. Other kinds of Overview decisions
  stay on Overview.

Use `project.resume(entry["text"], report=True)` on a study to inspect
the exact Git copy and any saved rows. The printed `saved-case --check`
command checks the study checksum against the local note. Review
working edits before using a file-based preview or build.

Only regular files in this Git repository qualify.
No working edits, free-standing reports or earlier Git revisions are
searched. A missing Git revision or mismatched project raises `v1.Error`.

Up to 32 reports are listed. The count beyond that is `omitted`.
Use printable UTF-8 with tabs and ordinary line endings, up to
64 KiB per report and 256 KiB total. A problem on one report
leaves the other readable reports available. Review omitted or
oversize reports in Git. Treat text as author claims and check
the relevant evidence before acting on it.

## Independent experiments

The generated handoff and text replay show an optional way to extend
validation in parallel. Replace LABEL with your own lowercase label
and NAME with the resulting directory name. Choose a validation parent
for any variant. Checking a receipt never creates an experiment.

Run `tu experiment mixed --json` from the code root or specify
`--code-root DIR`. Use `--name-only` for shell substitution. In Python
call `item = v1.experiment(".", "mixed")`. Each call creates a new
empty directory. Keep its name for subsequent commands. Git tracks
the files you add inside. No database, step, execution or approval
is involved. Discover the result fields via
`v1.capabilities()["experiment_keys"]`.

* `name` is the directory and proposed step name. It combines exp_,
  the lowercase label with dots and hyphens converted to underscores,
  and a random 64-bit suffix. Choose a normal project name up to 99
  characters. The suffix reduces the chance of a collision between
  independent checkouts. It does not reserve a global name.
* `target` is steps/NAME. `model`, `test` and `note` are suggested
  code-root-relative paths under NAME. Write those ordinary files.
  `command` is the Python argument list to start the model as a module.
  Pass `item["name"]` and `[*item["command"], *args]` to
  [the normal script workflow](../agent-workflows.md#work-in-parallel).
  Review the sources before saving and keep existing import rules.
* A directory collision returns exists without replacing any entry.
  An invalid label, unavailable code root or managed project folder
  returns invalid. Use the code root that holds the project folder.
  If interrupted, inspect your checkout for an empty directory. To
  continue an existing contribution, reuse its name. Script saving
  still refuses an occupied step. Compare both contributions before
  resolving a Git conflict.

## Review local sources

Run `tu sources . -- python -m package.fit` from the code root, or
use `v1.sources(".", ["python", "-m", "package.fit"])`. The result
has two lists of strings. `sources` contains suggested relative paths.
`notes` gives review advice and any detected problems. A script such
as `python tools/fit.py` starts its import search beside the script.
A module starts at the code root. No database, project, package
installation or execution of the selected command is needed.

Check the list against the command and your checkout. Inspect imports
inside functions and conditional branches. The scan follows ordinary
local Python imports, including package initializers and relative
imports. It also suggests existing adjacent JSON files named literally
by `Path(__file__).with_name("rules.json")`. It cannot establish which
branches execute or distinguish every attribute from a submodule.
Check computed imports, plugins, path changes, other configuration,
datasets and installed dependencies yourself. No search of ambient
PYTHONPATH. Use a trusted, stable tree. Links and special files are
skipped with advice. Python files over 1 MiB, unreadable files and
syntax outside the local UTF-8 parser can leave gaps. An unavailable
entry, more than 256 paths or paths deeper than 128 components require
manual declaration.

Supply the corrected list as `sources` to trial, script or the
edit-authorized draft_script operation. CLI trial and script take
`--sources-from FILE` with the reviewed JSON object and optional
extra `--source PATH` arguments. Only the list is used. Keep this
temporary file outside Git. The ordinary entry point is still added.
Recheck the list before using it with a different command or after
changing imports. Only the resulting definition travels and governs
dependency checks. An omitted file can cause incorrect reuse.
Drafting gives no new access to read files on a remote workspace.
Existing projects need no migration. Removing the optional preview
still leaves ordinary source declarations usable by older clients.

## Capture a script in a trusted environment

`tu capture` and `v1.capture_script` combine source review and package
metadata into one `SaveableScriptPreview` for a new step in an initialized
project. The [quickstart](../agent-quickstart.md#capture-an-existing-python-environment)
shows the CLI. For example, in the intended Python environment use

```python
import sys
from tuldok_project import v1

draft = v1.capture_script(
    "project", "baseline", ["python", "fit.py", "{output}", "--seed", "19"],
    outputs={"cases": "cases.csv"}, interpreter=sys.executable, seconds=60,
)
print(draft["definition"], draft["environment_request"], draft["notes"])
```

Choose an absolute **trusted** interpreter. Capture starts that interpreter
with `-I -B`, a temporary home and working directory, a minimal environment,
CUDA hidden and a 30-second query timeout. Interpreter startup can run site
hooks. The query uses standard library and distribution metadata without
importing the script or model packages. Capture does not require a database,
install anything, connect an environment, check hardware or authorize a run.
`--device cuda` requests a CUDA declaration and requires a torch pin.
Use `--use torch` if the code loads it dynamically.

Review exact settings in `definition.run.command`. Tuldok preserves
argument boundaries, repeated flags and literal separators. It cannot
infer parser defaults or settings supplied by the shell. Keep secrets out
of arguments. Use stable working files during review. The save identity
binds the declaration and manifest. It does not freeze file contents.

| Review item | CLI before the project name | Python argument |
| --- | --- | --- |
| Extra source or configuration path relative to the code root | `--source settings.yaml` | `sources=["settings.yaml"]` |
| Additional installed distribution | `--use myplugin` | `use=["myplugin"]` |
| Explicit provider for a top-level import | `--map PIL=pillow` | `mapping={"PIL": "pillow"}` |
| Unused conditional import | `--ignore-import optional_lib` | `ignore=["optional_lib"]` |

The scan follows local Python sources reachable from the command and
matches other top-level imports against the selected Python's standard
library and installed distributions. A missing or ambiguous provider
requires review. A mapping pins the named distribution without checking
its implementation. For a shared namespace, check all needed providers
and add any others explicitly. Supplemental source paths are included
without following additional imports from those paths. Review computed
imports, optional branches, editable installs and local namespace packages
manually. These direct pins do not lock the entire environment or attest
to package contents. If the scan cannot read a module, fix the source or
use the manual declaration below.

After review, use `v1.save_script_preview("project", draft)` or
`tu script project --from-preview FILE` with a configured project store.
Saving rechecks the same declaration and conflict rules as a bound
manual preview. Existing steps need no migration. The ordinary
`sources` and `script --preview` paths never query an interpreter.

## Try a reviewed preview

Choose this path **before** saving the new step. Use a trusted
`tu capture` or `tu script --preview --for-save` result. The receipt
binds a declaration to a project. Anyone who can edit the receipt can
recompute its digest. Review both the declaration and current source
files before authorizing execution.

```bash
tu trial --cpu "$CPU" project --from-preview "$draft"
```

In Python, use the draft from the preceding example.

```python
def approve(review):
    print(review["interpreter"], review["packages"], review["sources"])
    print(review["plan"], review["seconds"], review["disk_gb"])
    return input("Run these working files? [y/N] ").strip().lower() == "y"

answer = v1.trial_from_preview("project", draft, interpreter=sys.executable, confirm=approve)
print(answer["state"], answer["run"])
```

- Select a trusted interpreter locally or omit it to reuse a connection.
  For a CUDA preview, use `--cuda PYTHON` or `--device cuda` with an
  existing connection. Pass `device="cuda"` in Python. The device must
  match. The same reservation and checks apply as for a new trial.
- Include `--seconds 60` when capturing a short CPU trial. The preview
  keeps its limits exactly. A CPU declaration without a wall limit
  inherits the project default of 24 hours and cannot serve as a
  `tu vary` baseline. Change the limit by making a fresh preview
  before saving. CUDA previews default to 60 seconds.
- Reselect each pinned input with `--pin-local-file NAME RELATIVE_FILE`
  or `local_files={"NAME": "relative/file"}`. Paths start at the code
  root. Tuldok checks their contents and supplies them for this trial.
  Use `--env` or `extra_env` for other local variables. A receipt
  supplies no private paths, interpreter selection or approval.
- Saving and connecting happen before confirmation. A refusal leaves
  the step saved. For a connection failure, inspect the environment,
  connect it and review `tu plan project steps/NAME --scratch` before
  `tu build project steps/NAME --scratch`. Reusing a saved name fails.
  Save benchmarks with `tu script` and plan them separately.

Only a confirmed working-file trial runs the script. Use
[check-trials](#check-a-local-trial) after committing to compare
against a fresh build. Detect support through
`v1.capabilities()["local_trial"].get("from_preview", False)`.
Older clients can still save, connect and build in separate commands.

## Preview a script declaration offline

`tu script --preview` and `v1.preview_script` take the same declaration
inputs as the configured script save, except for the database setting.
For example:

```python
from tuldok_project import v1

draft = v1.preview_script(
    "project", "baseline", ["python", "fit.py", "{output}"],
    outputs={"cases": "cases.csv"}, packages={}, seconds=60,
)
print(draft["definition"])
```

The output has state `declaration-only`, the proposed target, environment
reference, normal definition, requested Python and package settings, and
review notes. Packages are `null` when not specified, not an implicit
standard-library-only declaration. The Python version shown defaults to the
interpreter running Tuldok if a new environment is needed.

The code root comes from the existing manifest or, for a new project, the
parent of its proposed folder. The preview checks the declaration and listed
local paths and includes only the local Python entry files automatically.
Review `tu sources` suggestions for imports and configuration. Git,
cross-definition references, environment conflicts, existing targets,
installed packages, reuse, and approval remain unchecked. No files are
written, interpreter is started, or database opened. Invalid definitions
raise `v1.Error` (or produce a nonzero CLI exit); the preview is not valid
input for an approval or build.

## Stage a capture with edit access

Select version 2 of `project.draft_script` or check for `preview`
in the properties of the local operation's argument schema. Pass
the original JSON text as the only argument.

```python
from pathlib import Path
from tuldok_project import v1

with v1.Project("project", edit=True) as project:
    draft = project.call("draft_script", preview=Path("capture.json").read_text(encoding="utf-8"))
    print(draft["target"], draft["environment"], draft["definition"])
```

The server rechecks the project binding, declaration, required
entry paths and runtime compatibility before staging. This operation
cannot reselect private files. See [workspace review](project-folder.md#review-a-captured-script)
for limits and next steps.

Alternatively, send the existing declaration fields with optional
`device` set to `cpu` or `cuda`. A new CUDA environment requires
an explicit torch pin. Existing callers can still send version 1
declarations unchanged. The result fields and edit permission are
the same for both versions. Neither version saves or executes.

## Register an evaluator

Use this after creating a CPU environment and a step called baseline
that writes a named cases file. Suppose score.py reads that table and
reports one validation error rate between zero and one. Decide the
cutoff, controls, split, measurement and tolerances before scoring.

```python
from tuldok_project import v1

study = dict(
    subjects=[dict(name="control")], cases=dict(count=1),
    metrics=[dict(id="error", title="Error rate", better="lower")],
    summary=dict(statistics=["mean"]),
    assessment=dict(tolerances=dict(error=dict(absolute=0, relative=0)),
                    objectives=[dict(title="At most 5% error", subject="control",
                                     metric="error", at_most=0.05)]))
args = dict(name="audit", title="Is the validation error at most 5%?",
            command=["python", "score.py", "{benchmark.name}", "{subject.name}",
                     "{inputs.cases}", "{output}/values.json"],
            inputs={"cases": ["steps/baseline", "cases"]}, seconds=60,
            outputs={"results": "values.json"}, sources=["measurements_v1.py"], study=study)
created = v1.script("project", **args)
print(created["target"], created["notes"])
```

For a self-contained evaluator, copy [measurements_v1.py](../../tuldok_project/measurements_v1.py)
beside score.py. Declare both files in Git. After computing the rate
from the input table, score.py can write it with the standard library.

```python
from measurements_v1 import write_results

# name, subject, input_path and output_path come from the four command arguments.
write_results(output_path, benchmark=name, subject=subject,
              values=[dict(case="validation", metric="error", value=rate)])
```

Pass an iterable of case, metric and value records for one subject.
The writer creates a new file, rejects empty, nonfinite or oversized
data and includes UTC time and TULDOK_SNAPSHOT_COMMIT when present.
Standalone runs have no managed revision by default. The ordinary
results reader checks the rows and identities against the study.
The writer confers no provenance or approval.

Choose one registration route. For the CLI, put just the study object
in study.json or pipe it to `--study -`.

```bash
tu script --study study.json --title "Is the validation error at most 5%?" \
    --seconds 60 --source measurements_v1.py --input cases=steps/baseline:cases \
    --output results=values.json project audit -- python score.py '{benchmark.name}' \
    '{subject.name}' '{inputs.cases}' '{output}/values.json'
```

Both local forms save the new definition. In an existing workspace
use `client.call("draft_script", **args)` on a v1.Project with edit
access or send args to the advertised `project.draft_script` agent
operation. This stages an unsaved edit. Neither route runs the
command, connects a runtime, requests a build or publishes results.
All return target and environment references, a definition object
and a list of review notes. Local saves also return the save report
under saved.

Use the [benchmark fields](project-folder.md#benchmark) subjects and
metrics plus optional description, cases, summary and assessment.
The results output receives the results role only with a study.
Other outputs remain ordinary files. Use the full definition editor
for richer benchmarks. Review dependencies, commit, then run
`tu build project benchmarks/audit`. Inspect `tu assess project audit`.
After owner review, `tu save project --publish-results audit` writes
a summary for Git. Commit the reviewed summary. On replay compare
reproduction and the objective separately.

On `exists` inspect the existing definition or use a new name. On
`invalid` check the fields, subject, metrics, runtime and inputs.
For a `conflict` inspect status and runtime pins. Resolve pending
work with its author first. A replay can leave an assessed summary
in results_unsaved. Ordinary saves protect the publication, so that
difference alone allows registration. A changed file on disk still
requires review. After a write interruption inspect status and files
before retrying save. Do not submit the same declaration again.

## Static step figures

Use `Project.figure(run, output, sha256=None)`, the inspect operation
`project.output_figure` or `tu figure project steps/validation plot`
with optional `--sha256 DIGEST`. Run details and products list declared
SVG file names under `figure_outputs`. Use a run ID, unique prefix or
current step as for [tables](#ordinary-csv-outputs). For a matched
validation file, pin both the local producer and the original digest.

```python
# checked is the result of project.resume(receipt) with validation only.
if checked["state"] == "matched":
    for file in checked["files"]:
        if file.get("figure") and file["target"] in checked["validation"]:
            image = project.figure(file["run"], file["name"], sha256=file["sha256"])
            print(image["title"], image["width"], image["height"], image["source"])
```

The result includes integer pixel dimensions, a title (possibly empty),
`svg_base64` for an image element and `source` with run, output, reference,
current, scratch, adopted, commit, content_sha256 and file_sha256. File
and product hashes identify the original evidence. The preview is
reconstructed and can have different bytes. Supply an output name only.
An unknown output or wrong format returns `not-found`. Missing or changed
products and mismatched digest pins return `stale`. Recheck the study
before relying on a different producer.

A listed SVG can still return `unsupported`. Use UTF-8 with the SVG
namespace, integer width and height from 1 to 4096, at most 2 MiB,
10,000 elements, 32 levels and 2,048 characters per label. Use simple
groups, paths, basic shapes, plain text, title and desc. Omit XML
declarations, comments, styles, links, scripts and embedded images.
Only selected geometry, color and typography attributes are supported.
Private attributes and the chart exporter’s numeric alignment style
are dropped. Keep a table with exact values alongside the illustration.

## Ordinary CSV outputs

For read-only `runs` and `products` filters supply a full reference or
a unique definition name. For example, `project.call("runs", reference=name)`
and `tu runs project "$name"` accept the name returned by `tu experiment`.
A missing name returns an empty list. When multiple definitions share
a name the operation returns `ambiguous` with full references, even
if just one produced a run. Select by full reference before applying a
limit. Full references work with earlier clients. Build targets still
require their full reference. A name does not select a particular run.

Use `project.output_table` with inspect permission. Both the run detail
and entries in products list eligible names under `csv_outputs`. Supply
a declared output name. Never pass a filesystem path.

For either `run` field in a table or case note, supply a run ID or
unique prefix for a particular producer, or use `steps/name` for its
current product. A bare string still means a run identifier. Both
steps resolve under one project lock. A missing product or a step
pending removal returns `not-found`. An older product can remain
current after a failed build or code change. Inspect the returned IDs,
commits and scratch flags. Use a review to check dependencies. If it
returns `not-ready`, inspect the plan and review a recovery build. With
earlier clients, get each local `run_id` from `products` first.

```python
from tuldok_project import v1

with v1.Project("project") as project:
    compare = dict(run="steps/baseline", output="cases", key="case",
                   truth="true", prediction="five", baseline="centroid")
    page = project.table("steps/validation", "cases", compare=compare, outcome="regressed")
    print(page["summary"], page["counts"], page["rows"])
    # Keep both producers fixed for further pages, reviews or a case note.
    selected = page["source"]["run"]
    compare["run"] = page["baseline"]["run"]
```

Use `limit=1` or `tu table project RUN_ID cases --limit 1` to see
the header and one example. The page size is 1–20 rows, default 20.
Use the returned offsets with the same limit. A smaller page retains
all integrity checks, counts and controls. A handoff review always
covers the full selection and leaves the recipient's page size unchanged.

### Find rows in one CSV

For an exploratory preview pass a `where` array of 1–16 conditions.
Each names a `column` and either a literal `value` or another column
in `different_from`. Every condition must hold on the same row.
Text comparison preserves leading zeros, whitespace and case.
An empty string matches an empty cell. The reader checks the whole
file, then filters before pagination, preserving order and duplicates.
`source.rows` counts the file, `total` counts matching rows, and
`rows` contains the requested page. A zero count is valid. Each row
is an observation, and multiple rows can represent one example.

```python
with v1.Project("project") as project:
    where = [dict(column="split", value="3"),
             dict(column="weighted", different_from="uniform")]
    page = project.table("steps/votes", "cases", where=where)
    print(page["total"], page["source"]["rows"], page["rows"])
```

```sh
tu table project steps/votes cases --where split 3 --different weighted uniform
tu resume project report.md --table steps/votes cases --where split 3 --different weighted uniform
```

Repeat either flag to combine conditions. Use the same `where` inside
a manual replay `table` selection in Python or agent requests. The
agent operation for a local run is `project.output_table`. Filtering
is exploratory and supplies no classification counts. Unknown columns,
comparing a column with itself or combining this selection with pairing,
a case, an outcome, a saved view or a handoff review are invalid.
Clear the filters to review the full evidence.

### Pair predictions by unique ID

The other operation arguments are `run`, `output`, optional `compare`
with all six fields above, optional `offset` starting at zero and,
when comparing, optional exact `case` and `outcome` filters. The
comparison run can be the same run. Select three distinct columns
per side. Case IDs must be unique within each file. Reference labels
must agree on shared IDs. Keys, labels and predictions are nonblank
strings compared exactly, including leading zeros and whitespace.
A match on ID and reference cannot establish that the underlying
examples or splits are the same.

| Field | Meaning |
| --- | --- |
| exploratory | Always true. No assessment or new run. Only an explicit review checks current dependencies |
| source, baseline | The selected and optional control record with run, reference, output, columns, rows (count), commit or null, file_sha256 for the exact CSV bytes (compare with the receipt entry for that output), content_sha256 for the whole product tree including names, current, scratch and adopted flags. Older clients may omit file_sha256. Current describes the product pointer at read time |
| columns, rows | Ordered header and lists of cells. Preview gives CSV strings. Comparison gives case, reference, baseline prediction, selected prediction and outcome. A missing side gives null |
| counts | Full union grouped by improved, regressed, both_correct, both_wrong or unpaired. Improved means only the selected prediction matched the reference. Regressed means only the baseline did |
| summary | Column mapping, matched count, baseline_errors, selected_errors, baseline_rate and selected_rate. Fractions use matched rows only and are null without pairs. Summary and counts ignore filters and are null on preview |
| total, offset, previous, next | Filtered size, first row and neighboring page offsets or null. Pages contain up to 20 records, in selected order then baseline-only order |

Use a named regular .csv file from a successful or adopted step,
including an exploratory run. UTF-8 with optional BOM, comma separators,
one header with 1–64 unique names of at most 200 characters, cells up
to 1024 characters and no NULs. For an exploratory page of one CSV,
including `where` filters, the limits are 250,000 data records and
32 MiB. Each request captures verified bytes, scans the entire CSV
and keeps only the requested page of decoded records. Later malformed
records fail the read even if they are outside the page or filter.
To revisit a large file use a specific run ID and filter before paging.

Pairing predictions, checking controls and creating or opening saved
views keep the smaller limits of 20,000 data records and 2 MiB per
file. These operations can index whole tables.
The entire saved product must match. For `stale` check the files and
review a rebuild. For `conflict` check reference labels and case identity.
For `invalid` check columns, duplicate keys and file format. For
`unsupported` produce a smaller declared view. A missing run or
ineligible output gives `not-found`. Use the separate benchmark workflow
for assessed values and domain-specific metrics.

## Reuse a checked benchmark study

When checking a validation study of benchmarks, `resume` can return
`study_review`. The current selection must match every named output
and recorded count. Historical selections, pending builds, final panels
and plain receipts do not qualify. A scientific miss can reproduce.

```python
checked = project.resume(markdown, report=True)
if "study_review" in checked:
    proposal = project.handoff(review=checked["study_review"], study={
        "question": question, "outcome": decision, "evidence": evidence,
        "limitation": limitation, "next_experiment": prediction_and_plan,
    }, note="proposal.md")
```

The private `tuldok_benchmark_review_v1` object carries the project,
ordered validation references, author variable names, count rules
and a checksum binding the local producers, inputs, files and counts.
Pass it intact. Definition pins still come from the plan. Omit targets,
variables, counts, trials and CSV view. For the CLI, save only the
`study_review` object from `tu resume FOLDER FILE --json` outside Git
and pass it to `tu handoff FOLDER --review FILE` with the five study
fields and optional `--note`. The agent operations use the same arguments
as Python. Recheck the study on `stale` or review the plan on
`not-ready`. No work is requested. Keep the original report and commit
the new Markdown after review.

## Reuse an inspected table

Use `review=True` on `Project.table` or `review: true` in the inspect
operation `project.output_table`. This checks the committed validation
products while displaying the table. Use the same compare and
outcome arguments as above or supply ordered `columns` and optional
`percent` for one file. Omit case and offset. Optional `controls`
uses the [saved view rules](#controls-in-a-saved-view). Use `include`
for any extra validation targets whose outputs should also be checked.
They precede the selected step and its control, with duplicates removed.

```python
page = project.table(selected, "cases", compare=compare, outcome="regressed",
                     controls={"agreement": ["majority", "centroid"]}, review=True)
print(page["review"]["validation"], page["controls"], page["rows"])
# After reviewing the evidence, supply the five study fields described below.
markdown = project.handoff(study=study, review=page["review"])
```

When the selected step follows the experiment convention and its
study filename fits, the page includes an optional `study_filename`.
Pass that suggestion as `note` to link the study in Experiment notes.
Check for existing work before saving. This hint lives outside the
review and grants no write access.

The page includes a private `review` object with format
`tuldok_table_review_v1`, project ID, ordered validation references,
view and checksum over the receipt and view. The checksum binds the
producing runs, source inputs and output hashes. Keep the object
intact. Pass it to `project.handoff` alongside the study, omitting
validation, final and study.view. The selected file, columns,
comparison, outcome and controls travel in the ordinary Markdown
study. A reader can use the same file-based resume command as before.

CLI users add `--save-review FILE` to `tu table` and pass that file
to `tu handoff --review FILE`. Repeat `--column`, `--percent` and
`--include` for each entry. Use `--controls FILE` for the controls
object alone or `--controls -` for standard input. Choose a new
private destination outside Git. A collision leaves the old file
intact. Check success before using it.

A working-file or adopted run remains available to ordinary inspection.
Review requires current outputs built from Git. On `stale` inspect
the new selection. On `not-ready` check what needs rebuilding and
obtain approval separately. Use `invalid` to diagnose incompatible
options or a different project. Older clients can specify a view
manually after checking the producers. No review authorizes work.

## Validation study handoff

For a question about ordinary files or benchmark outputs, supply
`study` to Python `Project.handoff` or the inspect operation
`project.handoff`. It takes five nonblank strings of up to 2,000
characters each. The CLI uses --question, --outcome, --evidence,
--limitation and --next-experiment. Omit final work. Existing plain
handoffs and paired CSV decisions retain their original behavior.

```python
study = dict(question=question, outcome=observed_result, evidence=controls_and_prior_work,
             limitation=limits, next_experiment=proposal)
markdown = project.handoff(["steps/baseline", "steps/variant"], study=study)
```

Review and save this Markdown as `notes/validation-case.md` inside
the project. Use one study or one paired case there. Preserve earlier
decisions in Git. The study block (`tuldok-study-v1`) binds those
fields to a single validation receipt by checksum. It cannot be
combined with case or follow-up blocks. Regenerate after edits.
A checksum detects accidental mixing. Establish authorship in Git.
External documents named in evidence remain author references.

For another question, pass `note="correction.md"` to `project.handoff`
with the study and save the returned Markdown as `notes/correction.md`.
Use the same keyword for `v1.read_decision`, `project.saved_case` and
checks. The agent operations accept the same field. The CLI equivalent
is `--note correction.md` on both `handoff` and `saved-case`. Use a
single filename of at most 120 characters starting with a lowercase
ASCII letter or digit. Use only those characters, dots, underscores
and hyphens and end with `.md`. An explicit missing file is an error.
Omit the name for optional discovery of the Overview decision.
The caller chooses the output file. If you move the note, regenerate
the printed instructions for its new location.

```python
found = project.saved_case()
if study := found.get("study"):
    print(study["outcome"], study["limitation"], study["evidence"])
    checked = project.saved_case(check=study["checksum"])["study"]
    print(checked["comparison"]["state"])
```

Discovery returns path, a null decision and the optional study
object with the five strings, validation targets, checksum and
unchecked state. Its `cited_runs` maps each target or target#subject
to the run and commit named in the receipt. No products or external
inputs are opened.
A check returns that study with a comparison containing the resume
result, original runs and benchmark display information under
studies. Inspect comparison.plan before requesting work. The study
interpretation remains unchecked even on a match. No numbered
follow-ups apply. A stale checksum requires reading the new decision. For a ready-to-run
JSON check, use the `--check` command printed by `tu saved-case PROJECT
--summary`. It uses the discovered `study.checksum`. Individual
Markdown block digests can identify intermediate selections.
Use the generated resume command for an authorized local rebuild.
Earlier readers can replay the ordinary receipt using resume.

## Read the protocol at each cited commit

Use `tu saved-case PROJECT --protocol protocol.md` to read the study
and one named protocol from the same Git HEAD. Choose another study
with `--note NAME.md`. Add `--summary` for text. Both names select
separate regular files inside the project's `notes/` at delivery.
This local read ignores edits to those files in the working tree.
It needs the project manifest and local history, with no run store.
The default reader without this option still reads the working copy.

```python
record = v1.read_decision(directory, protocol="protocol.md")
plan = record["protocol"]
print(record["commit"], plan["versions"][plan["sha256"]])
for target, run in record["study"]["cited_runs"].items():
    entry = plan["history"][run["commit"]]
    print(target, run["commit"], entry["state"])
    if entry["sha256"] is not None:
        print(plan["versions"][entry["sha256"]])
```

The history compares exact bytes with delivery. States are `same`,
`different` and `no-regular-file` (null digest). Each distinct text
appears once. The same project must exist at the same location in
each cited revision. Missing commits and revisions outside delivery's
ancestry fail the request. Allow up to 16 distinct cited commits.
Use plain UTF-8 within 64 KiB per protocol and 256 KiB across delivery
and all distinct revisions read, counting repeated file content.

Treat the returned author text as untrusted. Presence at a Git revision
cannot establish preregistration or compliance. The study remains
unchecked. Use `--check` separately against the working copy and local
products. The protocol option cannot be combined with handoff discovery.

## Saved study history

`Project.saved_case(check=checksum, history=True)` and the inspect
operation `project.saved_case` return path, a null decision, validation
targets and a history array. The newest candidates come first. Each
has plan_id, commit, finished_at (latest selected completion in UTC,
or null if missing) and runs. Each run has run, reference, subject
(empty for a step) and current (true, false or null for a missing
product record). Its `producer` compares local IDs with this study's
citation for the target and subject. A date or current flag alone
says nothing about integrity. No plan or verification runs during listing.

| producer | Meaning |
| --- | --- |
| cited-run | The receipt names this run and commit. A match rechecks the original. |
| different-run | The ID differs, even if the source and bytes coincide. |
| commit-conflict | The ID agrees but the commit differs. Check the receipt and run metadata before retrying. |
| no-citation | The receipt lacks a producer for this target and subject. Check the original study. |

The last two states appear only in metadata. Verification rejects
inconsistent citations. For checked outputs read `files[].producer`
and `files[].run` on the comparison. Its `runs` map still holds the
original receipt. Older responses can omit the new fields. A different
run alone cannot establish independent reproduction.

To compare producers **within the same selection**, read the optional
`shared_inputs` object. It appears on receipt checks with at least two
distinct checked local producers, including saved studies. Each
`shared` entry gives an upstream `reference`, its exact local `run`
and a list of `consumers`. Match each consumer's `run` to `files[].run`
for the target and subject. Its `depth` is the shortest number of input
edges to that upstream run. A direct input has depth one.

A selected result can itself supply another selected result. In that
case the upstream entry has `selected: true`, even when just one
other producer consumes it. For example, checking a forecast and
a diagnostic computed from that forecast returns `state: shared`.
The forecast appears once as an input and the diagnostic is its
consumer at depth one. No run is listed as its own consumer.
This also covers indirect dependencies. Comparisons against cited
history still compare the two producers' upstream inputs only.


`without_inputs` lists producer IDs with no recorded input runs.
`state` and `description` use the meanings below across all selected
producers. Any incomplete history clears both lists. A producer absent
from both lists can have inputs that no other selected producer uses.

For example, after `answer = project.resume(receipt)` use

```python
inputs = answer.get("shared_inputs")
if inputs:
    print(inputs["state"], inputs["description"])
    by_run = {item["run"]: item for item in answer["files"]}
    for source in inputs["shared"]:
        for use in source["consumers"]:
            file = by_run[use["run"]]
            print(source["reference"], source["run"], file["target"], file["subject"], use["depth"])
```

When any checked file has a different producer, read the optional
`input_history` list on the comparison. Each distinct local producer
has one row with `target`, `subject`, local `run`, `cited_run`, `state`,
`description` and `shared`. Branch on the state.

| State | Interpretation |
| --- | --- |
| shared | Each shared entry names the input `reference`, `run`, `selected_depth` and `cited_depth`. Depth 1 is a direct input. |
| no-overlap | Both histories are complete and have no common input run IDs. They can still use the same data. |
| no-input-runs | Neither producer records an input run. External inputs may exist. |
| unavailable | Missing or inconsistent local records prevent a comparison. |
| truncated | At least one history exceeds 64 runs including its producer. Overlap is unknown. |

An unavailable comparison can include `history_issue`. Values
`local-producer` and `cited-producer` mean this workspace could
not verify the corresponding run record. Values `local-inputs`
and `cited-inputs` mean its upstream records were incomplete or
inconsistent. Check local history first. The cited side is only
examined after the local chain is complete. These reasons cover
unusable as well as absent records. Earlier clients may give only
the general state. Keep overlap unknown in each case.

Only the shared state lists inputs. A missing field supplies no
information about overlap. This read uses local records and opens no
additional products. A file can match even when history is unavailable.

```python
study = project.saved_case()["study"]
key = study["checksum"]
for plan in project.saved_case(check=key, history=True)["history"]:
    print(plan["finished_at"], plan["commit"], plan["plan_id"], plan["runs"])
```

After selecting one or more full IDs, pass
`project.saved_case(check=key, from_plans=selected_ids)`.
Inspect `study.comparison` in the response. A saved CSV view accepts
`view=True` and an optional row offset on this call. Use the same
selection for each page. A changed study requires a fresh checksum.
Keep history separate from verification. Both options require a study
and exclude case follow-ups. [CLI and refusal rules](../agent-workflows.md#inspect-an-earlier-local-build).

## Two validation selections

```python
pair = project.saved_case(check=key, from_plans=[first_id],
                          against_plans=[second_id])["study"]["pair"]
print(pair["agree"], pair["first"]["state"], pair["second"]["state"])
for item in pair["files"]:
    print(item["target"], item["subject"], item["name"], item["agree"])
    for side in ("first", "second"):
        print(item[side]["run"], item[side]["producer"], item[side]["state"])
```

The inspect-only operation requires two distinct selections. Each list
holds 1 to 50 distinct full local plan IDs covering every validation
target and subject once. Plans may overlap. Exclude history, view,
offset and followup. To identify support, check the saved_case arguments
for `against_plans`. On an older client, check each side separately.

* `first` and `second` hold the chosen `plans`, `state` against the
  receipt (matched or different) and independent `assessments`. Use
  `studies` for the corresponding benchmark titles and metrics.
* Each file compares one target, subject and output name. Its `comparison`
  is bytes or observations. `expected` is the receipt digest. Each
  side reports run, commit, producer, sha256 and state against the
  receipt. `agree` compares the two digests directly. At the top level
  it requires agreement for every file, even if both differ from Git.
* `inputs` compares distinct producers on the two sides. It uses the
  [history states](#saved-study-history) with `first_run`, `second_run`
  and shared entries with `first_depth` and `second_depth`. The same run
  on both sides has no input comparison. The receipt can cite a third
  producer. This check never opens that third producer's files.

An invalid selection, stale checksum, incompatible code or missing
product refuses the entire request. Read the corrected history or
check each side separately. There is no execution plan or approval.

## Study prerequisites

Use `variables=["DATA"]` with `Project.handoff` or `--variable DATA`
with the CLI to name additional local requirements. Never pass values
or secrets here. Declared local arguments are included automatically.
The generated validation command uses the validation steps and their
prerequisites. Even when the receipt includes final results, final-only
definitions do not add arguments or runtimes to that command. Use
`variables` for extra validation names only. Review the expanded plan
with --include-final before any separately authorized final work.

For a validation study with local inputs the generator adds one
optional `tuldok-inputs-v1` block after the study and any saved view.
Its checksum covers the previous checksum and the names and kinds.

Study discovery returns optional `prerequisites` and `input_advice`
(a list of display strings). `prerequisites` maps each variable name
to one of the following values. Discovery reads the note alone.
Inspect the matching plan to verify the declarations.

| Kind | Meaning for a fresh build |
| --- | --- |
| author | The author names a local requirement. Check the project instructions and code. Tuldok has no digest for it. |
| file | The step declares the digest of a local file. |
| tree | The step declares the digest of a local directory. |
| multiple | Different steps require different contents for one name. Review them individually and build separately. |

Replay checks the saved kinds against the plan and returns
`plan.prerequisites` plus advice in `plan.notes`. See each step's
`local_inputs` for digests. For example, `step["reference"] + ".json"`
names the project file and `step["local_inputs"]["DATA"]` is the expected
value of `run.local_inputs.DATA` there. Generated notes point to those
fields. The checked comparison displays the current plan's declarations
under **Expected local inputs**. Matching files can be reused without
supplying data again. Explicit paths remain subject to verification.
A mismatch between the note and declarations requires checking Git
and regenerating the note from the original products. A note never
provides a local path, a trusted digest or execution permission.
An absent block leaves requirements unknown beyond the definitions.

## Saved CSV views

For validation only, pass an optional `view` in the study object to
`project.handoff` or `tu handoff ... --view FILE` with all five study
fields. FILE holds the view alone as JSON. Use `-` for standard input.
The output names and columns are public to readers of the note.
Review them and the author text before sharing. No prediction rows
are copied. Use one of these shapes.

```python
study["view"] = dict(target="variant", output="cases", outcome="regressed",
                     compare=dict(target="baseline", output="cases", key="id",
                                  truth="label", prediction="new", baseline="old"))
text = project.handoff(["steps/variant", "steps/baseline"], study=study)
check = project.resume(text, table={"saved": True})
if check["state"] == "matched":
    print(check["table"]["counts"], check["table"]["rows"])
```

The optional outcome uses the ordinary classification filters.
Alternatively, choose up to 64 unique CSV columns in display order.
An optional percent list selects fractions among those columns.
Every selected fraction must be finite and convertible. For example
`{"target":"validation","output":"cases","columns":["id","error"],"percent":["error"]}`
displays 0.012 as 1.2000%. Percentages use four decimal places and
scientific notation for tiny nonzero values. The conversion affects
only presentation. Inspect raw values for decisions near a threshold.

### Check a report

Use `tu resume PROJECT FILE --report --json`, Python
`project.resume(text, report=True)` or the agent operation
`project.resume` with `report: true`. The file may be a JSON receipt,
a Markdown handoff, a study or a paired case note. This read-only
check uses the current local products. Leave out build options,
history, observations, explicit tables and numbered follow-ups.
Include final only when authorized. The full check verifies the
declared panels together. The saved study view is validation only.

For a paired case, `decision` contains the same outcome, observation,
page, command, rebuild plan and follow-ups as `open_case_note`.
Check `decision.state` before using the page. A disagreement with
the recorded observation on matched files is a conflict. Follow-up
citations require separate checks. For a validation study expect
`study` and any saved table as below. Ordinary receipts return the
usual comparison. Invalid or unsupported Tuldok blocks are errors.
Check the original document and restore the reviewed version.

When you receive a validation study or an ordinary receipt and
want any saved rows, use `tu resume PROJECT NOTE --view-if-present`
or `project.resume(text, table={"saved": "if-present"})`. The
`project.resume` agent operation accepts the same table object.
A study returns `study` with the author's question and decision.
A saved view also returns `table` on a match, null when files differ
or work is needed. Without a saved view the table key is absent.
A damaged selection is an error. A positive offset requires a view.
Omit the option for explicit final checks, observations or follow-ups.
The default resume check continues to omit CSV cells.

When the saved view is required, use
`tu resume PROJECT NOTE --view` to preview, and keep `--view`
when building. To page, add `--offset 20` or set offset beside saved
in the table request. Omit the view to check just the files. Manual
`--table` exploration remains separate. A saved view cannot select
other targets, final work or a numbered follow-up. If the view is
missing, inspect the original receipt without the flag. If a column,
filter or checksum is invalid, review the note and original files and
regenerate the handoff. A page requires a match across the comparison.

`project.resume` with a saved table adds study, studies and runs to
the usual result. The unchecked study contains the author’s fields,
view and checksum. The table is null until a complete match. Paired
tables retain full counts before filtering. For ordered columns the
table keeps the complete raw page under columns and rows. The display
object carries the selected columns and formatted rows. Treat the
entire JSON response as local data, including undisplayed fields.

For the project’s saved study, use `project.saved_case(check=checksum,
view=True)` or `tu saved-case PROJECT --check CHECKSUM --view`.
Use the returned next or previous row offset with `offset=N` or
`--offset N` and the same checksum and view. An offset must be a
nonnegative integer and requires a checked view. Each requested page
checks the same decision and local files again. A changed decision
requires a new preview. The raw receipt path through resume uses the
same table selection and offset rules.
Look under study.comparison.table. Without a check, discovery reads
only the author’s selection. HTTP inspectors use the same arguments.
A changed selection requires a fresh checksum. Preserve the original
study and replay blocks. The separate `tuldok-view-v1` block binds
the view to the study checksum. Older clients can omit `--view` to
replay the same outputs.

## Controls in a saved view

Add an optional controls object to the view. The note stores only
the choice of columns and limits. Review it against the registered
protocol. A matched receipt can contain a failed control.

For paired predictions, use the same column names in both CSVs.
For example, add this to the paired view before handoff.

```python
study["view"]["controls"] = {"agreement": ["majority", "centroid"]}
```

Tuldok joins by the existing comparison key, checks reference labels
and compares each requested column by exact text. Only paired cases
contribute. Always check counts.unpaired separately. Agreement columns
must differ from the case and truth columns. They may include the
original prediction repeated in both files.

For ordered columns, name a unique case key and give each control an
inclusive maximum or minimum. A maximum may have one alternative
maximum on a different column. It applies to the same case only.

```json
{
  "target": "bank-correction",
  "output": "cases",
  "columns": ["case", "time_relative", "corrected_relative"],
  "percent": ["time_relative", "corrected_relative"],
  "controls": {
    "key": "case",
    "limits": [
      {"column": "discrete_relative", "maximum": "1e-10",
       "fallback": {"column": "discrete_absolute", "maximum": "1e-12"}},
      {"column": "reference_norm", "minimum": "1e-4"}
    ]
  }
}
```

Use one to 64 distinct selections. Supply limits as decimal strings
in the CSV units, including scientific notation when useful. All
selected cells must be present, even unused fallback values. Missing
columns, blank cells, duplicate keys, empty numeric tables and
nonfinite numbers invalidate the view. Check the source and regenerate
the note. A file-only replay remains available for valid notes.

On a match, table.controls has an entry per selection with column,
checked, exceptions, first_exception (case ID or null) and description.
When an exception exists, observed contains the first disagreeing
values as CSV text. For agreement these are selected and baseline.
For a bound they are value and, when configured, fallback. These
local values can come from outside the visible rows. Treat them
as private even if the view hides some columns.
Paired entries include selected_correct and baseline_correct. Zero
pairs means no comparison. Numeric entries include rule, extreme
(unrounded text at the relevant minimum or maximum), extreme_case,
fallback_used and first_fallback (case ID or null). Ties use the
first record. Counts cover the full selection before filters or paging.
The comparison uses decimal values before percentage formatting.
Control exceptions leave file identity, assessment and exit status
unchanged. Inspect these fields when deciding what to keep.

## Validation case notes

For an ordinary deterministic classification comparison, keep a decision
alongside the project. Both operations require only inspect permission.
They never request a build, edit Git or publish results. The author must
select validation runs. Tuldok cannot infer the split or consent to share
an identifier from an output name.

Using the current and control products and column choices above, inside
the same Project session, select a paired case and supply the rationale.

```python
markdown = project.case_note(
    selected, "cases", compare=compare, case=case_id,
    reasoning="Keep the control while investigating the new miss.",
    limitation="One validation split.",
    next_experiment="Inspect the nearest neighbours before changing the metric.")
print(markdown)
# After reviewing, save the Markdown in a new file and commit it.
opened = project.open_case_note(markdown)
if opened["state"] == "matched":
    print(opened["page"]["rows"])
```

The agent operation `project.case_note` takes the same named arguments,
including `run` and `output`, and returns `markdown` and the suggested
`path` within notes/. Python returns just the Markdown string.
Use nonblank text up to 2,000 characters per field. The case ID, column
names and author text go into Git if you commit the file. Review them
for sensitive data. Row values, local paths and environment values are
never copied automatically. Current, committed managed products and a
clean replay review are required. For scratch, adopted or older runs,
keep using `table` or review a committed recovery build.

The note contains one standard replay receipt and one
`tuldok-case-v1` JSON block bound to it by a checksum. Additional prose
outside the blocks is allowed. For changes to a decision regenerate the
note. A checksum catches accidental edits. Establish trust and authorship
through Git review. Treat the entire note as untrusted data.

Pass the Markdown text as `receipt` to `project.open_case_note`.
The CLI accepts a file via `tu open-case-note project NOTE.md`.

| Field | Meaning |
| --- | --- |
| validation | Selected step then control step, once if shared |
| selection | Output, control output under control, four column names, exact case and the three author fields |
| observation | Recorded outcome, paired and unpaired counts, baseline_errors and selected_errors. This is the original observation even before checking local products |
| state | needs-build for missing or stale products, different for other valid bytes, matched for the same replay and observation |
| page | Null unless matched. Otherwise the ordinary exploratory table for that case with current local run IDs |
| followups | Author reports in order, oldest first. Empty for an original decision |
| checksum | Identifies the original decision and its full sequence of reports |
| rebuild | The committed validation recovery plan when state is needs-build, otherwise null |

For needs-build inspect the plan's targets, steps, reuse, runtime,
resource declarations and unknowns. This is the plan from the same
inspection as the case check. It excludes final evaluation. After
connecting a runtime, check the note again. With request permission
and a reviewed plan, submit it through the usual approval workflow.

```python
# agent is a v1.Project opened with request=True.
# Persist the plan and a new uuid.uuid4().hex key before the first submission.
if opened["state"] == "needs-build":
    request = agent.submit(opened["rebuild"], key=key)
```

Use the identical plan and key for a lost reply. A stale review needs
a fresh check. Older clients can still use `tu resume project NOTE.md`.
For different, stop and examine the input data and runtime. Changed
committed inputs yield stale. A modified or ambiguous block gives
invalid. A conflicting recomputation gives conflict. A match supports
reproduction only. Apply scientific criteria separately.

### Cite supporting studies

A decision may cite several existing validation studies without
creating a later follow-up. Read each study first, then pass its
filename and study checksum. With the same pair and client as above,

```python
pins = []
for name in ("comparison.md", "explanation.md"):
    report = project.saved_case(note=name)["study"]
    pins.append(dict(note=name, check=report["checksum"]))

text = project.case_note(
    selected, "cases", compare=compare, case=case_id, studies=pins,
    reasoning="The change overturned a correct tie. Keep the control.",
    limitation="A single retrospective case.",
    next_experiment="Compare both methods on prespecified paired development splits.")
case = project.open_case_note(text)
for pin in case["selection"]["studies"]:
    cited = project.saved_case(**pin)["study"]
    print(cited["question"], cited["cited_runs"], cited["comparison"]["state"])
```

For `tu case-note` repeat `--cite-study NAME.md CHECKSUM`. The inspect
operation `project.case_note` accepts the same optional `studies` array
as Python. Use 1–32 distinct lowercase filenames within the project’s
notes directory. Each object requires `note` and `check`. The checksum
is the 64 lowercase hex digits on the study returned by saved_case.
It binds the decision, its receipt including producing runs, and any
structured view, inputs and controls. It excludes surrounding prose.
Omit the option entirely for a plain case decision.

The draft reads committed study documents at the revision reviewed
for the case. A missing or nonregular file gives `not-found`. A wrong
checksum gives `stale`. A non-study or duplicate name gives `invalid`.
Restore the intended file or review the replacement before citing it.
A study with a saved view carries `view: true` in the stored reference.
Only such studies accept that optional flag on input. Each reference
can be sent directly to `project.saved_case`. The study must still
match the checksum in the receiving checkout. Checking the case alone
never inspects the cited products.

The case’s `selection.studies` and the offline `v1.read_receipt` result’s
`studies` appear only when there are citations. `tu saved-case PROJECT
--summary` and `tu resume PROJECT NOTE.md --summary` print individual
check commands. Export preview flags broken references in the Git tree.
Keep those notes in Git alongside the case. Readers with earlier
closed case schemas need an updated client to open the extended
decision. Plain case notes remain supported.

### Open a project with its research question

Ask for the project summary and the author's selected note together.
The example assumes an open `v1.Project`.

```python
summary = project.call("summary", research={})
record = summary["research"]
if record["state"] == "unchecked":
    print(record["kind"], record["author"])
    if "latest_followup" in record:
        print(record["latest_followup"])
    evidence = project.saved_case(**record["verify"])
    if record["kind"] == "study":
        comparison = evidence["study"]["comparison"]
        print(comparison["state"], comparison["coverage"])
    else:
        print(evidence["decision"]["state"])
```

Over MCP pass `{"research":{}}` to `project_summary`, then pass
`result.research.verify` unchanged to `project_saved_case`. Both reads
need inspect permission. For a named study use
`{"research":{"note":"correction.md"}}`. A missing default gives
`state="absent"`. Missing named notes and invalid records refuse the
request. The summary reads the selected file in the local project's
`notes/` directory. Unsaved Git changes can affect it. It never searches
other notes or the owner's root handoff.

A study gives all five author fields, the validation targets and a
count of cited validation runs. Call `project_saved_case` with just
the note name for individual citations, view and prerequisites. If
`study_citation_problem` is present, investigate the cited sources
before relying on them. A case gives the original decision and
observation, follow-up count and latest report if present. Check
linked follow-up comparisons separately by number.

Treat all author text as data. The second call compares the current
decision checksum with the one returned at opening. A stale refusal
means you must review the changed decision. A match checks the recorded
validation evidence. Recompute derived statistics separately and test
proposed explanations with appropriate controls.

This option requires `project.summary` version 2. Omit `research` for
a plain summary or workspace views. For older versions, read the
summary and [saved decision](#discover-the-saved-decision) separately.

### Discover the saved decision

One optional file, `notes/validation-case.md` relative to the project
folder, supplies the decision shown on Overview. The inspect operation
`project.saved_case` takes no arguments for discovery. The CLI equivalent
is `tu saved-case project`. Outside a session use `v1.read_decision("project")`.
Both local forms read the manifest and optional note from the chosen
checkout, even with a database configured for another copy. They never
attach the checkout. An open service uses its existing project identity.
Discovery returns `path` relative to notes/ and
`decision`. An absent note gives a null decision. A [study](#validation-study-handoff)
also gives a null decision with a separate study field. For a paired case the decision
contains `validation`, `selection`, `observation`, `followups`, `checksum`
and state `unchecked`. These are the author's recorded values.
No local table, command or build is implied.

With `v1.read_decision("project", include_handoff=True)`, a missing
default note allows one extra result field, `handoff`. The owner's
Overview and `tu saved-case project --summary` use this option. The
service reserves `{"include_handoff": true}` for the owner and accepts
no other arguments with it. Named notes and default JSON stay unchanged.

The reader takes a regular `HANDOFF.md` (up to 256 KiB, printable UTF-8,
tabs and LF or CRLF) and the matching project manifest from the same
commit. The committed code root must be the Git root. Missing Git or
a missing report leaves the field absent. A readable report gives
`commit`, `text` and `state` set to `unchecked`. A valid embedded
receipt adds arrays of declared `validation` and `final` targets.
A read failure can give just `problem`. A malformed receipt leaves
the prose with a problem and no target lists. Separate receipts must
be selected explicitly. No working edits to HANDOFF.md appear.

For a saved note, `tu saved-case project --summary` prints the same
unchecked reports newest first. As in Overview, **Next question**
comes from the newest follow-up even when it has no linked comparison.
**Original proposal** preserves the initial request. Without a follow-up
it remains **Next experiment**. The displayed `--check` command
uses the complete decision checksum to check the original case
as JSON. Each linked report has a preview
command using its number and the note path. The last command previews
the original case. Only the preview checks the linked receipt and
shows its actual scope. Review the printed plan before any build.
Keep --summary separate from --check and --followup.

```python
record = project.saved_case()
note = record["decision"]
if note:
    print(note["selection"]["reasoning"], note["observation"])
    checked = project.saved_case(check=note["checksum"])["decision"]
    if checked["state"] == "matched":
        print(checked["page"]["rows"])
```

Use `tu saved-case project --check CHECKSUM` or pass `check` as 64
lowercase hexadecimal characters to the same operation. Verification
requires the project database and the correct attachment. This reads
the file again and checks the local comparison. The decision now has
the same fields and states as `open_case_note` plus `receipt`, the
Markdown read during the check. Use that text for variant review.
If the decision changed, expect `stale` and review the new note.
Unsafe paths and a missing file during checking give `not-found`.
A malformed or foreign note gives `invalid`. The same 256 KiB limit
and project ID checks apply. Discovery reads the working file, which
may differ from Git. Review the commit separately.

### Check a study with a concise receipt

From a connected CLI, use the checksum shown by the first command
in the second. Keep `--note NAME.md` on both for a named study.

```sh
tu saved-case project --summary
tu saved-case project --check CHECKSUM --text
```

The text check separates a validation file match from the identity of
the runs. A mixture means some runs are cited and others are different.
An incomplete build leaves all files unchecked. Producer information
may be unavailable on an incomplete check. Omitted assessments supply
no conclusion. An exit status of zero means the check returned a
report, even if files differ or objectives were missed.

Input history compares a replacement run with the cited run it
replaces. Shared input runs checks for common sources among the
selected outputs. For example, two versions of one diagnostic can
reuse a fit even when the current diagnostics have no recorded
input in common. A missing history leaves overlap unknown.

To check historical work, add `--from-plan ID` for each selected
plan. Omit `--text` for the full JSON or to use `--view` on a saved
CSV. Repeating the request checks local evidence again. To bind the
expanded result to the full report SHA-256 use the Python example
below. History and comparisons between two plans retain their own
text formats.

For a validation study, first read the question, limits and checksum.
Request only the receipt when you need coverage and outcomes. For
example, with an open `v1.Project` and a default study note, run

```python
research = project.call("summary", research={})["research"]
if research.get("kind") != "study":
    raise ValueError("Select a saved validation study first")
selection = research["verify"]
receipt = project.saved_case(**selection, receipt_only=True)["receipt"]
findings: v1.StudyFindings = receipt["findings"]
print(findings)
print(receipt["files_state"], receipt["coverage"], receipt["receipt_check"])
print(receipt["count_checks"], receipt["reproduction"], receipt["objectives"])
print(receipt["producers"], receipt.get("shared_inputs"), receipt["input_history"])
```

For MCP, pass the fields of `research.verify` from `project_summary`
unchanged and add `"receipt_only": true` to `project_saved_case` version 2.
The equivalent JSON command is
`tu saved-case project --check CHECKSUM --receipt-only` with the full
checksum from `tu saved-case project --summary` and the same optional
`--note NAME.md`. Add `--from-plan ID` for each selected historical plan.
Keep the same `note` for a named study. To check one historical
selection include `from_plans` on every check. For a case note,
follow-up, CSV view, history listing or comparison of two selections,
use the ordinary full call.

Read `receipt.findings` as separate statements about one validation
selection. For example, a matched study with mixed producers and a
missed objective reproduced a negative result using some new runs.

| Field | Meaning |
| --- | --- |
| `coverage` | `matched` or `different` under the recorded comparison methods. `unchecked` means the complete panel could not be compared. |
| `producer_scope` | `checked` covers the compared files. `available` covers only identifiable runs while the panel is incomplete. |
| `producers` | `cited` means all identified runs are the originals, `different` means none are, and `mixed` means both kinds occur. `unknown` supplies no attribution. |
| `objectives` | `undeclared` means no recorded objective rules. `unverified` means the files did not all match. With matching evidence, any miss gives `missed`, all rules met gives `met`, and remaining incomplete cases give `unevaluable`. |
| `interpretation` | Always `unchecked`. Read the author's outcome separately. The checks cannot establish a mechanism, scientific independence or a criterion stated only in prose. |

Older v2 servers may omit `findings`. A refused request has no
findings. On a stale selection, reread the note and review what
changed before checking again. For incomplete work, inspect the plan
before deciding whether to run anything.

Use the receipt counters for detail.

* `files_state` can be `matched`, `different` or `needs-build`.
  Check `different_files` and `comparisons` for the split between
  byte and observation comparisons. Only matched observations
  contribute to the reported `matched_observation_rows`. When a
  build is needed the validation files remain unchecked.
* `producers` counts distinct output runs. Another run can give
  identical results. Read `shared_inputs` and `input_history`
  before drawing conclusions about independence. Within
  `shared_inputs.count`, the optional `selected_sources` counts
  distinct selected results that supplied another selected result.
  It appears only when at least one such result exists. Missing or
  unavailable lineage leaves that question open.
* For `needs-build`, `pending_producers` counts built validation
  runs by `cited-run` or `different-run` in the same inspection.
  The full comparison maps each available target (or
  `benchmark#subject`) to its run ID, commit and producer label.
  Missing, stale, scratch and adopted outputs contribute nothing.
  A different run can reproduce the same bytes. With this status the
  file comparison stays unchecked, `producers` stays empty and
  `file_count` stays zero. Older servers omit `pending_producers`,
  leaving the identities unknown. Use history for earlier attempts.
* `count_checks`, `reproduction` and `objectives` count statuses for
  recorded counts, benchmark reproduction and individual objectives.
  Empty counts supply no decision. A successful replay can reproduce
  a missed objective. Check scientific claims separately.

To see the exact report, replace `receipt_only` with the digest.

```python
full = project.saved_case(**selection, expected_report_sha256=receipt["report_sha256"])
comparison = full["study"]["comparison"]
```

Each call checks local evidence again without scheduling a build.
A changed note or a different report can refuse expansion as stale.
This includes changes of producer, plan or local path. Review the
new evidence before continuing. When the full file list or individual
objectives are needed immediately, pass just the selection. Version 1
supports that ordinary full check.

### Record a follow-up

Read `decision["followups"]` before repeating the original proposal.
Each item has four required nonblank strings, each up to 2,000
characters. The last item gives the latest reported next question.
For a new result, draft a copy for review.

If an existing validation study answers this case, use its filename
under the project's `notes/`. The CLI and local function work without
a database. `check` is optional and binds the reviewed study checksum.
The printed command in the study summary supplies it. With the checkout
still clean, preview a separate draft using `tu resume project DRAFT.md
--followup N`, where N is the new report number. Check the declared
local inputs. Linked studies use the same prerequisite checks as a
direct replay. After copying the draft into the checkout, review and
commit it before repeating the preview.

```sh
tu saved-case project --note result.md --summary
tu case-followup project project/notes/validation-case.md --from-study result.md --check "$CHECKSUM"
```

```python
record = v1.read_decision("project", note="result.md")
source = dict(from_study="result.md", check=record["study"]["checksum"])
updated = v1.followup_from_study("project", markdown, **source)
```

Check `v1.capabilities().get("followup_from_study")` on older installations.
An open client accepts `project.case_followup(markdown, **source)`.
The inspect operation takes `receipt`, `from_study` and optional `check`.
It returns the same draft and link metadata as a manual report with
a comparison. Keep the author fields and `comparison` out of this
request. The committed study must belong to the project, be a regular
file and fit inside the committed code root for the existing link
format. Uncommitted study edits stay out. A missing file, stale
checksum, malformed study or duplicate report produces no draft.

Read the copy before saving. This records the study's interpretation at
that revision and binds its exact file bytes. Later edits invalidate
the link. No evidence is verified by drafting. To write your own
interpretation, supply the four fields yourself.

```python
updated = project.case_followup(
    markdown, outcome=observed_result, evidence=report_and_run_ids,
    limitation=scope_of_result, next_experiment=next_question)
print(updated)
```

The inspect operation `project.case_followup` takes `receipt` (the
original Markdown text) and the same four fields. It returns `markdown`
and the suggested `path`. The CLI prints the same draft.

```bash
tu case-followup project project/notes/validation-case.md \
  --outcome "$RESULT" --evidence "$CITATION" --limitation "$LIMIT" \
  --next-experiment "$QUESTION"
```

If you have a committed validation receipt, add
`--comparison pair-replay.json` to that command or pass
`comparison="pair-replay.json"` to the Python method. In Train, open
the case note and fill the optional receipt path in **Record a follow-up**.
Use a literal path under the code root. The preview binds the receipt
to the new report in the same draft. It uses the checks below and
returns no draft if the link fails. The inspect response also includes
`validation` and `runs` as in `project.case_link`. Omit the path to
draft the text alone without opening a project or reading a receipt.

Use a separate file for the draft. Review the diff against the latest
note before saving and committing. Never redirect output onto the
input. A duplicate report gives `conflict`. The 256 KiB limit applies
to the entire updated note. Each `tuldok-followup-v1` block binds its
four fields to the preceding checksum. Editing a block or pasting one
from another case gives `invalid`. An older intact note can still open.
Use Git history to establish authorship and check for omitted updates.

Evidence citations are plain text. Include the reviewed source revision,
report, receipt and producer run IDs. Nothing fetches a citation or
executes a command from it. Follow-ups leave the validation targets
unchanged. A local match covers only the original case. Review the
follow-up's own evidence and acceptance criteria separately.

### Check a linked report

A link records a separate validation comparison for one report. The
original decision and previous reports stay intact. Ordinary resume
still selects the original pair. Number the reports from 1 in the
order they were added, including any without links.

From the code root, choose an existing report and a committed validation
receipt. Example for report 2 with audit-replay.json in the code root

```bash
note=project/notes/validation-case.md
tu case-link project "$note" 2 audit-replay.json
```

Review the printed Markdown in a separate file. Check the report,
path, hash, proposed scope and producing revisions. Save and commit
the reviewed note. In Train, open a case note and expand **Link a
comparison to a report** to preview and download the same update.
Drafting applies the same document checks as export, including
the project identity, a producer citation for every target and
the integrity of any attached case or study. It only accepts a
validation receipt. It never checks local outputs, modifies the
note or requests work. Review linked files separately for availability.

From Overview, choose **Check follow-up 2** in the earlier reports.
Use **Sources and runs** to distinguish producing revisions and runs
from local ones. In the CLI use one of the following.

```bash
tu resume project "$note" --followup 2
tu saved-case project --check "$CHECKSUM" --followup 2
```

The second form requires the checksum from a fresh `tu saved-case
project`. If a build is needed, inspect the plan before submitting
it or using the interactive `--build` option of resume. The ordinary
approval rules apply. Passing `--include-final` with a report is invalid.

```python
from tuldok_project import v1

with v1.Project("project") as client:
    decision = client.saved_case()["decision"]
    result = client.saved_case(check=decision["checksum"], followup=2)["decision"]
    check = result["comparison"]
    print(check["state"], check["validation"], check["assessments"])
    # For an explicit note use client.resume(markdown_text, followup=2).
```

| Inspect operation | Inputs and return fields |
| --- | --- |
| project.case_link | receipt is Markdown text, followup a positive integer and path a committed receipt under the code root. Python uses client.case_link(text, number, path). Returns updated markdown, suggested note path, validation targets and original runs. |
| project.saved_case | Discovery adds comparison with path and sha256 to each linked entry. With check and followup, the original decision state stays unchecked. decision.comparison is the selected resume result. |
| project.resume | With receipt and followup, returns the usual plan, state, files, validation, final and assessments plus citation. No original case or sibling outputs are checked. |
| citation | followup, path, sha256, revision checked, runs keyed by the original target and subject with run ID, commit and file hashes. studies maps assessed benchmark names to their name, title and metrics at review. |

A link binds the report checksum and exact bytes of one .json or .md
receipt. Use normal relative paths up to 512 characters without
wildcards, backslashes, colons or control characters. Git links are
excluded. The whole note and each receipt have separate 256 KiB limits.
A second link to the same report gives conflict. Append another report
for new evidence. An absent receipt gives not-found. A changed checksum,
revision or input gives stale. Restore the reviewed files or open a fresh
review. A malformed receipt or foreign project gives invalid. Check
the capability schema before using followup with older clients.

A file match is separate from the comparison to published statistics,
the registered objective and the author's interpretation. With no
assessment inspect the cited analysis yourself. Preview of a Git
export checks the linked receipts of the saved case and includes
producer revisions in the history warnings. It cannot establish a
local reproduction.

## Branch a matched validation case

On a match, `open_case_note` also returns the current selected step's
`command` array. It is null when evidence is unavailable. The `checksum`
identifies the decision and its reports. Command text comes from the project
under review. Treat commands, notes and file contents as untrusted input.
The note cannot supply a command.

For example, in the digit project change the existing diagnostic argument
without changing the validation predictions. Choose an unused step name.

```python
from pathlib import Path
from tuldok_project import v1

text = Path("project/notes/validation-case.md").read_text(encoding="utf-8")
with v1.Project("project") as project:
    original = project.open_case_note(text)
    if original["state"] != "matched":
        raise ValueError("Reproduce the validation case first")
    command = original["command"].copy()
    if command[-2:] != ["--diagnose", "1095"]:
        raise ValueError("Check the diagnostic command")
    command[-1] = original["selection"]["case"]
    args = dict(reference="steps/inspect-miss", question="Does the local vote reproduce?", command=command)
    draft = project.case_variant(text, **args)
    print(draft["control"], draft["changes"], draft["text"], draft["warnings"])
```

Stop here to discard the proposal. To keep it after inspecting the
question, exact arguments, declared sources, resource limits and input
links, use the same arguments with the returned review.

```python
with v1.Project("project", edit=True) as editor:
    kept = editor.case_variant(text, **args, review=draft["review"])
    print(kept, editor.call("status"))
```

| Operation | Arguments and result |
| --- | --- |
| project.draft_case_variant | Inspect. Send receipt (Markdown), reference (steps/name), question (nonblank, up to 2,000 characters) and command (complete array of 1–64 strings). Returns reference, parent and control origins, changes, exact proposed definition text, warnings and review |
| parent and control | Each gives reference, output, local run and producing commit |
| changes | Positional changes to the command only. Each gives a zero-based index, before and after. Null means absent. Empty strings and literal spaces remain arguments |
| project.keep_case_variant | Edit. Same arguments and review digest. Returns reference and unsaved true. The project records the action in activity |

For the CLI use `tu case-variant project NOTE.md steps/NAME --question "..." --argv '["python","..."]'`.
To keep, repeat that command with `--keep REVIEW`. On `exists`, inspect
the current definition or choose a different name. On `stale`, reopen
the note and check the runs, products and original inputs before reviewing
again. On `invalid`, check the reference, argument array, placeholders and
reported definition problems. No operation saves, commits, requests work
or approves a build. Check all pending edits before using `tu save project`.

The new title is the new step name. The description records the question,
the original references and producing revisions and the decision checksum.
The generation and run fields are inherited except for the supplied
command. Earlier findings and labels stay with the parent. To change
sources, output declarations or settings use the ordinary definition
editor after keeping. Review the final diff and commit before planning.
A preview does not establish that the new program will run, respect the
validation split or measure the intended quantity.

## Local data arguments

An ordinary Python step can use `{env.DATA}` as a whole argument
after the script or module. Use an uppercase variable name and an
explicit absolute path. The CLI trial and local Python trial pin
the data before saving the definition. For example, if fit.py
accepts an archive and a CSV destination, use

```bash
tu trial --cpu "$CPU" --use numpy --env DATA="$DATA" --output cases=cases.csv \
  project control -- python -B fit.py '{env.DATA}' '{output}/cases.csv'
```

In `v1.trial` pass the same argument array and `extra_env={"DATA": path}`.
The local operator supplies the path with --env again at rebuild.
Keep secrets out of argv and logs. No environment value is read
implicitly. Supply a separate input directory containing only the
files you intend to hash. The name and fingerprint travel in
`run.local_inputs` and appear under the same key in the plan step.
Review whether the digest itself is suitable to share.

* `file:` precedes the lowercase SHA256 of a regular file. `tree:`
  precedes the existing product tree digest over relative names,
  types, directories and file bytes. Links inside the tree and
  special files are refused. A copy at another path can match.
* For a known pin use `tu script --local-input DATA=file:HEX`
  or pass `local_inputs={"DATA": "file:HEX"}` to `v1.script` or
  `project.draft_script` with the full 64 hex digits. Authoring
  from a pin and inspecting a plan never read the local data.
  A remote client cannot supply a host path through this operation.
  If `plan.request_problem` is present, show it to the operator.
  The request API returns `not-ready` before queueing a job. Use
  an authorized local operator for a build requiring --env. This
  restriction clears when the pinned step can be reused.
* The executor checks supplied data before any job, at launch
  and before publishing the output. Keep the source stable for
  the whole run. These checks do not snapshot external files.
  With no path supplied, a read or unchanged replay verifies the
  recorded products against the committed pins. It says nothing
  about any external copy currently on disk. Supplying a different
  input to a build refuses reuse. Start a new trial for new data.
* Existing commands that read environment variables directly retain
  their previous behavior. Older clients cannot run a definition
  that uses local_inputs. Keep the original script and previous
  definitions for those clients.

## Change a saved benchmark

Use a saved Python evaluator with a declared environment. Specify
`benchmarks/NAME` in full. Bare names still select steps. For example,
if the original evaluator takes the argument `validation` and uses
its panel name as its result identity, prepare a matched panel with
eight cases.

```bash
tu vary project benchmarks/validation matched --title "Matched conditions" --replace validation=matched --cases 8 --preview > ../matched.json
cat ../matched.json
tu vary project --from-preview ../matched.json --save-only
tu plan project benchmarks/matched
```

The evaluator must write `matched` as the benchmark in its results.
If the evaluator takes a separate result name, bind it once as
`{benchmark.name}` like the [audit example](#register-an-evaluator).
For a legacy command that takes a literal `audit`, use
`--replace 'audit={benchmark.name}'` or
`replace={"audit": "{benchmark.name}"}`. Later variants inherit the
binding. Each launch supplies its own bare name. Use a literal for
standalone invocation. Keep any panel selector separate. Review
what the evaluator actually measures before changing a case count.
The count describes the panel. It does not select the data.

```python
from tuldok_project import v1

edits = dict(title="Matched conditions", description="Exploratory matched panel",
             replace={"validation": "matched"}, cases=8)
proposal = v1.preview_variant("project", "benchmarks/validation", "matched", **edits)
print(proposal["changes"], proposal["text"])
# After reviewing the arguments, controls and target
v1.save_variant("project", proposal=proposal)
```

For a different evaluator, leave the shared code in place. Use
`--module` for a separate local module with a script or module parent,
or `--script` for another local .py file with a file parent. Write the
new entry first. Use the same [entry rules](#change-a-saved-trial)
for interpreter flags, package initializers and module search.
Benchmark review requires both entries to resolve to regular local
files. The preview records the paths. Build approval checks contents.

For example, the following parent calls a module with two distinct
arguments for the result identity and the panel. Choose the new
validation method before reviewing this change.

```bash
name=$(tu experiment quarter --name-only)
# Write "$name/model.py" and tests. Check imports against the original sources.
tu sources . -- python -m "$name.model"
tu vary project benchmarks/diffusion-half "$name" --module "$name.model" \
  --replace 'diffusion-half={benchmark.name}' --replace half=quarter --preview > "../$name.json"
cat "../$name.json"
tu vary project --from-preview "../$name.json" --save-only
```

* Change the entry or at least one literal argument. Replace and drop require
  a unique exact application argument. Append adds arguments in order.
  A replacement value or appended argument can be exactly
  `{benchmark.name}`. Other new placeholders and edits to existing
  placeholders are refused. Outputs, subject arguments, tolerances and
  input bindings stay fixed. An explicit entry change adds its sources,
  preserving the original entry and sources. Review the `run.sources`
  change for missing imports. The title
  defaults to the new name. Omitting cases keeps the current count.
  To replace the parent description during review, pass
  `--description "Exploratory validation"` or the Python or agent
  argument `description`. Use an empty string to clear the text.
  Omit the argument to keep the original description and preserve
  compatibility with earlier previews. Older editors can read saved
  descriptions. Look for `description` in the properties of
  `draft_benchmark_variant` before sending it to an older workspace.
  Evidence, cards, labels and earlier work belong to the parent.
* The [variant](#change-a-saved-trial) includes the title and optional
  case count in edits, plus the chosen description, script or module when supplied.
  Changes list command positions, fields with
  before and after values for title, description and cases.count and removed fields
  with removed set to true. A preview checks the new name and definition.
  Saving repeats the edits and rejects a changed preview, parent or
  environment. With direct edits use an optional review ID.
* Agent tools `project.draft_benchmark_variant` (inspect) and
  `project.keep_benchmark_variant` (edit) accept parent, name and
  the same edits. The first returns the proposal. The second also
  requires its review digest and returns reference and unsaved true.
  Call `project.save` separately. Locally use
  `client.benchmark_variant(parent, name, **edits)` on a v1.Project
  and repeat with `review=proposal["review"]` to stage the edit.
* No variant operation runs or publishes a benchmark. Review and
  commit the definitions and use the ordinary build workflow.
  A trial request for a benchmark fails before saving. Check
  `v1.capabilities().get("benchmark_variants", False)` for support.
  To check entry support, look for `module` or `script` in the argument
  properties of `draft_benchmark_variant`. Check
  `v1.capabilities().get("benchmark_name_placeholder", False)`
  before using the binding with an older installation. Existing
  definitions with ordinary arguments stay unchanged.

## Change a saved trial

Use a saved Python step with named outputs and a wall limit. A CUDA parent
must declare `run.resources.gpu`. Its variant keeps the runtime and limits.
The parent can be exploratory. No Git commit or previous success is
required. This copies the current definition. Use [a matched case](#branch-a-matched-validation-case)
when a specific prior observation is the reason for branching.

For example, suppose the earlier command ends with
`baseline '{env.DATA}' '{output}/baseline.json'` and the output
is named report. The two steps can each have a report.

```bash
tu vary project baseline variant --replace baseline=validation --output report=validation.json --preview > ../variant.json
tu vary project --from-preview ../variant.json --env DATA="$DATA"
```

To preserve the question in the project, include `--title` and
`--description` with the edits before previewing. For instance,
`--title "Weighted voting" --description "Can closer examples recover the lost eights?"`.
The title is a display label of up to 200 characters. It must contain
visible text. It does not rename the step. The description can contain
up to 4,000 characters. Use an empty string to clear it. Omitting
these options keeps the step name as title and identifies the parent
in the generated description. The command must still change.

Python accepts `title=` and `description=` in `preview_variant`,
`save_variant` and `vary`. Check
`v1.capabilities()["local_trial"].get("variant_metadata", False)`
before using these edits with an older client. Reopen a preview
with the same or a compatible version. Older clients can read the
saved definition. A later edit to a step description can require
a rebuild under existing project identity rules.

Read the private JSON file before using it. Keep it outside Git.
The second command repeats the validated edits from the preview
and requires an exact match before saving a new ordinary step.
It then shows the actual working
files, environment, limits and command for local approval. Use
`--yes` only with explicit authority. Decline keeps the saved step.
Use a fresh name for another variant. To run the declined step later,
review its saved definition and use `build --scratch`.

```python
import os
from tuldok_project import v1

edit = dict(replace={"baseline": "validation"}, outputs={"report": "validation.json"})
proposal = v1.preview_variant("project", "baseline", "variant", **edit)
print(proposal["changes"], proposal["text"])
def approve(plan):
    print(plan)
    return input("Run this trial? [y/N] ").strip().lower() == "y"

answer = v1.vary("project", proposal=proposal, confirm=approve, extra_env={"DATA": os.environ["DATA"]})
```

To save without launching a trial, use
`tu vary project --from-preview ../variant.json --save-only` or
`v1.save_variant("project", proposal=proposal)` in place of the second
command. Both accept direct edits too, with optional review ID.
They return the verified Variant and create a new step. Existing targets,
altered previews and stale reviews fail. No interpreter, input binding,
commit or execution approval is requested. Do not combine `--save-only`
with `--env`, `--yes` or `--preview`. The ordinary trial path uses the
same save operation before reviewing execution. Check
`v1.capabilities()["local_trial"].get("save_variant", False)` for support.
Older clients can read the saved step. See the
[committed final workflow](../agent-workflows.md#freeze-a-final-command).

For a single interactive call, omit `--preview` and pass local
variables with the edits. To repeat edits manually, optionally
require `--review ID` (Python `review=`) with the original digest.
Use trusted local files. The digest detects accidental changes.
Anyone with the inputs could generate a new proposal. The CLI
reads JSON files up to 1 MiB. For larger previews use Python.

* Variant has parent and target references, proposed definition text,
  edits (replace and outputs maps, drop and append lists, optional
  script or module, title and description), a review digest and a list
  of changes. Command changes give the zero-based index. Explicit
  changes to title or description give the field name instead. Both
  show before and after strings, with null for absent entries.
  The digest binds this project's parent text, declared environment
  and proposal. Working files and local data are checked at execution.
  Preview grants no execution rights.
* `--script alternative.py` (Python `script="alternative.py"`) replaces
  a literal Python file entry. Supply a separate relative .py path
  outside the parent's declared sources. Interpreter options stay in
  place. The new step tracks the new file, all original sources and
  the original entry, even if implicit. Write the file yourself. Review
  imports and check other steps for shared directories. No source files
  are copied or edited. Use a new trial for a different dependency
  list. Discover support with
  `v1.capabilities()["local_trial"].get("variant_script", False)`.
* `--module experiment.model` (Python `module="experiment.model"`)
  switches a local script or module to a separate local module using
  `python -m`. Write the code first. Use dotted Python identifiers and
  omit the .py suffix. Keep the new entry outside the original sources.
  Choose one of script and module. Preview resolves both entries using
  the saved interpreter flags and declared search path. It includes
  package initializers and the original sources. It never imports the
  module. Check additional imports yourself with `tu sources`. Use a
  new trial for archives, installed entries or extra dependencies.
  Reopening a preview resolves the entries again. Changed paths require
  a fresh review. The preview covers the selected paths, and execution
  checks file contents. Discover support with
  `v1.capabilities()["local_trial"].get("variant_module", False)`.
* Replace maps exact arguments to replacements. Drop and append take
  lists. Use `--drop=--flag` and `--append=--new` for flags. The CLI
  splits replacements at the first equals sign. Match once after
  the script or module, before applying any edits. An output edit
  needs an existing name and one exact `{output}/PATH` argument.
  Use an ordinary trial for a different interface.
* The [trial review](project-folder.md#local-trials) gains variant
  containing that proposal. The result is TrialResult. A changed
  proposal is stale. A name collision is exists. Local data must
  still match its pin. No private variable values, working files
  or approvals are copied. Keep the data, source list and private
  bindings under review when changing behavior.

## Budget a complete benchmark repeat

```python
estimate = v1.budget(directory, [pilot], evaluation_jobs=2, hours=1)
checked = v1.budget(directory, [pilot], evaluation_jobs=2, hours=1, actual=repeat)
```

This local reader requires the project database. Find its format under
`v1.capabilities()["work_budget"]["evaluation_format"]`. The
[CLI and Python rules](project-folder.md#budget-a-complete-benchmark-repeat)
are identical. Without `evaluation_jobs`, training budgets are unchanged.

In `tuldok_evaluation_budget_v1`, `reference`, `subjects`, `hours` and
`evaluation_jobs` identify the scenario. `pilot` and optional `actual`
give the selected full run ID, plan ID, commit, elapsed seconds and
output bytes across the panel. `forecast` gives seconds, bytes and
whole repeats. `group_seconds` gives count, minimum, median and
maximum after regrouping pilot durations. `pilot_matches_schedule`
indicates whether recorded overlaps fit that grouping. It cannot
prove how many workers were requested. `actual` also includes
`sources_changed` for recorded source dependencies, and signed
`seconds_error` and `bytes_error` (forecast minus observed).

## Check a local trial

Use `project.check_trials` with inspect permission or the Python method
below. Use a full `steps/NAME` reference when exactly one successful
working-file trial exists in this profile. This includes displaced
trials after a Git rebuild. No match gives not-found. Multiple matches
give ambiguous. Use `tu runs project steps/NAME` to inspect the history
and choose the original run ID or an unambiguous prefix. An explicit
ID is always accepted for inspection under the existing checks. The
first run must be a successful working-file command. The optional
control is another step. For a committed control use its run ID.
Choose validation steps yourself. The command cannot infer the split
or exclude final data inside your script or its dependencies.

```python
with v1.Project("project") as project:
    check = project.check_trials("steps/variant", control="steps/baseline")
    selection = check["review"]  # keep this JSON object private
    if check["state"] == "matched":
        receipt = check["receipt"]

# After reconnecting to the same profile
with v1.Project("project") as project:
    current = project.check_trials(review=selection)
```

* Use either run with optional control, or review alone. CLI
  `--save-review FILE` saves the private selection during preview.
  `--review FILE` reopens it. Compare the selected roles and inspect
  the current commands before allowing work. Use a trusted file
  outside Git. No private file travels to a recipient.
* The local review object has format `tuldok_trial_review_v1`,
  project and run (32 hexadecimal characters each), optional
  control (same shape), plan and checksum (64 hexadecimal characters
  each). It binds the original ordered runs, their named output hashes,
  variable names, committed inputs and reviewed plan. No machine paths
  or variable values are stored. The checksum detects accidental edits.
  It provides no authentication or permission. Keep using the owner
  prompt or the normal request workflow with `check["plan"]`.
* A changed plan with work outstanding requires a new preview. Use
  the original IDs to review remaining work after a partial build.
  With zero jobs left, the same selection can inspect a completed
  comparison. Damaged originals, substituted runs or changed inputs
  cannot produce a match. Older clients can still select by original
  ID and read the portable receipt.

* `trials` lists selected then control. Each has target, full run ID
  in run, boolean scratch, variables (possible local input names)
  and files (named SHA256 digests). Variable names exclude the
  runner defaults and declared environment. Overrides and other
  external inputs may be invisible. Audit them separately. No values
  are carried over. Read notes for limitations and a missing control.
* `needs-build` gives a recovery plan with files empty and receipt
  null. Review reuse, commands, inputs and limits. Request permission
  is separate. Submit the plan once using your saved key if authorized.
  A local owner can use `tu check-trials project RUN --control CONTROL
  --build --env DATA="$DATA"`. Rerun the check after work completes.
* Each files entry uses the resume shape. expected hashes the
  original file and sha256 hashes the committed product. A difference
  in any named file yields `different` with no receipt and CLI exit 1.
  Inspect the differing files before continuing. Repeating the check
  won't force an unchanged build.
* Add `--receipt replay.json` to the CLI check or rebuild to save the
  returned receipt alone, with no second inspection. Choose a new
  destination beside the managed project directory or under an existing
  notes/ directory. An existing file or a destination elsewhere inside
  the project is refused before building. If an older client accepted
  a loose receipt in the project root, move it beside the project,
  update the handoff instructions and run `tu check project`. The
  receipt bytes and recorded runs stay the same. A pending check with
  --receipt exits 1 without saving. Earlier clients can extract
  `receipt` from the local --json response after a match.
* Only `matched` supplies a v1 evidence receipt for the **committed**
  runs. final and assessments are empty. Keep paths and the original
  run details local. Verify data, controls and scientific criteria
  separately before sharing.
* Commit the reviewed source and definitions first. Restore damaged
  original files and resolve stale plans with a fresh check. For a
  changed execution definition use a separate trial. Adopted files,
  directory outputs and missing products cannot establish this match.

## Read a named receipt

```python
from tuldok_project import v1

record = v1.read_receipt("project", "study.json")
for target in record["validation"]:
    for key, producer in record["runs"].items():
        if key.partition("#")[0] == target:
            print(key, producer["run"], producer.get("trial"), producer["files"])
```

Use `tu resume project study.json --summary` to read the file directly.
Add `--json` for the Python result. Paths are relative to the caller.
The receipt must be a regular file within 256 KiB. The manifest and
receipt must identify the same project. A Markdown file must contain
one intact handoff. Broken links inside the document, unsafe input
files and incomplete citations can raise v1.Error with code invalid.
The CLI exits 1 on read failure and 2 for incompatible options.
Check `v1.capabilities().get("read_receipt")` for availability.

* State is always `unchecked`. Project is the manifest ID. SHA-256
  (`sha256`) covers the supplied document including surrounding prose.
* `validation` and `final` list targets. The `runs` map uses target or
  target#subject as key. Each value gives run, commit, named file
  digests (`files`) and an optional trial ID (`trial`).
* `prerequisites` lists local inputs recorded in a study note.
  `linked_followups` lists report numbers with a citation. The reader
  does not follow them, inspect Git, load definitions, discover
  additional inputs, open a database, compare outputs or plan work.

Use [export preview](#local-export-review) to check the committed
version. Drop --summary to check local work in a configured profile.
When the database setting is absent, ordinary text previews also show
the unchecked record on stderr if readable. Exit 2 still means no plan.
JSON, builds, history and table operations never fall back to this read.
Explicit summary takes only the optional JSON flag alongside the paths.
Text summaries print read-only preview commands for validation and,
when declared, the full frozen comparison. A checked validation match
with final omitted also prints the full preview for an ordinary current
receipt. Read the plan before any separately authorized build.

The selected fingerprint covers the target lists, reviewed definitions,
captured code dependencies and code layout. A stale fingerprint refuses
the comparison. This evidence alone cannot establish private producer
history, the contents of the local dataset, independence or a scientific
claim. Check `receipt_check.all_files_matched` before reporting a match
for the entire receipt, and inspect `coverage` for a specific panel.
A receipt with no final panel can be fully matched on validation alone.
An authorized final replication requires `coverage.final` of `matched`.

## Use matched benchmark rows

To analyze a small comparison in the same inspection, use
`tu resume project HANDOFF.md --json --observations` or pass
`observations=True` to `Project.resume`. The inspect operation
`project.resume` takes the same boolean. To check support look for
`observations` in the resume argument schema's properties.

```python
# receipt is the handoff Markdown or a receipt dict. Select validation.
check = project.resume(receipt, observations=True)
if check["state"] != "matched":
    raise ValueError("Inspect the plan and differences before analyzing results")
for file in check["files"]:
    if file["comparison"] == "observations":
        for row in file["values"]:
            print(file["target"], file["subject"], row["case"], row["metric"], row["value"])
```

Each matched result carries the original `values` array in file order,
including optional group objects and nulls with reasons. Keep the output
private. These are the exact rows used for the digest. A second query
for current values could select a newer run. Use `from_plans` for a
specific historical selection. Use `include_final=True` only for an
authorized frozen check and verify final coverage before using it.

Byte comparisons have no such array. Pending or differing selections
return no arrays, even on individually matched files. The option
cannot accompany a follow-up, table, build or offline summary.
If the selected result documents together exceed 2 MiB the operation
returns `unsupported`. Retry without observations. For large studies,
read the local files named by the comparison and verify the normalized
digests against the bytes you analyze after the inspection ends.

## Record a case count

Use the inspect operations `project.evidence` or `project.handoff` to
derive a count from a selected benchmark, including one without a
publication. Use the registered limit in the original metric units.

```python
rule = dict(benchmark="score", subject="zero", metric="error", above=0.5)
with v1.Project("project") as project:
    saved = project.evidence(["benchmarks/score"], count_above=[rule])
    print(saved["counts"])
    for check in project.resume(saved)["count_checks"]:
        print(check["state"], check["recorded"], check["measured"])
```

With no explicit counts, `handoff` selects distinct absolute `at_most`
objectives on the chosen benchmarks. It omits relative bounds and
lower limits. It reports when measurements are incomplete or ambiguous
and leaves those totals out. More than 50 distinct selections gives a
notice and no automatic counts. Supply a nonempty `count_above` to
replace the selection. Plain `evidence` remains opt-in.

The generated Markdown table is a view of the receipt. Readers check
its marked lines against the recorded counts before summary or replay.
An edited table gives `invalid`. Regenerate the section from the
reviewed products. Old handoffs without a marked table remain readable.
The check cannot detect edits to free prose or prove that a recorded
value is accurate. Use replay to verify the measurements.

The optional array `count_above` accepts up to 50 distinct combinations
of bare benchmark name, subject, metric and finite numeric limit
(`above`). An observation exactly at the limit is excluded. Each case
must have one finite value for that metric and subject, with distinct
case IDs covering the declared positive case count. Incomplete or
ambiguous selections give `invalid`. Check the definition and case rows.
The calculation uses the same observations and inclusive upper bound
as an assessment objective. It does not add an objective or modify a
definition. Never substitute a reproduction tolerance for a research
criterion.

* The receipt adds `counts` in request order. Each rule gains integer
  `count` and `cases`. An offline receipt summary shows them unchecked.
* Resume adds `count_checks` in the same order. Each item gives the
  `recorded` row, a `state` and `measured` containing count and cases.
  Both numbers must agree for `matched`. Either discrepancy gives
  `different` and exit 1 from `tu resume`, including JSON output.
  File state and `receipt_check.all_files_matched` remain independent.
* The measured result is null for `omitted` (final left out) and
  `unchecked` (selected files pending or different). Inspect the plan
  and file differences before relying on any count. The same rules
  apply to historical selections and each side of a saved study pair.
* No counts means no extra receipt or result fields. Older clients with
  a closed schema refuse the extension. Check for `count_above` in
  `v1.capabilities()["operations"]["evidence"]["arguments"]["properties"]`.
  For an older recipient issue a separate plain receipt from the same
  products. Keep the original in Git. Receipts cannot check a claim
  left only in prose or establish when a threshold was chosen.

## Trial citations

The inspect operations `check_trials`, `evidence` and `handoff` keep
exploratory run IDs out of ordinary receipts by default. To include
them explicitly, use one of these forms on the author profile.

```python
targets = ["steps/baseline", "steps/variant"]
with v1.Project("project") as project:
    check = project.check_trials(targets[1], control=targets[0], cite_trials=True)
    if check["state"] == "matched":
        validation = check["receipt"]
        combined = project.evidence(targets, final=["steps/final"], trials=targets)
        markdown = project.handoff(targets, trials=targets)
```

The combined example requires an existing committed final product.
CLI equivalents are `check-trials --cite-trials` with `--receipt FILE`
or `--json`, and repeatable `--trial RUN` on evidence and handoff.
Use `cite_trials` with a private review or an explicit selection.
A committed control keeps its Git identity. In `trials` supply at most
one working-file ID or unambiguous step per listed validation step.
Changed definitions, damaged files or differences prevent capture.
Use check-trials for the detailed comparison. No trial option adds
permission to build or reads another profile.

The optional `runs[step].trial` object contains the working-file `run`
and a `checksum` binding it to the validation inputs, project, step,
Git producer, commit and all named file digests. An accidental edit
invalidates the link. Anyone can rewrite an unsigned receipt. Review
its Git history. Older strict v1 readers reject this optional object.
For those readers regenerate the receipt or Markdown without citations.
Keep the original alongside it. Never strip a field from a signed-off study.

For cited steps `resume` returns `trial_matches` keyed by validation
reference, even before rebuilding. Each value has trial (working-file
ID), run (Git ID), commit and files (output name to SHA-256). Absent
citations omit the field. Coverage and file state always describe the
local comparison to the recorded Git outputs. Review
[what travels](../agent-workflows.md#cite-exploratory-runs).

## Read a table during replay

Choose one explicitly listed step and output in the receipt. Supply the
step by name (overlap) or full reference (steps/overlap). For example,
to inspect the counts used to compute a percentage, include the counts
step alongside the benchmark when capturing evidence. Review the scope
and local data before displaying anything.

```python
check = project.resume(receipt, table={"target": "steps/overlap", "output": "counts"})
if check["state"] == "matched":
    page = check["table"]
    print(page["columns"], page["rows"])
```

The inspect operation `project.resume` takes the same table object.
For a linked report also supply followup. The CLI equivalent is
`tu resume project review.json --table steps/overlap counts`.
A manual one-file preview has the same limits as `output_table`
(250,000 records and 32 MiB). A paired comparison or saved view
retains the 20,000 record and 2 MiB per-file limits. Supply
table.next as the next offset or pass --offset on the CLI. A new
read verifies the products again.

For two classification columns choose the selected output and the
control explicitly. Both steps must be named in the active receipt
scope. They can be the same step. Specify the key and truth columns
shared by the files, followed by the selected prediction column and
the control prediction column. Use an exact case string or an
outcome from [ordinary CSV outputs](#ordinary-csv-outputs) to filter
rows. Counts and error rates still cover all pairs.

```python
table = dict(target="variant", output="cases", outcome="regressed",
             compare=dict(target="baseline", output="cases", key="case",
                          truth="truth", prediction="prediction", baseline="prediction"))
result = project.resume(receipt, table=table)
if result["state"] == "matched":
    print(result["table"]["counts"], result["table"]["rows"])
```

The CLI form is `tu resume project replay.json --table variant cases
--compare baseline cases case truth prediction prediction --outcome regressed`.
The columns and case IDs remain text. A missing or different product
gives a null table. A match uses the bytes captured during verification.
A paired page has the same shape as project.table, including the two
local run IDs, product identities and selected file hashes.

A dependency that is not a selected target cannot be previewed this
way. Select final work explicitly to inspect a final target. A linked
follow-up covers only validation. On an invalid selection, correct
the target or output before retrying. On a malformed or oversized CSV
omit table to check the receipt alone. The preview is exploratory.
Check objectives separately. Older clients can inspect the matched
JSON files list and pass run and name to the table command.
