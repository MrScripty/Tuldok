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

## Read several explicit metrics in one request

Use `--metrics per_output_median_ms pressure_relative_l2 tracer_relative_l2`
instead of `--metric` to return an ordered JSON array of up to sixteen
distinct metrics for the same selected pair. Each item is the existing
single-metric report. An invalid or missing metric refuses the entire
request rather than silently omitting that metric. This reduces agent
round trips, not the amount of verification performed.

The array is a read-only convenience, not a saved-review format.
`--save-review` and `--check-review` still accept only single-metric
reports. Choose individual reports for handoff. No metrics or hidden final
evidence are selected automatically.

Use `--compact` to print the same comparison JSON values without indentation,
including Unicode text. This applies only to this command. It preserves
single-report and batch objects and saved-review contents by value; it does
not reduce the scientific evidence or the internal verification work.
Runtime refusals are also compact JSON, with the same nonzero exit status.
Whitespace byte savings are not measured token or research-quality gains.
