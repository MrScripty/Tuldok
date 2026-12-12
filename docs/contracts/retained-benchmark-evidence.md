# Retained benchmark evidence

A benchmark definition can link a saved result and field outputs to the Benchmarks
tab. The optional `evidence` object declares the result's project-relative JSON
path under `notes/benchmark-evidence/` and its SHA-256 as `path` and `sha256`.
Keep the result and arrays together when moving or copying the project.

- `result_format` is the producer's value for `format` in the result.
- `metric` gives the measurement's `id`, `title`, `units` and whether
  `higher` or `lower` is `worse`. The inspector opens the worst scored case
  for the selected subject. Ties use case ID order.
- `axes` gives the three array axis labels in storage order. The inspector
  slices across the first axis.
- `components` maps component IDs to their displayed labels, including
  units where relevant. Array shapes may differ across components.
- Optional `case_replay` gives the producer's argument vector for a selected case.
  Tuldok replaces whole tokens `{result}`, `{subject}` and `{case}`. The result
  path is relative to the project code root, which is the working directory
  for the displayed command.

The result JSON contains `format`, `suite.id`, `subjects`, `cases` and
`results`. Subject and case objects carry unique text IDs. Subject IDs match
the benchmark definition's subject names. One result row per attempted
subject/case pair names its `subject` and `case` IDs, a `values` object
with a numeric or null ranking measurement, and an optional `failure`
reason. The benchmark definition supplies the subject's recipe link. Original
subject and case metadata remain available alongside their observations.

A row with retained fields supplies `fields.output` (one-based output index),
`fields.path` (an NPZ path relative to the result's directory), and
`fields.sha256`. The NPZ contains `predicted_<component>.npy` and
`reference_<component>.npy` for each available pair. Each pair consists of
nonempty three-dimensional floating-point arrays of the same shape on the same
grid. The viewer uses a shared color scale for prediction and reference and a
zero-centered scale for their signed difference. Missing outputs and integrity
failures appear on the selected case without synthesizing arrays.

Optional `replay` metadata on a row describes a replay scoped to that subject
and case and takes precedence over `case_replay`. If neither is present,
top-level `replay` describes the whole benchmark. The tab displays the
arguments and leaves execution to the reader. The frozen result has its own
production time and checkpoint identity when recorded. Rebuilding or
importing scalar benchmark summaries does not replace the frozen result's
identity, fields, or provenance.
