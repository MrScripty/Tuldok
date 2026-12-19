# Investigate a saved comparison without running it

Use this route to decide what to test next from committed evidence. Set
`LAB` to an existing Rheon Surrogate Lab checkout that contains the pinned
commit. From the Tuldok checkout:

```sh
python -m tuldok_project compare-saved-evidence "$LAB/projects/surrogate-lab" \
  --revision 113ad75b13d2742e0b615acfaf82b028fc16c5b8 \
  --baseline-benchmark matched-gpu-generators-and-f64-baseline-k1-same-64-cases \
  --baseline-subject b1-fixed-viscosity \
  --candidate-benchmark matched-gpu-generators-and-f64-baseline-k4-same-64-cases \
  --candidate-subject b4-fixed-viscosity \
  --metric per_output_median_ms --json
```

The [K1 rows](https://github.com/MrScripty/rheon-surrogate-lab/blob/113ad75b13d2742e0b615acfaf82b028fc16c5b8/projects/surrogate-lab/results/matched-gpu-generators-and-f64-baseline-k1-same-64-cases.csv)
and [K4 rows](https://github.com/MrScripty/rheon-surrogate-lab/blob/113ad75b13d2742e0b615acfaf82b028fc16c5b8/projects/surrogate-lab/results/matched-gpu-generators-and-f64-baseline-k4-same-64-cases.csv)
record aggregate medians of about 5.271 and 3.846 ms per output for the
learned subjects. These medians describe two configurations: K1 and K4
differ in output block size and use different learned recipes. Both rows
summarize 64 cases, but a matching count alone cannot establish a case
pairing or show which individual cases improved. Compare the corresponding
F64 controls before interpreting the timing as a reason to replace F64.

Before interpreting counts, use `tu case-context PROJECT --revision COMMIT
--benchmark NAME --subject NAME` for the selected subject’s [authored case
declarations and methods citations](case-context.md). It does not infer
independent samples or holdout from a count or split name.

For handoff, cite the pinned commit and exact benchmark, subject, metric,
and file. State what was measured separately from why it might have
changed. Mark unavailable case data and undocumented controls as unknown.
Propose a control with fixed output count, cases, device and timing method,
and say what result would distinguish the explanations. Do not run that
control as part of this walkthrough.

No weights or generated data are needed to read these summaries. Reading
them is not a replay, scientific verification, or approval to run work.

Add `--save-review NEW_FILE` to give another agent the same JSON report.
The command refuses to overwrite an existing file. Review the report
before adding it to Git, and keep the cited revision reachable.

A recipient with another checkout can recheck the report directly:

```sh
tu compare-saved-evidence "$LAB/projects/surrogate-lab" --check-review COMPARISON.json --json
```

The supplied project must contain the pinned commit. The check recomputes the
report from the saved selectors and committed files, then refuses if any
recorded value differs. Reformatting whitespace, ordering object keys, or using
JSON Unicode escapes does not change the check. This verifies a saved report
against Git, not the scientific claims or authorship of a note that links to it.

## Inspect one statistic after a stale refusal

A `stale` refusal does not identify which field differs, and does not repair
or certify the supplied report. Keep that file unchanged. First confirm the
intended revision, both benchmarks and subjects, and metric against the
question and a trusted handoff. Do not assume selectors in a refused report
are the intended ones, or switch to the current working files.

For the explicit pinned Lab selection above, the existing Python API can
recompute the comparison and print just the candidate median with its source:

```python
import json
import os
from tuldok_project import v1

fresh = v1.compare_saved_evidence(
    os.path.join(os.environ["LAB"], "projects/surrogate-lab"),
    revision="113ad75b13d2742e0b615acfaf82b028fc16c5b8",
    baseline_benchmark="matched-gpu-generators-and-f64-baseline-k1-same-64-cases",
    baseline_subject="b1-fixed-viscosity",
    candidate_benchmark="matched-gpu-generators-and-f64-baseline-k4-same-64-cases",
    candidate_subject="b4-fixed-viscosity",
    metric="per_output_median_ms",
)
print(json.dumps({
    "revision": fresh["revision"],
    "subject": fresh["candidate"]["subject"],
    "metric": fresh["metric"],
    "summary_source": fresh["candidate"]["evidence"]["summary"],
    "median": fresh["candidate"]["summary"]["statistics"]["median"],
}, separators=(",", ":")))
```

Run this with `LAB` exported to the existing checkout. It reads committed
evidence through the same validator, without a database, network request or
project execution. It neither reads nor overwrites the refused report. The
full comparison is computed in memory; only the selected fields are printed.
This is a small diagnostic projection, not a new saved-report format or a
verified finding. Keep its revision and source citation with the number;
consult the full report's factors, units and limitations before interpreting
it. For a new complete report, rerun the explicit CLI selection with a new
`--save-review` filename and review it separately. Do not replace the refused
file automatically. A correct recorded statistic still does not establish
sampling independence, held-out evaluation or the scientific claim.

## Select several explicit metrics

For the same revision and subjects, replace `--metric NAME` with
`--metrics NAME OTHER_NAME` to receive an ordered JSON array of one to sixteen
unchanged single-metric reports. Duplicate or unavailable metrics refuse the
whole read; no partial array is printed. This invocation reads and validates
the same committed files once. There is no cross-request cache.

Add `--compact` to omit JSON indentation without dropping any values or
citations. It works with a single report or `--check-review` too. This reduces
serialization whitespace, not evidence already read or overall agent context.
The array is transport only: `--save-review` and `--check-review` still use one
original report, not a new saved batch format. Scientific, pairing and
producer limitations remain unchanged for every metric.
