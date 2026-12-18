# Count and assess each limit once

[Protocol 5c1a0fc8](../plan.md#share-objective-evaluation-across-receipt-counts-and-assessment) · [Ownership](../../../decisions/project-replay-coverage.md#evaluate-each-limit-once) · [How readers used the counts](selected-report.md)

Both receipt comparisons had a single measurement query per
benchmark. They still walked all the cases twice, once for the
receipt count and once for the research objective. At 734a4d13 the
five benchmarks in the two receipts therefore cost 30 evaluations.
They now use 15. This measures repeated work, with no wall-time claim.

| Receipt | Measurement reads before and after | Rule evaluations | Cases examined | Matched rows |
| --- | ---: | ---: | ---: | ---: |
| Original with frozen final | 3 | 18 → 9 | 240 → 120 | 360 |
| Quarter step, validation only | 2 | 12 → 6 | 48 → 24 | 72 |

An observation is one metric on a case. Only the objectives' metrics
enter these counts. No comparison was skipped. The definition and
the receipt requested identical limits. The original 19 runs stayed
unchanged and neither inspection needed a build.

## Repeat the measurement

Use the same isolated Lab study at db5ff74eb for each application
revision. In the Git root with the private profile active, put that
revision's application root on PYTHONPATH. Run the installed Python
interpreter on [objective_pass_check.py](../objective_pass_check.py)
from the new checkout each time. Keep the application and profile
separate. The first archive of the old code omitted the metadata module.
The repeat used the full application archive excluding docs and tests.

The observer counts internal calls only around public v1.resume. It
asserts that every declared case was present and all recorded counts
matched. It prints the receipt path, measurement reads, evaluations,
case visits and SHA-256 of the sorted JSON for state, coverage,
assessments, files, count checks and receipt check. The two digests
matched across versions in this profile. Different paths and run IDs
can change the hashes on a different machine.

The tests initially counted five evaluations where three were needed
for two titles, one paired rule, a floor and a receipt. A separate
case with a custom count used four instead of three. Both now pass.
The repeat of the same request must evaluate the rules again. Checks
also separate benchmarks, bound directions, different thresholds,
controls, titles and example selections. Missing measurements still
prevent a completed decision.

The assessment, replay and history suites passed 35, 34 and 6
tests respectively. Nine focused tests passed again on 74611740.
The [signed-in browser regression](../linked_receipts_check.py)
agreed with CLI for both original and extension, including all
producer IDs and assessments. The integrated historical check kept
all 25 objective lines and 5,808 statistics. The measurements above
also repeated exactly on the integrated revision.
