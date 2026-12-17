# Registered recipient repeat

Repeat only the independent recipient phase after adding evidence and
resume. Use three fresh recipients per task and the same six author
commits from d1r–d3r and l1c–l3c, installed CPU environment, private
profiles, budgets, marked phases, [brief](brief.md) and
[recipient instructions](recipient.md). Supply the same Git study
plus the generated receipt and a short public replay instruction.
Keep all scientific checks, explanations and new validation work.
Launch each task as a group. Record every failure. Cap incomplete work
at 600 seconds on replay and active completion. Count attended waits
and subtract only documented unattended intervals using the same rules.

Primary diagnostic is median elapsed from start through replay.
Report individual differences, raw times, ranges, active completion,
receipt generation and storage overhead. A quicker replay requires a
lower median with no loss of completion or scientific quality.
Do not substitute recipients into the earlier author pairs or change
the registered end-to-end verdict. The original recipients had no
receipt. Additional preparation and a later environment confound
attribution. The second Lab receipt uses the previous recipient's
committed runs at the author's handoff revision. All nine sets of
measurements agree exactly with the author's results including the
scratch validations. Retain the refusal on the author's checkout.

## Scoring the repeat

Create one local review JSON file per task. Each recipient directory
name maps to an object such as
`{"recipient":true,"recipient_waits":[[12.5,16.8]]}`. Set recipient
true only after confirming the explanation, reproduction, tests,
validation-only change and handoff. Offsets are seconds after the
recipient's start. Use an empty array without verified unattended
intervals. A missing mark or incomplete outcome costs the cap on both
measures. Retain marks, setup and command records even for failures.

```bash
python -m unittest test_measure
python measure.py --recipient-only "$REVIEWS" "$ROOT"
```

Inspect replay and active ranges in minimum, median, maximum order.
Check individual times against the corresponding earlier author
handoff. The timed command totals can overlap active time.
