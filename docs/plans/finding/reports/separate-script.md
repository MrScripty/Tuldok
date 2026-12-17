# Keeping a comparison usable after editing the model

[Protocol at 9b7a12f5](../plan.md#keep-the-original-replay-usable-after-extending-a-finding) · [Original deliveries](frozen-variant.md#check-the-original-receipt-again-after-extending-the-project) · [Public API](../../../contracts/script-v1.md#change-a-saved-trial)

A separate step name protects the definition. An edit to its entry
file can still change every result that depends on that file. Two
previous recipients took this route. Their original results stayed
available in history but the comparison could no longer be verified
against the new revision.

In e47c9091 the CLI and Python can derive a validation step with a
different script. The variant proposal owns the edit. It uses the
existing interpreter argument parser, retains the parent entry even
when implicit, and refuses to place the new file under a declared
parent source directory. Saving rechecks the proposal. Dependency
review at execution still checks the actual files. No new dependency
cache, permission, worker or project format. Existing argument-only
proposals retain the same fields and digest inputs.

Write a separate script yourself. Check other steps' input trees and
declare additional helpers in a new trial if needed. This option does
not analyze imports. Even a standalone replacement keeps the old entry
as a conservative dependency. A recipient can build the saved step with
the previous client. Return to that client for rollback and use an
ordinary trial for a different source set.

## Controlled copies

Start each private profile from the original author's Git export. Preview
and reproduce its locked comparison including final. For delivery one
the observer used the retained author receipt because the author sent
the hashes without the receipt. Use the earlier recipient's validation
code unchanged in weighted.py. For deliveries one and two take the old
recipient's digits.py under the new name. For three use the separate
weighted.py importing the original digits.py. Only evaluate the
extension on validation.

```bash
tu vary project neighbors weighted --script weighted.py --append=--weighted --preview > ../proposal
tu vary project --from-preview ../proposal --save-only
```

For delivery three use parent five and `--drop=--five` instead of the
append. Compare preview and save, commit the script and new step, review
the plan, build steps/weighted with pinned DATA and inspect the original
receipt with `--include-final --json`. Compare the full prediction file
against the earlier extension. Commit a comment in weighted.py, inspect
all targets and the original receipt again, then decline the rebuild.

| Delivery | Earlier extension | Controlled copy | Matched rows | Weighted CSV SHA-256 prefix |
| --- | --- | --- | --- | --- |
| 7db4057 | 2038c23 | 203c502 | 360 | 6ccf547b31bed5af |
| 26f85a2 | 2f5abef | 6b16898 | 360 | 6ccf547b31bed5af |
| ecb33b2 | d0b22b1 | 41312e4 | 360 | 1ea3fb1a804ab742 |

All three saved proposals matched their previews. All nine original
files matched with zero jobs before and after editing weighted.py.
Only the new step needed work. All three declines left run lists
identical. In copy three, reverting the edit restored zero jobs.
A comment in the imported digits.py then scheduled all four steps and
the original receipt correctly refused replay. Reverting that change
restored zero jobs. No changed method ran on final. The observer's
first preview commands included local build options and were refused.
Repeating without bindings worked.

## Independent repeat

**All three recipients reproduced, extended and kept the original
comparison current at their new tips.** Previously one of these three
deliveries retained a matching original receipt after extension.
Two used the new option. One copied a definition directly. This
meets the registered handoff check. The two full timing gates remain
unmet. The samples are small, concurrent and unblinded.

Use the [same measurement rules](sol.md#reading-the-measurements).
Freeze e47c9091 and deliver each original Git export to one fresh
GPT-6.2 Sol Low participant with the same brief, tools, clean profile
and 600 second recipient budget. No hints or help during the exercise.
Trials overlapped each other and separate regression checks. Each
identified the finding, missing writer IDs and planned change before
replay. All original and weighted runs used committed definitions.
After finish, ask each recipient how they made the step and which
sources were shared. Discovery below is self-reported. Inspect
definitions, product history, predictions and original receipts
independently. The first observer receipt remained private throughout.

| Recipient | Baseline | Five | Final | Extension | What the recipient did |
| --- | --- | --- | --- | --- | --- |
| pd1c24 | fdd4e748 | 93199e23 | 456b1cef | 5f4c8d31 | Reconstructed the file check from the supplied labels and hashes. Used Python to copy a public step definition and listed both sources. No command failure. |
| pd2c24 | d2ebb646 | deb64079 | 3d9c86c5 | 28e35eb7 | Found vary in resume output, consulted help and saved a reviewed preview. Caught the different validation run IDs in prose and receipt. One closed prompt, then explicit confirmation. |
| pd3c24 | 2a1fe1b7 | 7db7dc51 | b1f76b9a | b890023d | Found vary in resume output, consulted help and used save-only. Two closed prompts, then explicit confirmation. Corrected the handoff instructions. |

The four run columns give local ID prefixes. All recipients imported
the frozen data loader and evaluator from digits.py. All three kept
its original file and declared both scripts. No missing prerequisites,
outside assistance, recorded unattended intervals or conflicts. Each
had a separate checkout. See the [earlier preservation test](handoff.md)
for concurrent changes to one project. At all three tips the original
receipt matched all three SHA-256 values. All four steps were current.

An independent calculation checked all original predictions with
training row order for distance ties and smallest digit for vote ties.
The first extension weighted by reciprocal distance. The other two
used reciprocal squared distance. Recalculation matched all 360 rows
for each, including 1202 changing from one wrong label to another,
1242 changing from correct to wrong and 1279 staying wrong. All
scored 348/360 against 349/360 uniform. No gains and one loss.
The new method has no final score. The frozen result remains 339/357
against 300/357 centroid and 37/357 majority.

| Recipient seconds, median [range] | Before | e47c9091 |
| --- | --- | --- |
| Setup | 1.28 [1.26–1.28] | 1.57 [1.33–1.58] |
| Explanation | 4.48 [4.02–5.62] | 5.04 [4.50–5.63] |
| Through replay | 33.96 [29.80–39.10] | 27.82 [23.56–38.68] |
| Replay to finish | 59.16 [54.99–70.94] | 53.30 [48.08–59.79] |
| Active | 94.09 [93.11–100.74] | 83.35 [75.90–91.98] |
| Setup plus session | 95.35 [94.39–102.02] | 84.92 [77.48–93.31] |
| Timed commands | 4.30 [3.39–4.49] | 4.58 [3.72–4.72] |
| Command CPU | 3.89 [3.05–4.05] | 3.87 [3.36–4.35] |

Use measure.py with --recipient-only on the four recipient marks.
Extra author-style marks are excluded. Elapsed time includes help,
Git and tooling outside the timed commands. Token usage unavailable.
The replay and extension medians fell while setup and command wall
time rose. No claim about human preference or causal speedup.

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pd1c24 | f824c4c3ab | 1.33 | 5.04 | 38.68 | 91.98 | 4.58 | 3.87 | 53668 | 47 | 37 | 17259 | 49020 | 119112 | 48802112 | – |
| pd2c24 | 4279c20a5a | 1.58 | 5.63 | 27.82 | 75.90 | 3.72 | 3.36 | 47264 | 35 | 29 | 17081 | 66490 | 114618 | 48802112 | replay |
| pd3c24 | d3a94ccb03 | 1.57 | 4.50 | 23.56 | 83.35 | 4.72 | 4.35 | 47028 | 50 | 29 | 18888 | 50335 | 93086 | 48639800 | replay-validation,replay-final |

## Regression checks

Two new trial tests first reproduced the missing option. Both passed
after the edit. All 107 trial, Python v1, case note, committed trial and
dependency tests then passed, including independent clone comparisons.
The replay hint landed during that run. A separate clean database ran
the updated public guide plus all 28 replay tests successfully.

## Closed input during replay

[Checks registered at c3295d13](../plan.md#explain-confirmation-at-replay-review).
Two recipients in each Digits cohort stopped at a closed confirmation
prompt. Their delivered examples assumed interactive input. In 371a7400
a local preview that needs work and can build explains confirmation.
The same advice appears if the prompt gets no input. A deliberate no
gets no retry suggestion. Shared Markdown explains the default and
points to help. It still contains no automatic approval. No changes
to what may run, the proposed commands or the approval decision.

From a clean copy of 26f85a2, previewed the complete receipt, then
tried the documented build with closed input and with an explicit no.
Both declined. The run list was empty. After local approval the build
took 1.76 seconds. All three digests matched. The next preview needed
zero jobs. Two tests first failed on missing advice. All 18 focused
tests passed after the edit, including a changed-source refusal.
No new Digits timing claim.

Integrated 9906d527 then 371a7400 into local rc/finding. At 371a7400
eight integrated checks passed and desktop and CLI agreed on the Lab
comparison. All 25 reported objectives and 5,808 historical statistics
agreed with the retained results at the original tolerances, covering
594 shear, 234 transfer, 3,186 wave, 12 text and 1,782 equal-duration
checks. No historical training ran.
