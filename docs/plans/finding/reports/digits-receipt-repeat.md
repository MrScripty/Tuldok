# Can a new author hand off the checked trials?

[Registered comparison 83639db8](../plan.md#repeat-the-digits-workflow-from-an-empty-directory) · [Scoring](../brief.md) · [Prior repeat](frozen-variant.md#independent-repeat)

**All three pairs completed the assigned route. Both time targets
were missed.** Every author included a study.json with two linked
validation trials and a separate final producer. Every recipient
reproduced all three committed files, added an independent experiment
and left the original comparison current. No participant was told to
use the citation or experiment features.
A [subsequent scripted check](module-variant.md) used the same three
extensions to test the step copier.

| Route | Baseline seconds | Second seconds | Active seconds | Complete |
| --- | --- | --- | --- | --- |
| Standalone | 29.07 [19.66–41.01] | 31.03 [29.30–51.73] | 124.06 [123.03–143.91] | 3/3 |
| Starting Tuldok | 68.84 [67.74–77.12] | 71.53 [69.53–89.73] | 200.60 [196.64–202.69] | 3/3 |
| Prior repeat | 35.33 [34.52–40.64] | 41.13 [39.10–44.98] | 166.80 [163.37–179.15] | 3/3 |
| bd90941b | 45.30 [38.54–47.04] | 50.37 [44.62–51.15] | 194.76 [157.72–200.95] | 3/3 |

The ceilings were 34.88 and 93.05 seconds. Earlier [Sol
controls](sol.md#digits) were held fixed. No pooling. The median
active extension took 72.71 seconds versus 39.79 standalone. Author
work after recovery took 71.33 versus 50.74. These windows include
scientific code, checks, commits and reporting. The trial cannot
attribute the whole difference to Tuldok. Median wrapped CPU for a
pair was 10.36 seconds versus 3.21 standalone. Each isolated database
occupied about 49 MB. No installation was required.

## Procedure and independent checks

Follow the [harness](../README.md) and [matched protocol](../matched.md)
with Tuldok bd90941b excluding internal plans, Digits 3c37ebb and the
same installed runtime and data. Six fresh GPT-6.2 Sol Low participants
worked on one host with separate profiles. Authors overlapped, then
recipients overlapped and received only reachable Git history and the
declared prerequisites. Review the original sources, tests and commit
order. Use expected from Digits verify.py at 166ca6b with the pinned
archive. Compare the integer columns in order, accepting five or
neighbors as the name of the last forecast. Inspect trial, committed
and replay CSVs separately. Check the recorded trial and Git IDs
against tu runs, digests against the case files, and reachability
through preview-export. After extending, run the original receipt
with --include-final and no --build.

| Pair | Method | Author validation Git runs | Author final | Recipient baseline, variant, final | Extension |
| --- | --- | --- | --- | --- | --- |
| 1 | 08790a7 | 20d0a83e, 6373d0d0 | 7e29fda7 | 72cd8336, 9ca3bde8, 2f65a6e3 | e322970a |
| 2 | 8a333a1 | 1fccffe3, f49dcde2 | 1ba0cb5c | 11221d28, 3aa23a52, 95fcfd62 | d7afdfde |
| 3 | 7ad3513 | e1a597a4, 351e8ce4 | 0738c505 | c7d82ec0, fe47c80b, 0146d5c3 | 347fe932 |

Each author built two trials, reproduced them from Git and built
final once after freezing. Each also reported an unchanged Python
repeat. All 15 author and nine recipient original CSVs matched the
independent row calculation. All nine recipient files matched the
corresponding author bytes. The three extensions changed none of the
original sources or definitions. At all six tips the two panels
matched with zero jobs. Each recipient explained the finding and its
limitations before replay. They lacked private producer histories and
trial products. None needed those files for reproduction.

## What the numbers support

All scripts used training rows 0–1079, stable training index order
and smallest-digit voting ties. One parsed all CSV rows then truncated
before converting to numbers. Two converted the entire archive.
Validation predictions used rows 1080–1439 only. No evidence of
training on held-out labels. This was replication on an existing split
without writer IDs. The pinned file is shared across splits, so
physical isolation of final data is unproven.

| Panel | Majority | Centroid | Five | Gains / losses vs centroid | Gains / losses vs majority |
| --- | --- | --- | --- | --- | --- |
| Validation | 34/360 | 333/360 | 349/360 | 18 / 2 | 316 / 1 |
| Final | 37/357 | 300/357 | 339/357 | 39 / 0 | 302 / 0 |

Five neighbors met all three criteria on final. The handoffs gave
both paired directions against the centroid. The last column comes
from the independent check. All three recipients chose inverse
Euclidean distance on validation, motivated by case 1279. Recomputed
each row by sorting on squared distance then training index, summing
reciprocal square roots by class and using only exact matches at zero.
All 1,080 extension rows agreed. Each scored 348/360 with zero gains
and one loss. Row 1242 changed from correct 1 to incorrect 2. Row 1202
changed from one wrong label to another. Case 1279 remained wrong.
Retain uniform voting. No final extension score or new confirmatory
claim. The three implementations use the same cases.

## Friction and failures

* Author one tried new without --name. Trial created the project.
  Author two looked for an absent README. Author three retried
  save-only without --env. No final evaluation ran on that refusal.
* Recipients one and two hit closed confirmation prompts on three
  invocations. They reviewed the plans and retried with --yes. One
  also tried --env on a plan. The third reported
  no confirmation failure.
* Recipient three corrected a shell-expanded report. Tests, plan and
  a no-op build ran outside the timer wrapper. The report was corrected
  before the final commit. Keep both finish marks in the raw data and
  score the later one, including the extra 12.59 seconds. In the
  scoring copies retain start, explain, replay and final finish for
  recipients. A separate recipient baseline mark is unnecessary.
* All three used experiment directories and Python -m commands. The
  first saved preview proposed a nested script path and the committed
  definition instead runs the module to import digits.py. The second
  consulted vary and sources. The third supplied a module definition.
  None could express the complete module switch in vary. That is a
  concrete intervention to test during the largest observed gap.

## Timing and resources

Follow the [measurement definitions](sol.md#reading-the-measurements).
No coaching, reported unattended intervals, usage meter or sleep
interruption. No deductions. The first local audit glob missed pair
two and was corrected before scoring. All six tips were checked.
The tables retain the command failures and measured setup separately.
Timings include failed and unwrapped work within the marks.

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1c35 | dafede06a2 | 1.28 | 38.54 | 44.62 | 49.09 | 56.29 | 133.65 | 5.45 | 4.49 | 53628 | 95 | 113 | 14618 | 47384 | 119742 | 48964485 | – |
| d2c35 | be87f1b478 | 1.58 | 45.30 | 50.37 | 54.64 | 54.79 | 111.37 | 6.77 | 5.93 | 236908 | 109 | 113 | 14789 | 48367 | 114442 | 48964485 | – |
| d3c35 | 8ea5b7bb2e | 1.29 | 47.04 | 51.15 | 51.15 | 58.13 | 129.46 | 5.39 | 4.59 | 47304 | 100 | 114 | 14224 | 48676 | 127739 | 48997253 | – |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pd1c35 | 5b6ed25f54 | 1.28 | 7.31 | 33.13 | 105.85 | 7.80 | 5.87 | 47356 | 45 | 29 | 20200 | 72347 | 125024 | 48834880 | validation,final,weighted_preview |
| pd2c35 | dd9e94783d | 1.31 | 7.95 | 31.57 | 91.65 | 8.77 | 7.38 | 236872 | 51 | 38 | 20549 | 74095 | 117931 | 48802112 | replay |
| pd3c35 | 40e0a8fca9 | 1.33 | 8.63 | 32.07 | 112.34 | 5.86 | 5.23 | 46852 | 46 | 40 | 19780 | 72805 | 127250 | 48802112 | – |

| Pair | Total with setup | Timed CPU | Diagnosis | Iteration | Handoff | Explanation | Reproduction | Extension | Observed active | Charged active |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1c35 | 242.06 | 10.36 | 7.20 | 17.75 | 77.36 | 7.31 | 25.82 | 72.71 | 200.95 | 200.95 |
| d2c35 | 205.90 | 13.31 | 0.14 | 9.49 | 56.58 | 7.95 | 23.62 | 60.08 | 157.72 | 157.72 |
| d3c35 | 244.42 | 9.82 | 6.97 | 11.09 | 71.33 | 8.63 | 23.44 | 80.27 | 194.76 | 194.76 |
