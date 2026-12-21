# Declare what the next test would decide

This optional, offline helper checks whether a proposed decision rule has
explicit declarations. It does not judge whether those declarations are
true, statistically adequate, independent, causal, or scientifically useful.
It never authorizes, requests, or executes work. Existing study notes,
case follow-ups, comparison reports and replay receipts are unchanged.

From an installed Tuldok checkout:

```sh
python -m tuldok_project.decision_rule PROJECT docs/examples/next-test.json
```

The example is illustrative, not a justified accuracy threshold. Copy it
to a new file for your question. The helper accepts only the fields shown
in the example, except that sampling can instead be explicitly unknown:

```json
{"state": "unknown", "reason": "No independent participant IDs were retained"}
```

Use `state: declared` with `population`, `unit`, and `basis` to explain
the asserted sampling unit. The example distinguishes people from augmented
images. Nothing checks whether a declared unit is actually independent.
For RL, consider episodes rather than correlated timesteps; for forecasting,
declare the horizon. The endpoint's `scope` should say which physical
duration, output count, subgroup, or full request it covers.

Two explanations each declare a prediction and a **closed** numeric
`favor_range: [lower, upper]` for the same endpoint. Reversed, nonfinite,
or overlapping ranges refuse. Shared endpoints overlap. Numerically disjoint
ranges are only mechanically distinct; they do not prove discriminating
power. Different prediction text is not a semantic reasoning check.
`inconclusive` explicitly describes what would leave the decision open;
the helper only checks that it is declared, not that it covers every outcome.
`held_fixed` and `changed` list the proposed factors; exact duplicated
text conflicts, but equivalent wording is not detected.

Supported endpoint statistics: `mean`, `median`, `p95`, `min`, `max`,
`count`, `proportion`, or `other`. The metric, units, scope and statistic
are declarations, not evaluated measurements. The optional endpoint `operation`
is one of `absolute_summary`, `candidate_minus_baseline`, or `unknown`. Omitted
operations remain valid in legacy declaration-only rules and mean unspecified,
not an implicit absolute summary. Declaring a difference does not compute it.
Other operation values refuse; no prose interpretation is performed.

## Link an existing comparison

```sh
python -m tuldok_project.decision_rule PROJECT NEXT_TEST.json \
  --comparison SAVED_COMPARISON.json
```

Only the explicit command-line path is read, never a path or command embedded
in the rule. The existing comparison verifier recomputes the exact Git-bound
report first. A missing revision or edited report refuses. A supplied
comparison must name the same metric and units as the proposed endpoint.
This intentionally does not validate the sampling or proposed endpoint scope:
saved aggregates cannot prove those facts. Cite your evidence in the
sampling `basis`, and retain the exact report alongside the rule.

The output includes the rule's SHA256 and exact verified comparison references
when supplied. It does not copy the free-text rationale into a new authority.
Read the rule to understand the proposal.

## Interpret results

- `declared`: required declarations exist and checked literal/range
  contradictions were absent. **Not scientific verification.**
- `missing`: one or more required declarations are absent.
- `conflicting`: unsupported fields, invalid or overlapping ranges,
  a declared/unknown contradiction, or comparison endpoint mismatch.
- `sampling: unknown` remains unknown even when the overall declaration
  is complete. Do not convert it to a verified population.

Success exits 0; missing/conflicting declarations and read/recheck refusals
exit 1. `scientific_verification` is always false. JSON files are strict
UTF-8, at most 64 KiB, regular files (not symlinks or pipes). No database,
model, dependency download, training, or scheduler is used.

## Optional arithmetic projection of an absolute summary

To see whether a saved **absolute summary value** falls in the declared
closed ranges, use the separate read-only entry point:

```sh
python -m tuldok_project.range_projection PROJECT RULE.json COMPARISON.json BINDING.json
```

This does not change the declaration checker above. The binding must have
exactly these fields, with real SHA256 digests of the selected files' bytes:

```json
{
  "format": "tuldok_absolute_summary_binding_v1",
  "rule_sha256": "<64 lowercase hex characters>",
  "comparison_sha256": "<64 lowercase hex characters>",
  "side": "candidate",
  "benchmark": "benchmarks/my-benchmark",
  "subject": "my-subject",
  "statistic": "median",
  "operation": "absolute_summary"
}
```

Use `sha256sum RULE.json COMPARISON.json` to obtain the pins. They select exact
files, so even whitespace edits require deliberately refreshing the binding.
No input can direct the command to another file or execute a command.
The saved comparison is also reverified against its committed Git evidence:
a rehashed but altered measurement still refuses.

Only `mean`, `median`, `min` and `max` are supported. The rule must explicitly
include `"operation": "absolute_summary"` inside `endpoint`, matching the binding,
and name the same statistic, metric and units. Omitted, `unknown`, and
`candidate_minus_baseline` rule operations refuse arithmetic projection, even
when all digests/selectors/statistics/units match. Existing declaration-only
rules still pass the declaration checker without an operation. Benchmark and
subject must match the explicit side exactly. Missing values, unsupported statistics/operations,
mismatched pins/selectors, or incomplete/conflicting rules refuse. A refused
command exits 1 with `range-projection-refused`; successful arithmetic exits 0
even when neither range contains the value. That is not a failed experiment.

**Do not relabel a gain/difference rule as an absolute summary.** Both the rule
and binding must explicitly declare absolute-summary interpretation. Tuldok
refuses declared deltas and unspecified operations, but cannot check that the
free-text scope, predictions or explanations agree with an author
who incorrectly labels the rule `absolute_summary`. The illustrative accuracy-gain rule earlier in this document is therefore not
an appropriate absolute-summary rule: it declares `candidate_minus_baseline`
and is refused by this utility. To ask about a raw level instead, author a
separate rule with `endpoint.operation: absolute_summary`, absolute-level
predictions and ranges, then recompute its binding. Do not mechanically change
only the operation to bypass a refusal. Deltas, ratios, medians of paired
differences, uncertainty intervals and p95 are intentionally not inferred.

Output includes the exact saved report's numeric representation as a decimal
string, units, selectors, Git citations, all three input digests and a boolean
`contains_value` for each range's explanation index. For example, a synthetic
saved median cost of `2.0` ms/output is inside `[2,3]` and outside `[4,5]`;
it is outside `[2.00000000000000001,3]`. Decimal comparisons avoid additional
binary-float rounding, but do not recover precision already lost in the
original saved aggregate.

This is **arithmetic membership**, not evidence that an explanation is true.
Independent sampling, population linkage and pairing remain unknown, even
when the rule declares them. Scope validation is not performed and
preregistration remains unknown: digests do not establish that the rule was
written before anyone saw results. `scientific_verification` stays false.
No hypothesis is accepted, project promoted, approval granted, job requested,
training started or file written.

## Optional: check explicit group membership

When the question requires new independent groups, check the **declared**
calibration/development exposure and evaluation group IDs at one exact,
already available Git revision:

```sh
python -m tuldok_project.decision_rule PROJECT NEXT_TEST.json \
  --group-membership FULL_COMMIT notes/membership/calibration.json notes/membership/evaluation.json
```

Name both files explicitly. Paths are printable UTF-8, at most 512 characters
and relative to the project folder at that commit. The project's path inside
the repository must also be printable UTF-8; an unsupported project path
refuses this check as `invalid-project-path`. Neither the rule nor the working
copy can redirect these reads. Each file must be a committed regular JSON
file (up to 256 KiB). Use an existing folder such as `notes/`; do not create
an unrecognized top-level project directory. For example:

```json
{
  "format": "tuldok_group_membership_v1",
  "role": "calibration",
  "namespace": "example-device-register",
  "unit": "device",
  "coverage": "declared-complete",
  "groups": ["device-01", "device-02"]
}
```

The other file uses `"role": "evaluation"`. Both must declare the exact same
ID namespace and the same `unit` as the rule's declared sampling unit. Include
every relevant exposed group, not just the original training set if later
calibration or selection used other groups. List each group once, irrespective
of how many repeated rows it contains. There must be 1–4,096 unique IDs per
file. Namespace, unit and IDs are case-sensitive: 1–128 ASCII characters,
starting with a letter or digit; subsequent characters may also include
`_`, `-`, `.` and `:`. Use a stable shareable ID scheme; do not commit private
identifiers to make this check work.

Missing files, unsafe paths, missing or not-explicitly-complete coverage,
unknown sampling unit and different namespaces refuse instead of yielding a
negative-overlap result. These return `group-membership-refused` plus a short
reason such as `unknown-commit`, `namespace-mismatch` or
`coverage-not-declared-complete`. Fix the cited input rather than relabeling
unknown coverage. On an otherwise valid rule, overlap emits
`group_membership.state: overlap`, marks the rule check `conflicting` and
exits 1. A successful check reports `disjoint-in-supplied-manifests`, not
verified independence or holdout. Read the counts with their exact commit,
project-relative paths and blob citations; raw group IDs are not printed.
The normal rule check without this option is unchanged.

Pair with `--comparison` only when the saved comparison is pinned to the
same project revision. This enforces a common Git source, **not** a binding
between those declarations and the evaluator's actual inputs. The helper
cannot verify authors' coverage, entity aliases, producer exposure, new-data
separation or scientific validity. Do not use a matching check to approve
builds or promote a finding automatically.

### Use the original CSVs instead of maintaining duplicate lists

If the two committed inputs already contain a stable, shareable group-ID
column, use the CSV alternative instead of transcribing two membership lists:

```sh
python -m tuldok_project.decision_rule PROJECT RULE.json \
  --group-csv FULL_COMMIT data/calibration.csv data/panel.csv device_id device-register
```

The last two arguments are the exact header column and one shared ID
namespace, explicitly asserted by the caller. The rule still declares
the sampling unit. Use two distinct, normal paths relative to the
**committed** project's code root. A source outside the project folder
itself must be named as an exact file in committed `code_paths`; merely
pointing the code root at the repository, or listing a broad directory,
does not permit those reads. All sources must be regular Git files in the
same repository and commit. The check reads no working-tree source; it
does not follow links or run the evaluator.

Use UTF-8 comma-separated files with a header, unique nonblank column
names, consistent row widths, and valid group IDs as defined above.
Each file is limited to 256 KiB, 256 columns, 32,768 data rows and 4,096
distinct IDs. Repeated rows or multiple observations per ID count towards
the row total, not additional groups. Groups are not case-folded or
trimmed. Blank or malformed data refuses rather than reporting no overlap.

The output cites the original CSV blobs and shows total rows and distinct
groups, without returning any raw IDs. No matches means
`disjoint-in-supplied-inputs` with `coverage: supplied-rows-only`. The check
does not establish that these are all exposed groups, that an evaluator
used these files or this column, or that a project has a fresh holdout.
Use the membership-file alternative if grouping requires project-specific
transformations or includes exposures not recorded in the source CSVs.
