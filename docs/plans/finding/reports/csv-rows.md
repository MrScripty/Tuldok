# Find a single changed prediction among 1,800 rows

[Protocol f876ecda](../plan.md#find-the-rows-behind-a-reported-change-in-a-single-csv) · [Reader brief](../csv-reader-brief.md) · [Guide](../../../researcher-quickstart.md#find-rows-in-a-single-csv) · [Table contract](../../../contracts/script-v1.md#find-rows-in-one-csv)

Keep uniform voting. In the [returned study](return-study.md) the
two predictions differed once. In split 3, case 1149 was an 8.
Uniform predicted 2 and weighting predicted 8. Improving one split
missed the four-split rule. Neither method corrected any of the
five 8-to-1 mistakes the other made. These are development splits
with overlapping examples and no writer IDs.

![Filter showing the sole row with different predictions](screens/changed-row.png)

## What readers could establish

Two fresh Sol Low readers started on Overview in separate signed-in
sessions on the same private Digits 762788f checkout. Each had the
brief, browser controls and public guide. The first asked whether
the private test was authorized and received confirmation. Neither
received navigation or scientific hints. The same 45-input and
five-minute limits applied. The rebuilt run list stayed unchanged.

| Observation | Before at f876ecda | After at c711559e |
| --- | --- | --- |
| Inputs, including guide and field queries | 45, reached limit | 37, finished |
| Disagreement | Located split 3 from run output | Located the exact row across the whole file |
| Errors | Read totals in run output and two examples in the CSV | Checked both methods separately and all four affected IDs |
| Repeated examples | Unresolved | Correctly identified both repeated IDs |
| Recommendation and run IDs | Correct | Correct |

The first reader tried pairing the same file by case. It failed at
record 364 because the ID repeated. A training-distance column also
failed at record 403. Clicking a column heading did not sort. The
reader reached row 400 with manual paging, well short of the single
change at row 1,017. The agent reported returning via **Back to run**.
The second reader tried the empty fields list, found the other column
in the selector list and used **Back to follow-up**. Both reported
no blocking waits. Only the second expressed high confidence in
the row-level result. These are single observations with different
completion levels. No productivity or human preference estimate follows.

## Repeat the row check

In Overview check follow-up 1, select **Inspect CSV**, then choose
**uniform**, **Differs from column**, **weighted** and **Add filter**.
Clear filters. Add **truth** equal to **8**, then **weighted** equal
to **1**. Remove the second filter and repeat for **uniform**.
Clear filters before looking up each **case**. Use **Back to follow-up**
to restore the checked report.

From the project root with a private profile and the validation job
already reproduced, use the same read-only operations.

```sh
step=steps/exp_repeated_stratified_vote_05a9b4e21217988b
tu resume project project/notes/validation-case.md --followup 1 --table "$step" cases --different weighted uniform
tu table project "$step" cases --where truth 8 --where weighted 1
tu table project "$step" cases --where truth 8 --where uniform 1
tu table project "$step" cases --where case 905
```

A separate scan using Python's CSV reader, the CLI, the Python
interface and linked replay agreed on the disagreement, the two
error sets and all four case searches. Both methods made the same
five errors in 175 appearances of an 8. The denominator counts
observations across splits.

| Case | Both predicted 1 | Both correctly predicted 8 |
| --- | --- | --- |
| 905 | Split 1 | Splits 4 and 5 |
| 129 | Splits 2 and 4 | None |
| 794 | Split 2 | None |
| 890 | Split 5 | None |

Local run 769f706e matched cited run a25430b7 on the file. Both
readers flagged unavailable input history. The local profile has
one run. It lacks the cited producer's database record. Rechecking
the file planned zero jobs. A match does not establish independence.

## Implementation and checks

Review Tuldok f876ecda, c711559e and 82f566b4 in order. Digits
rc/returned-study remains at 762788f. The [row selection decision](../../../decisions/project-replay-coverage.md#separate-row-selection-from-pairing)
keeps repeated observations and the full denominator. The pairing
path still rejects duplicate keys.

Initially three interface tests failed on the missing option and
the browser lacked the selector. At c711559e 58 case, table,
operation and agent checks and 59 replay and CLI tests passed.
The [browser exercise](../csv_rows_check.py) checks pagination,
keyboard focus, empty matches, filters across pages, removal,
the 480-pixel layout, return and request counts.

Two injected mismatches exposed a gap. The browser skipped reuse
of columns from a different file but displayed its rows. This was
a simulated reply. We observed no corrupted product. At 82f566b4
[one browser reader](../../../decisions/project-replay-coverage.md#check-a-returned-csv-before-using-its-rows-or-columns)
refuses altered previews, control columns, filtered pages, swapped
roles and a changed pair during review. The signed-in author test
initially intercepted a pending page instead of a study review
and assumed the author's original run in a rebuilt profile.
We waited for the review action, looked up the selected producer
and generated the expected study with the local runs. The original
profile retained its byte-for-byte check. The rebuilt fixture
differed only in producer runs, commits and dependent checksums.

At 82f566b4 all nine signed-in exercises passed across the returned
study, original and rebuilt handoffs, saved controls, receipt
comparisons, voting studies, citations and earlier decision history.
All 18 workspace read tests passed. No historical training campaign
or matched timing trial was run.

## Which input history is missing?

After the [registered check](../plan.md#explain-which-input-history-is-missing-after-a-git-handoff)
at 9530c5cd, Tuldok 0ba79397 now identifies an unusable producer
record separately from incomplete upstream inputs on either side.
The [lineage decision](../../../decisions/project-replay-coverage.md#identify-the-incomplete-input-history)
keeps the comparison unavailable and points to the workspace to
check. It uses the same traversal and makes no extra history request.

| Private profile | Run | Result |
| --- | --- | --- |
| Original Digits 47755c8 | a25430b7 | Cited run, no displaced producer to compare |
| Returned study 762788f | 769f706e | Different run, cited producer unavailable here |
| Audited delivery fd6bfee | 3b78e574 | Different run, cited producer unavailable here |

All three matched the file and planned zero builds. CLI and Python
agreed on the study. In both rebuilt profiles, the linked comparison
also agreed after removing the citation. Run lists stayed unchanged.
The two signed-in checks passed. Overview on the one-run delivery
displayed the same explanation returned to the agent.

Before the change two tests failed in three cases. A missing local
producer raised a lookup error in a simulated incomplete inspection.
The other cases returned no specific reason. All 12 input and
paired-history checks passed after integration, including inconsistent
records, incomplete local chains, truncation and shared inputs.
No new reader has assessed the revised explanation yet.
