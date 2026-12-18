# Using a saved step for a Python module

[Protocol 767a0cb6](../plan.md#use-an-experiment-module-in-a-reviewed-variant) · [Original handoffs](digits-receipt-repeat.md) · [Guide](../../../agent-workflows.md#work-in-parallel)

At a601c3e9 all three recipients used a Python module to extend
the study. The experiment tool recommended running the module
from the code root. The step copier could change only a file entry.
The first recipient's preview selected a file, which changes where
Python looks for imports. The three committed definitions used -m.

At a64f979c the CLI and Python can both derive all three module
commands from the validation steps. The third preserves the parent's
flags. Its recipient had separately added -B to suppress bytecode.
All three new validation files match their respective originals
byte for byte. These are scripted checks. The effort to discover
and use the feature remains unmeasured.

## Repeat on private copies

Use the [harness](../README.md) with each original author tip and
a clean product store. Review the local prerequisite and rebuild
only validation with the declared interpreter and DATA. Copy the
corresponding recipient's experiment directory into the code root.
Leave the parent step, data and study unchanged. Use the experiment
directory as name. For the first two use the following commands with
parent set to neighbors and five respectively.

```bash
tu sources . -- python -m "$name.model"
tu vary project "$parent" "$name" --module "$name.model" --drop=--neighbors --preview > ../preview
cat ../preview
tu vary project --from-preview ../preview --save-only > ../saved
cmp ../preview ../saved
```

For the third use neighbors, module "$name.$name" and --drop=neighbors.
Commit the extension and generated step in the private clone.
Review the one planned command, data pin, outputs and limits. Build
that step after approval. Check the new plan and the original receipt
with `tu resume project study.json --json`.

| Author | Private extension | Run prefix | SHA-256 of cases.csv |
| --- | --- | --- | --- |
| dafede06a2 | a40f263 | e744dc5bbe | 7195a9dfa0a694ef079aaac31cc5c6b3ac422bcfbd5e7d149ee907a9556718f2 |
| be87f1b478 | 0325486 | 0deb84e970 | 1ea3fb1a804ab7425c80d75695c5f26d5f376abd0577e216ced0ef28dc8a24ee |
| 8ea5b7bb2e | 5a1549e | 94fe1ce231 | 6ccf547b31bed5af93253b1696bbaa587e5a5fbdb4844455dab09db871bf4266 |

All three previews equaled the saved JSON. Source review agreed
with the generated list including the initializer in the third.
Each build ran once. Both plans then needed zero jobs, both original
validation files matched, and the final panel stayed omitted in
each project. The independent calculation matched all 1,080 rows.
Weighted voting still got 348 of 360 correct against 349 uniform.
Case 1279 still read as 1 instead of 8. Keep uniform voting.

## Ownership and checks

Both callers use the existing variant editor, exact step copier
and proposal check. The editor shares entry resolution with source
review and build dependency checks. Within a review, both entries
share one path cache. A new review resolves both again. Reopening
detects an added initializer. File content checks remain with trial
or build execution. The editor does not infer additional imports.
Use an ordinary trial for extra dependencies or archives.

The two initial tests failed at the missing module argument. After
the change, 39 trial, experiment and source review tests passed.
Ten targeted checks covered edits, unsafe paths, declines, attached
flags, exports and archive handling. On the integrated revision,
17 checks passed including rebuilding an existing archive dependency.
The exact numeric token test and 77 dependency, replay and trial
comparison tests passed. Repeating the three previews under fresh
step names on the integrated revision gave the same edits, command
changes and run definitions. All 25 historical objectives
retained their counts with zero differences across 5,808 statistics.

Saved definitions use ordinary Python commands and source lists.
Older previews remain valid. To roll back, keep saved steps and use
the prior tools for execution. Recreate unsaved module proposals with
a compatible client or declare a new step.

## Independent repeat

[Registered at 277dd06f](../plan.md#repeat-independent-extensions-on-the-three-digits-deliveries).
All three fresh Sol Low recipients at 9e649c91 discovered the
module option and used it on their original validation step. **Two
of three reproduced the entire finding.** The second recipient
interpreted the validation restriction on the new method as a reason
to omit the authorized frozen final replay. Keep the 600 second charge.
A smaller observed median earns no speed credit.

| Same deliveries | Complete | Replay to finish, s | Observed recipient, s | Charged recipient, s |
| --- | --- | --- | --- | --- |
| [Earlier](digits-receipt-repeat.md) | 3/3 | 72.71 [60.08–80.27] | 105.85 [91.65–112.34] | 105.85 [91.65–112.34] |
| Module repeat | 2/3 | 59.28 [55.51–75.70] | 92.27 [89.91–119.67] | 119.67 [92.27–600] |

The interval starts at each participant's replay mark, including
the incomplete one. Charged replay median was 43.97 s [32.99–600].
No coaching, declared unattended time, sleep interruption or agent
usage meter. No installation. Setup is separate. Compare recipients
only. Small samples and overlapping sessions limit attribution.

| Trial | Tip | Setup s | Explain s | Replay s | Finish s | Extension s | Calls | Timed s | CPU s | Peak KiB | Work B | Products B | PG B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pd1c36 | f3aa95ea6b | 1.50 | 8.12 | 43.97 | 119.67 | 75.70 | 18 | 5.25 | 4.55 | 46920 | 19855 | 52915 | 48834880 |
| pd2c36 | 04321d2ef0 | 1.32 | 8.02 | 34.40 | 89.91 | 55.51 | 16 | 8.10 | 6.89 | 235948 | 19945 | 46469 | 48802112 |
| pd3c36 | e87494df38 | 1.32 | 8.36 | 32.99 | 92.27 | 59.28 | 22 | 4.77 | 4.04 | 46396 | 19329 | 53222 | 48834880 |

Storage measured at finish before observer previews, excluding Git.
Each added one generated 29-line definition and 46, 44 or 47 lines
of model code respectively, plus tests and notes. Calls include
help. Shell bookkeeping and unwrapped inspection remain in elapsed
time. All three explained the 339/357 result, its controls and
the missing writer IDs before rebuilding. None had the original
private run history. All checked sources and input identity separately.

* One recovered from closed input, a preview before writing the
  module and an unsupported table filter.
* Two recovered from closed input and an extra argument to tu home.
  Both recipients reviewed the plan before confirming a retry.
* Three recovered from combining summary with include-final and
  invoking an unavailable bare python instead of the supplied wrapper.

The observer found only additions to Git. All eight original CSVs
that were produced matched the independent calculation and the
respective author files byte for byte. At all three tips validation
matched with zero jobs. Including final matched with zero jobs for
one and three. Two still needed one job. The observer left it unbuilt.
The new runs dd72bb57, 9e013a8c and ab8bd552 came from 037ecee,
432a57d and 85855c3. Rechecking all 1,080 rows independently gave
the same 348/360, zero fixes, one loss at 1242 and unchanged miss at
1279. The middle file included only the two voting methods, ID and
truth. No new method ran on final.
