# Findings

| ID | Severity and evidence | Owner and disposition |
| --- | --- | --- |
| D1 | High. 407 targets, 70 benchmarks and an empty table beside a populated chart | Overview and Benchmarks, fix in D, verify focused search and historical labelling |
| D2 | High. Plan requires three actions after finding, setup loses return link | Train and Benchmarks, fix in D, count steps and verify fresh review |
| E1 | High. No form for copying a multi-subject experiment | Authoring, fix in E, verify independent save and reject duplicate names |
| C1 | Medium. Point leads to a map metric from an unrelated benchmark and no paired change table | Cases, fix in C, check labels, joins and return context |
| S1 | Medium. Picker truncates export warnings after five | Desktop, fix in S, review entire preview and exercise snapshot and history |
| D3 | High. Two study searches returned incidental mentions first during plan review | Rank reference and title matches ahead of notes. Verified both phrases by keyboard on a fresh profile. |
| V1 | Owner could only queue immediately from a reviewed plan | Save for approval, hardened with existing approval checks. Verify decline and changed inputs on clean clones. |
| V2 | The operation catalog rejected a multi-sentence request_build summary | Keep the single-sentence contract. Five table tests passed with the corrected description. Rerun the entire group. |
| F1 | File difference on Overview can coexist with matched statistics on Benchmarks | Show agreement and file state separately, with scope and no inferred match. |
| F2 | Live compiler logs appear with no progress and an empty training panel | Use observed stream sizes when there is no event, use only reported fractions for progress bars. |
| F3 | The evaluator waited 10–20 seconds for views under load | Measure a clean real build, reduce repeated definition reads and premature secondary inspection. |
| F4 | Selecting an unnamed point opens a recipe and Back to case loses the expanded source | Give small plots named actions and preserve source context without automatically loading unrelated details. |
| F5 | Keep led to a raw editor and the evaluator expected a branch form in Edit | Explain and surface the pending save, separate the original from a new study, and guide interpreter selection. |

F1–F5 have focused desktop checks in the feedback route. The independent
walkthrough remains automated. The observed 10–20 second wait remains
unconfirmed in isolation and human usability is unmeasured. Existing build
prerequisites and Git review still require a trusted local setup.

## P1 · Medium · Copying altered experimental inputs

The 43ff163a desktop reproduced the reviewed defect. An empty subject
argument became a subject ID, a multiline argument lost its break, and
the inline seed lost one. Both builds succeeded while all twelve errors
changed in a deliberately sensitive fixture. Preserve absent and explicit
arguments separately. Use the original definition text for numbers.
The published Lab and text findings were unaffected.

Resolved in 7cb42ecb. The [desktop check](reports/study-copy.md) changed
zero of twelve errors on two clean installations. The parent stayed
unchanged, including after saving a finding on the copy.

## R1 · Source list collapsed while tracing a result

The text desktop replay at 7cb42ecb timed out on the hidden smoothing
recipe. A Table view redraw closed the source list for the same message.
Keep the researcher’s choice across redraws and respect a deliberate close.

Resolved in 9305806f. The [text replay](reports/study-copy.md) passed
the Table view redraw, source and baseline return, close and repeat checks.
