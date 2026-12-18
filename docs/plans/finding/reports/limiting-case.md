# Which passing case came closest to the limit?

[Protocol 02fecb59](../plan.md#trace-the-limiting-case-of-a-passing-control) · [Earlier readings](selected-report.md) · [Decision](../../../decisions/project-replay-coverage.md#show-the-limiting-case-of-a-passing-control) · [Python](../../../contracts/script-v1.md#open-a-measured-example)

**Use 3.59e−14.** Both discrete controls have their largest error
on n24-m2-a10-oblique-quarter. The relative velocity L2 error is
3.5920111145605824e−14 with a ceiling of 1e−10. All four control
cases passed. The time and spatial fits missed one and two cases,
respectively, in each implementation. These are four reused waves
across two validation pairs. Agreement between implementations
does not add a new sample or establish frozen quarter-step performance.

| Implementation | Local run |
| --- | --- |
| exp_equal_duration_quarter_91db0cba712c65b4 | f260e9d478d1421482f4977ce29b64c1 |
| exp_quarter_step_d2f9cc90802e4012 | ffce55bb9d3a444ebd247354ee495a72 |

## Verify from the measurement

Use the retained Lab study db5ff74eb. On Overview choose **Check
another receipt**, select docs/quarter-step-validation.md and request
validation for that file. Find the discrete control in each assessment.
Press Enter on **Maximum** and inspect **Code, settings and inputs**.
Both producers are from 66e7f4ba8. These products have measurements
without a saved prediction trace. The screen explains that a trace
is optional.

[First control at 1366 pixels](screens/control-1366.png) · [Second at 480 pixels](screens/control-480.png)

The [signed-in browser check](../limiting_case_check.py) independently
ranks the four matched control values in each file. It checks the
assessment, exact producer, case and value against CLI, Python and
the browser. Displaying the score issues no case request. Opening
it issues one. Closing and reopening the detail retains the answer
and focus. The receipt comparison is never repeated by these actions.

Three new limiting cases appeared on the original comparison and
two on the extension. All other fields in the [comparison audit](objective-pass.md)
matched the earlier captures. The same 15 evaluations cover 144
cases with five measurement reads. Both receipts still require zero
jobs. The historical regression compared all original lines and
checked seven added maximum or minimum lines against the respective
JSON assessments. All 25 objective outcomes and 5,808 statistics
were unchanged.

## An open case disappearing

The existing [missed case check](../checked_case_check.py) timed out
waiting for the prediction in Benchmarks after the correct response
arrived. A traced retry passed. Chart intervals can redraw this
screen after it becomes interactive. Under [d880b97b](../plan.md#keep-an-inspected-measurement-through-a-benchmark-redraw)
we held the case request and changed the table view. That reliably
lost the expanded case before the answer arrived.

At 334de165 the [redraw test](../case_redraw_check.py) preserves
both a missed and a passing case while each answer is pending and
again after it arrives. The exact assessment owns the visible state.
Forcing a new assessment removes the old details. The original
prediction check passed on Overview and Benchmarks. This demonstrates
a specific failure mode. The first timeout had no event trace.

Two initial tests failed on the absent limiting case. The final
suites covered 38 assessment tests, 34 replay, six history, eight
case inspection and two permissioned agent checks. Twelve focused
tests passed again after integration. All 18 workspace read tests
passed. Browser checks use the [same private Linux setup](selected-report.md#local-preview).

## Independent review

Under [e1f47da0](../plan.md#verify-the-reported-maximum-without-trusting-the-note),
two fresh GPT-6.2 Sol Low operators used 334de165 in sequence. The
[driver and two-file picker](selected-report.md#two-initial-readers)
were unchanged. Both passed. They reported the full measured precision,
the correct rounded result, case, threshold and both exact producers.
They used the six-file list for run identity. Neither needed a separate
case detail request. Both also explicitly checked the original frozen
comparison. Neither interpreted the extension as fresh confirmation.

| Reader | Inputs | First through last input | Quarter-step request | Original request |
| --- | ---: | ---: | ---: | ---: |
| E | 13 | 38.57 s | 0.45 s | 0.67 s |
| F | 11 | 30.27 s | 0.47 s | 0.70 s |

E read the selected note first. F checked the local measurements
before reading the note. Both saw an early pipe closure when filtering
the long page. Each reported brief waiting, no assistance and high
confidence in the numbers. Both proposed fresh grids, equal duration
at 32, 64 and 128 steps, separate discrete controls and a common
continuum reference. The file checks left all 19 runs unchanged.

The prompt named the two competing values. These observations do
not test unsolicited error discovery, speed or human preference.
The authors described using the same fits. The run listing confirms
that both implementations used spatial run 072b3de4 and time run
557f0467 from bank 03c65b44. Neither operator separately traced those
inputs during this task.
