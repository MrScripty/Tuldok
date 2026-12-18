# Replay cost on the two reproduced studies

[Decision](../../../decisions/project-comparison-reads.md) · [Protocol](../plan.md#replay-cost-audit) · [Diagnostic](../replay_cost.py)

## Initial comparison

All 18 before and after pairs produced byte-identical CLI JSON, including
the plan, targets, review identifier, producing runs and file digests.
Every preview matched and scheduled zero jobs. These are new Python
processes on existing local products. The digit handoff contains only
validation, so its first two modes select the same work. Lab has a
separate final benchmark. The old checkout is 19a5bcfb.

Seconds, median [range], three observations per cell. The two versions
ran in separate blocks. Four medians rose. An idle machine was not
guaranteed. Removing work did not ensure faster responses in this run.

| Study | Command | Before | After |
| --- | --- | ---: | ---: |
| Digits | Validation | 0.593 [0.557–0.648] | 0.870 [0.616–1.053] |
| Digits | All | 0.580 [0.544–0.631] | 0.605 [0.590–0.654] |
| Digits | Evidence | 0.584 [0.564–0.606] | 0.712 [0.709–0.743] |
| Lab | Validation | 1.295 [1.233–1.310] | 1.441 [1.013–1.874] |
| Lab | All | 1.328 [1.288–1.353] | 1.241 [1.142–1.266] |
| Lab | Evidence | 1.789 [1.743–1.814] | 1.458 [1.374–1.597] |

## Work per decision

Instrumented separately from elapsed times. Counts include nested calls.
Each operation still reads current definition rows. In the Lab evidence
path seven extra calls to the document reader disappeared. Git reads
and verifies every required blob. Before, five of those reads repeated
work already done for validation.

| Study and mode | Status | Archive checks | Dependency captures | Tree digests | Git rev-parse | Git ls-tree | Git cat-file |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Digits, each mode | 1 → 1 | 2 → 1 | 10 → 6 | 8 → 7 | 35 → 17 | 6 → 1 | 6 → 6 |
| Lab validation | 1 → 1 | 2 → 1 | 6 → 3 | 5 → 4 | 32 → 17 | 7 → 2 | 5 → 5 |
| Lab all | 1 → 1 | 2 → 1 | 14 → 8 | 10 → 9 | 44 → 17 | 11 → 2 | 9 → 9 |
| Lab evidence | 2 → 1 | 4 → 1 | 20 → 8 | 15 → 9 | 76 → 17 | 18 → 2 | 14 → 9 |

## Alternating comparison

The [additional protocol](../plan.md#alternating-diagnostic) paired
19a5bcfb with the integrated 64dd4e47 checkout. The backend is identical
to 39d88837. Each operation ran six times on each version, alternating
the first version. The machine was shared. The other local test suites
had finished. Wall time and child-process CPU seconds are medians
[range]. CPU includes Git and excludes the separate database server.

| Study and mode | Elapsed before | Elapsed after | CPU before | CPU after | Faster pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Digits validation | 0.920 [0.639–1.276] | 0.537 [0.424–0.648] | 0.644 [0.544–0.804] | 0.418 [0.368–0.526] | 5 / 6 |
| Digits all | 0.735 [0.669–1.027] | 0.490 [0.450–0.594] | 0.582 [0.536–0.766] | 0.381 [0.354–0.410] | 6 / 6 |
| Digits capture | 0.816 [0.744–0.852] | 0.580 [0.520–0.624] | 0.571 [0.532–0.599] | 0.394 [0.364–0.507] | 6 / 6 |
| Lab validation | 1.408 [1.266–2.856] | 1.065 [0.985–1.720] | 1.144 [1.011–1.573] | 0.803 [0.743–1.379] | 6 / 6 |
| Lab all | 2.021 [1.484–2.250] | 1.263 [0.914–2.162] | 1.325 [1.089–1.689] | 0.905 [0.758–1.391] | 6 / 6 |
| Lab capture | 2.914 [1.974–3.676] | 1.353 [0.884–2.035] | 1.820 [1.498–2.869] | 1.043 [0.750–1.570] | 6 / 6 |

The new process finished sooner in 35 of 36 pairs. The digit handoff
has no final stage, so the first two digit rows exercise the same work.
In the alternating run all six CPU medians declined. Every complete
output hash agreed across both series within its study and mode. See
[all 54 pairs](replay-cost.csv). CPU was unmeasured in the initial run.
Retain the conflicting initial times. The repeat supports a reduction
in duplicated work. These samples cannot establish a fixed speedup or
explain the minutes spent reading, interpreting and extending a study.

## Regression evidence

The first small-project regression reproduced two status checks and
four archive verifications on one handoff. Its replacement requires
one of each, with a fresh read on the next call. The broader 324-test
suite passed, covering planning, requests, dependency changes, builds,
replay, service, assessments, workspace and agent registration. Another
60 checks covered the service limit, Git, sweeps, charts and comparison.
These suites overlap. The fresh checkout edit during inspection also
raised the expected refusal.

At 64dd4e47 ten targeted Python checks, three adapter checks and the
held-response desktop sequence passed. Reassessment matched 594 shear,
234 transfer, 3,186 wave, 12 text and 1,782 equal-duration statistics
with zero differences. The original acceptance tolerances remain in
force. This reuses saved observations and does not add independent
scientific trials.

## Repeat

Use a clean disposable profile with a private database and store and
reproduced results for each handoff. Run outside either app checkout.
Set PYTHONPATH to the chosen checkout for the original run and trace.
Use the same installed Python and script in both runs. Supply the
project directory and the receipt or Markdown handoff.

```sh
audit="$candidate/docs/plans/finding/replay_cost.py"
python -B "$audit" "$project" "$handoff"
python -B "$audit" "$project" "$handoff" --trace capture
python -B "$audit" "$project" "$handoff" --compare-with "$before"
```

Trace validation and all in the same way. The script calls the public
CLI with no build flag. It reports hashes and timing without including
local paths, study content or credentials.
