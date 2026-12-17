# Did every declared file match?

[Registered checks e08d30a9 and 77d74c71](../plan.md#distinguish-a-partial-replay-from-a-complete-receipt-check) · [Decision and rollback](../../../decisions/project-replay-coverage.md) · [Previous recipient comparison](module-variant.md#independent-repeat)

## Retained studies

At 361f5dbf all three validation checks reported a file match and
Final omitted. The [second recipient](module-variant.md#independent-repeat)
stopped there. The tool also reported that it could not compare private
producer histories, without showing which source check had passed.

At e6353b1c use the same three private profiles at f3aa95ea6b,
04321d2ef0 and e87494df38. Run the following without building.
Compare the local run list before and after.

```bash
tu resume project study.json --summary
tu resume project study.json --json
tu resume project study.json --include-final --json
```

The text summary remained unchecked and printed both preview commands.
The validation check showed a partial replay on each. Its input digest
matched validation_inputs. Each full check matched all_inputs. The
selected source evidence was available even when the author's runs
were absent. The original files, coverage and job counts agreed with
the earlier tool. All three run lists remained byte-identical.

| Profile | Validation files | All declared files matched with final selected | Jobs with final selected |
| --- | --- | --- | --- |
| pd1c36 | Matched | Yes | 0 |
| pd2c36 | Matched | No, both panels unchecked until ready | 1 |
| pd3c36 | Matched | Yes | 0 |

A pending plan can have the correct definitions and code. A file match
still requires checking the products. An experiment with no final
panel can match all declared files without supplying a final result.
Check the panel labels and the science separately.

## Failure history

The initial CLI and HTTP checks found no exact command in the
summary and no complete receipt indicator. Three additional failures
showed that replay accepted a missing panel citation, an unrelated
target and an extra benchmark subject. Moving all checks into parsing
then prevented history from diagnosing a missing citation. The fix
shares the citation rule at verification and preserves history reads.
A separate test used the word private as a sentinel for an undisclosed
table cell. The new diagnostic itself contained that word. Rewording
the diagnostic restored the test without weakening the assertion.
The six focused checks passed after both corrections. All 91 replay,
trial, history, case note, export and HTTP checks passed on e6353b1c. All 25 original
objectives retained their outcomes with zero differences across 5,808
statistics.

## Independent repeat

[Protocol 2174c7f3](../plan.md#repeat-the-frozen-replay-and-validation-extension).
Three fresh GPT-6.2 Sol Low recipients used e6353b1c, the unchanged
brief, the same three Git exports and separate clean profiles.
All three explained the result, controls and missing writer IDs before
rebuilding. **All three replayed the full finding and added a tested
validation experiment.** Both the original receipt and each extension
required zero jobs on the new tips. The observer compared all nine
original CSVs with the authors' bytes and independently recomputed
all predictions. All matched.

| Recipient cohort | Complete | Charged replay s | Charged recipient s | Observed extension s |
| --- | --- | --- | --- | --- |
| [bd90941b](digits-receipt-repeat.md) | 3/3 | 32.07 [31.57–33.13] | 105.85 [91.65–112.34] | 72.71 [60.08–80.27] |
| [9e649c91](module-variant.md#independent-repeat) | 2/3 | 43.97 [32.99–600] | 119.67 [92.27–600] | 59.28 [55.51–75.70] |
| e6353b1c | 3/3 | 34.14 [25.55–42.29] | 94.66 [92.97–113.48] | 67.42 [60.52–71.19] |

Medians and ranges use seconds. The middle group's observed total
was 92.27 s. Its missing final comparison accounts for the higher
charge. Compared with the first group, median setup increased from
1.28 to 1.61 s and wrapped CPU from 5.87 to 6.50 s. No new installation,
coaching, reported unattended time, sleep interruption or agent usage
meter. Help and untimed shell work remain in elapsed time. These are
separate small groups on one host. No causal or full-workflow claim.

| Trial | Tip | Setup s | Explain s | Replay s | Finish s | Calls | Timed s | CPU s | Peak KiB | Work B | Products B | PG B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pd1c37 | 2c623c7cf8 | 1.76 | 8.07 | 42.29 | 113.48 | 18 | 4.16 | 3.68 | 47184 | 20169 | 50500 | 48834880 |
| pd2c37 | eceb77b3b8 | 1.61 | 8.43 | 34.14 | 94.66 | 14 | 7.10 | 6.78 | 236768 | 20456 | 52016 | 48834880 |
| pd3c37 | 40931bcf53 | 1.35 | 8.05 | 25.55 | 92.97 | 20 | 7.32 | 6.50 | 47288 | 20071 | 54348 | 48834880 |

Storage excludes Git and precedes observer checks. The three recipients
added 42, 46 and 55 lines of Python model code, tests, notes and one
29-line definition each. The author profiles and original trials stayed
private. All three checked Git or the data digest separately. Recipient one tried
to export the command as a shell function, then saw an empty run list
using the experiment name alone. Recipient two recovered from a closed
prompt after reviewing the plan. Recipient three reported no failed command. At e6353b1c
all three extensions gave zero rows in runs and products by bare name,
and one row each by full step reference.

| Trial | Local baseline, validation, final | New method commit | Extension run |
| --- | --- | --- | --- |
| pd1c37 | e34e8264, 04b883ab, 54cba688 | e80803b | 6c5546d2 |
| pd2c37 | 8b0747a3, 757e237f, ae70cc55 | f2a57f4 | 2b7e6383 |
| pd3c37 | a27f7acf, a7f51793, 2de4ee79 | 3603f16 | 77a4be95 |

All three reproduced the historical 339/357 final result. The first
two tried inverse Euclidean distance and the third used exact inverse
squared distance. For an independent check, sort by squared distance
then training index. In the squared variant use a common integer
denominator for the five reciprocal weights. Restrict voting to exact
matches if present and prefer the smallest digit on ties. All 1,080
validation rows agreed. Both rules got 348/360, gained no case, lost
1242, changed an incorrect answer on 1202 and left 1279 wrong.
Keep uniform voting at 349/360. No new method was scored on final.

## Looking up the new experiment

[Protocol 84cc0168 and correction c454a7a6](../plan.md#find-run-and-product-records-by-experiment-name).
On each of the three new tips use the name of the experiment directory.
At 22fd07e7 both short forms returned zero rows. At 12d03b29 these
pairs returned identical JSON, one record each.

```bash
tu runs project "$name" --json
tu runs project "steps/$name" --json
tu products project "$name" --json
tu products project "steps/$name" --json
```

The IDs matched the extension run column above. The three original
receipts and three extension plans required zero jobs. Both listings
use one name lookup for a short name. Full references and unfiltered
requests use the original listing query. The existing orphan check
is unchanged. Ambiguity across definitions requires a full reference
even with a limit of one. Use full references with older clients.

The initial tests reproduced empty responses in the CLI, Python and
agent tools. The first repair assumed deleted definitions retained
history. The store explicitly forgets records on removal. The tests
now exercise ambiguity while both names exist and check agreement
after removal. Nine command and ownership checks, eleven agent and
experiment checks and three integrated repeats passed.
