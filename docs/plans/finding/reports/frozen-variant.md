# Committing a variant before the first final run

[Original observations](sol.md#digits) · [Saved variants](../../../contracts/script-v1.md#change-a-saved-trial) · [End-to-end example](../../../agent-workflows.md#freeze-a-final-command)

The [three candidate authors](sol.md#digits) froze their methods and
then scored final directly in Python. Previously vary could preview a
changed argument but saving through vary continued to execution review.
A decline would have saved the definition. Requiring the researcher to
know that side effect makes a poor route to a frozen study. We cannot
tell why each author chose the separate command.

In 3a672d41, use `tu vary --save-only` or `v1.save_variant` to save
without an execution request. Normal trials call the same save operation.
It derives the new step from the parent, rechecks a supplied preview and
creates the definition without replacing the original. Only the existing
build path can run the committed step after approval. The definition
format is unchanged. Older clients can build the step. New scripts can
discover the save operation from the local trial capabilities.

## Three original deliveries

Use separate [private profiles](../README.md). From the root of each
local delivery run vary with the edits below, first with --preview and
then with --from-preview FILE --save-only. The JSON was identical.
Run lists were empty before and after saving. Commit only the new
definition. Inspect the validation plan and both commands first. Use
the installed CPU interpreter, pinned DATA and one numerical thread.
Build baseline and the original candidate together. Review and build
steps/final separately. Save a receipt with both validation steps and
the separate final target. Inspect once by default and once with
--include-final.

| Delivery | Parent | Edit | Frozen copy | Final run | Validation s | Final s |
| --- | --- | --- | --- | --- | --- | --- |
| 18485e7 | five | `--replace validation=final` | f12ceb6172 | 45e96465 | 1.54 | 0.92 |
| d427501 | neighbors | `--append=--final` | 45cd45b61f | 8e1f9e24 | 1.47 | 1.03 |
| 50d672e | neighbors | `--append=--split --append=final` | 5249ca4748 | e4fba4f3 | 2.33 | 0.96 |

Times cover the build commands. Each new final CSV was byte-identical
to its own original standalone file across all 357 cases. All baseline,
validation and final predictions agreed with the independent distance
calculation. In the third copy the split option followed the existing
neighbors flag and the saved invocation kept the original trial's
interpreter options. The standalone handoff put the split first and
used -B. No script or learned parameter changed. Neither receipt
inspection needed a job. All default checks omitted final and all
explicit checks matched both panels.

The two new regressions initially failed on the missing operation.
After implementation 32 trial and Python tests passed. With stale
parent coverage and the committed comparison suite, 45 passed. Tests
include altered preview contents, invalid option combinations, repeated
names, private inputs and preservation of exact settings. These are
capability checks. No time above measures an agent's productivity.

## Independent repeat

**All three pairs completed the assigned route. Both time targets
still missed.** The median baseline took 35.33 s with a ceiling of
34.88 s. Median active effort was 166.80 s with a ceiling of 93.05 s.
Standalone medians were 29.07 s and 124.06 s. All three authors
saved a separate final step and built it through Tuldok. This time
every recipient reproduced both panels before testing a new change.
The earlier three authors had all used Python directly for final.
The cohorts are small, so this difference cannot establish causation.

[Registered repeat at 2450ee90](../plan.md#repeat-the-affected-digits-comparison)
· [Matched protocol](../matched.md) · [Timing and storage](sol.md#reading-the-measurements)

| Route | Baseline s | Second s | Charged active s | Observed active s | Pairs |
| --- | --- | --- | --- | --- | --- |
| Standalone | 29.07 [19.66–41.01] | 31.03 [29.30–51.73] | 124.06 [123.03–143.91] | 124.06 [123.03–143.91] | 3/3 |
| Starting Tuldok | 68.84 [67.74–77.12] | 71.53 [69.53–89.73] | 200.60 [196.64–202.69] | 200.60 [196.64–202.69] | 3/3 |
| First candidate | 38.04 [37.48–57.73] | 44.26 [42.30–69.38] | 1023.28 [989.32–1500] | 195.58 [186.75–204.79] | 0/3 |
| Repeat | 35.33 [34.52–40.64] | 41.13 [39.10–44.98] | 166.80 [163.37–179.15] | 166.80 [163.37–179.15] | 3/3 |

Six fresh GPT-6.2 Sol Low participants used 3a672d41 with the installed
runtimes. The authors received only Digits 3c37ebb, the same brief
and public instructions. Recipients received the author's Git delivery
with no local products or conversation. Each used a clean private
profile. Starts were staggered, with concurrent authors, then concurrent
recipients. Isolated regressions overlapped authoring. No installation,
coaching, usage meter or documented unattended intervals. Compare to
the first Sol group without pooling. Times are medians [min–max].

Median total including both setups was 210.50 s [201.42–217.49].
Median wrapped CPU rose from 3.21 s standalone to 8.14 s.
Reproducing took 28.34 s after explanation versus 12.72 standalone.
The largest median gap was extending the handoff, 59.16 s versus
39.79. This includes method design, coding, tests and reporting.
The comparison cannot assign that entire difference to the tool.

### Scientific and Git checks

The method commits were f0e98f0, 8000b5a and 95e4ee5. Each author
made two exploratory runs, reproduced them from Git and built final
once on the frozen method. All three subjects shared a case table.
Each recipient reproduced the baseline and both comparison tables
and added one committed validation step. All nine recipient CSVs
were byte-identical to their respective author files. Independent
integer distances, stable training-index ordering and smallest-label
voting reproduced every registered prediction, case and truth label.

Validation correct counts were 34, 333 and 349 of 360 for majority,
centroid and five neighbors, respectively. Five corrected 18 centroid
errors and lost two. Final was 37, 300 and 339 of 357, with 39 gains
and zero losses versus centroid. The frozen prediction held. No
writer IDs are available, and this repeat supplies no new held-out cases.

Every recipient tried distance weighting on validation. All scored
348 of 360, gained no cases and changed case 1242 from a correct one
to a two. Case 1279 remained wrong. Weighting formulas differed.
These are separate diagnostic implementations on the same panel.
Keep the original uniform vote. No weighted final evaluation ran.

| Pair | Author final | Recipient final | Weighted validation | Extension commit |
| --- | --- | --- | --- | --- |
| 1 | 87905798 | c5ba57af | 41fa726b | b4a052c |
| 2 | ff33b74a | c3ba5393 | e730c85f | 082346b |
| 3 | 898f6702 | 14c7bf91 | a2f49f1f | d7cc93f |

### Failures and recovery

All authors initially looked for env.sh in the checkout after sourcing
it changed the directory. The third tried --env on plan. Only build
accepts those bindings. All timed author commands succeeded.

* The first author kept the JSON receipt outside Git, supplied all
  hashes and run IDs and gave a direct verification command. An
  untracked Python cache stayed local. The recipient rebuilt through
  Tuldok and made a local receipt. An unavailable python, a premature
  evidence request and combining --yes with --save-only caused errors.
  The intentional test of the weighted final guard exited 2.
* The second and third authors committed both-panel receipts. Both
  recipients initially stopped at a closed confirmation prompt and
  retried with confirmation. The second noticed different validation
  IDs in prose and in the receipt. The prose named exploratory runs
  d7ce55c6 and a8a6a41b. The receipt named their byte-identical Git
  rebuilds 33ea1811 and ab60f37e. A failed edit using python left a
  missing step and caused further failed commands before a successful
  retry with the supplied interpreter. The third corrected an env.sh
  path and a run lookup missing its project.
* Each private branch descends from the assigned commit. No generated
  data or machine paths traveled. The original handoffs remain intact
  in Git. For scoring use the keys below with a prefixed p for each
  peer, all review flags true, empty waits and the four scored recipient
  marks. Keep all original marks in the private records.

### Check the original receipt again after extending the project

Reproduction at delivery and continued availability after editing are
different tests. The registered handoff score requires reproduction
before the new work. All three passed, and all retained their original
observations and Git revisions. In a separate read-only audit, inspect
the original two-panel receipt at the recipient tip with --include-final.

* Pairs 1 and 2 added weighted mode to digits.py. All three original
  steps declare that file. Both checks correctly stopped on changed
  study inputs. Pair 1 used the author's retained private receipt for
  this audit. Its Git delivery supplied hashes but omitted that file.
  Return to the delivered revision to replay the original study.
* Pair 3 added weighted.py, importing the unmodified digit functions.
  The new step declared both files. The original receipt still matched
  all three outputs with zero jobs and the extension had its own receipt.

A new step name preserves the definition. It does not isolate an edit
to shared code. Make this distinction explicit before branching from
a finding. Preserve the stale refusal when an input really changes.

### Attempt records

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1c23 | 7db40571c4 | 1.74 | 35.33 | 41.13 | 48.27 | 48.40 | 120.39 | 5.87 | 4.94 | 52988 | 99 | 113 | 20472 | 33701 | 96025 | 49060298 | – |
| d2c23 | 26f85a2e70 | 1.78 | 40.64 | 44.98 | 49.68 | 57.59 | 106.70 | 5.09 | 4.24 | 47112 | 90 | 113 | 12819 | 33808 | 102337 | 49093066 | – |
| d3c23 | ecb33b2e65 | 2.25 | 34.52 | 39.10 | 42.45 | 49.55 | 104.78 | 5.15 | 4.25 | 47212 | 99 | 113 | 13587 | 46071 | 90210 | 49060298 | – |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pd1c23 | 2038c2360a | 1.26 | 4.48 | 39.10 | 94.09 | 3.39 | 3.05 | 46888 | 29 | 31 | 16554 | 48684 | 86576 | 48868951 | replay,weighted-guard |
| pd2c23 | 2f5abef96d | 1.28 | 4.02 | 29.80 | 100.74 | 4.49 | 4.05 | 47404 | 29 | 38 | 17036 | 49394 | 89088 | 48897430 | replay_validation |
| pd3c23 | d0b22b1cad | 1.28 | 5.62 | 33.96 | 93.11 | 4.30 | 3.89 | 47220 | 54 | 38 | 19087 | 69766 | 104657 | 48897430 | validation |

| Pair | Total | CPU | Diagnosis | Iterate | Prepare | Explain | Reproduce | Extend | Observed | Charged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1c23 | 217.49 | 7.99 | 0.13 | 13.07 | 71.99 | 4.48 | 34.62 | 54.99 | 179.15 | 179.15 |
| d2c23 | 210.50 | 8.29 | 7.91 | 16.94 | 49.11 | 4.02 | 25.79 | 70.94 | 166.80 | 166.80 |
| d3c23 | 201.42 | 8.14 | 7.10 | 15.02 | 55.23 | 5.62 | 28.34 | 59.16 | 163.37 | 163.37 |
