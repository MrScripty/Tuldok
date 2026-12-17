# From a miss to its producing run

[Protocol e077d4a3](../plan.md#follow-a-missed-objective-to-its-producing-run) · [Observed wrong turn](live-repeat.md) · [Ownership and rollback](../../../decisions/project-replay-coverage.md#from-an-objective-to-a-prediction)

A reader tried to open n26-m2-a13-64-axial from a checked Lab
comparison. The old row was plain text. Now press Enter on the example
in either Overview or Benchmarks. The report stays open. Expand
**Code, settings and inputs** to follow the exact local run.

[Overview at 1366 pixels](screens/checked-case.png) · [Benchmarks at 480 pixels](screens/checked-case-narrow.png)

## What the trace establishes

At step 64 the reference was 0.039567767470283365 and the time
prediction was 0.037050999533894714. The recorded relative error
was 0.06360651857042218 against a ceiling of 0.01. This one case
missed. Twelve of 32 time cases and 29 of 32 spatial cases missed.
The retained seven files matched the receipt under its comparison
rules. The inspected prediction came from local run
35cb80d4bed942038f2b94a86fc665d3 at 5e457420e89a. The original
citation identifies a different producer. No new training or
independent execution was performed here.

## Checks and refusals

The first 60-case paired test failed at the absent selection. After
adding it the next failure was the missing CLI command. The first
example ranked outside the 50-row page. Both runs, groups and
predictions now agree in the direct lookup. Replacing a run,
submitting another control ID, changing the group, removing a case
or corrupting a prediction file prevents substitution. The tests
also cover repeated IDs, missing, over-limit and ambiguous traces,
incomplete assessments and an agent with inspection rights only.

The [signed-in browser check](../checked_case_check.py) uses the
retained Lab checkout and its separate receipt. From a fresh Overview
it checks partial and full coverage, then opens this example in both
views at 1366 × 768 and 480 × 852. Both responses agreed with the
CLI, Python and original prediction bytes. Listing examples issued
zero case reads. Opening one issued one read, without another
assessment, receipt comparison, save or build. Closing and reopening
kept focus on the button and reused the displayed snapshot. Run a
new comparison for a current check.

The existing comparison suite retained 5,808 statistics with zero
differences and 25 objective lines unchanged, including the misses.
These are scripted checks. Independent discovery of the new action,
human preference and the effect on active work remain unmeasured.
