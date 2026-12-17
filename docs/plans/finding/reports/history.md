# Inspect earlier evidence after a revision change

[Protocol](../plan.md#inspect-earlier-evidence-after-a-revision-change) at
5e7be1f2 · [Decision](../../../decisions/project-history.md) ·
[Commands](../../../agent-workflows.md#inspect-an-earlier-local-build) ·
[Original observations](parallel.md#returning-to-an-earlier-revision).

**Earlier files and assessments can be inspected without a new build.**
The CLI, Python and authenticated inspection operation share the
implementation at Tuldok 3a427047. The default plan still describes
current products. This is a local read. A fresh profile still needs to
produce its own files.

## Rehearsal

Use one private profile. Keep its runs across the original, repaired
and rollback builds from the [grid comparison](parallel.md#odd-grid-regression).
Before the change, returning to e2e08f37b and checking the repaired
receipt at Tuldok 47ead2d4 yielded two scheduled targets and unchecked
coverage. The current products came from the rollback. The opposite
switch previously required 7.97 seconds to rebuild the two targets.

On the candidate, for each revision, switch to that checkout and use its
own receipt. With the selected plan from the earlier local runs, compare
all the files, panel states and assessments with the saved response
from when that plan was current. Require the CLI JSON and Python
response to agree. Repeat with validation only. Keep final excluded
unless comparing the two frozen panels. No new final work ran.

| Checkout | Plan prefix | CLI seconds | Files | Statistics | Publication |
| --- | --- | ---: | ---: | ---: | --- |
| e2e08f37b | 2ace62c4 | 0.95 | 7/7 | 1,782 equal | unavailable |
| 79be7ddad | 0b9accd1 | 0.91 | 7/7 | 1,782 equal | matched |

Prefixes identify the local records in this report. Use full IDs
from your own store. Single wall times on a warm workstation include
CLI startup. These are inspection costs and exclude identifying plans.
They are separate from the registered productivity comparisons.

Each file record retained its path, commit, run ID and hashes. The
earlier source repair still prevents a claim of reproduction against
the original publication. Across 32 cases the time fit missed 1% on
12, the spatial fit on 29, and neither control objective had a miss.
Validation alone checked one file and returned no final assessment.

After inspection the ordinary preview still proposed the same two
targets on the repair. Returning to 682810435 restored zero scheduled
jobs and the rollback observations. All 16 run records and eight
current product records were byte-identical before and after. The two
historical reads created no build request and no approval token.

## Failure and recovery checks

* The first two tests failed on the missing Python argument. The
  benchmark regression deliberately rebuilt the inputs and replaced
  the scores with errors of 1,000. The first assertion compared two
  different publication commit IDs after recreating the old source in
  a new commit. Checking out the original publication resolved it.
* The first wider pass found 13 errors in recipe results. Workspace
  constructed SQL with part of the results module's private query.
  Moving selection and grouping into the results module restored those
  exports and recipe views. One test selector used Routes instead of
  Clients. The corrected 134-test run passed.
* The final 137 and 59 test runs passed. They cover benchmark assessment,
  workspace reads, generations, export, recovery, contracts, catalog
  compatibility, inspection rights, source changes and request approvals.
  Eight focused checks passed before integration and eleven after it.
  The counts overlap. Cases include displaced paired CSV outputs, a
  damaged input of unchanged size, altered measurement digest and identity,
  scratch and adopted ancestry, ambiguous plans, validation isolation,
  temporary table restrictions, a linked study and refused execution.
* The integrated desktop opened the current Lab assessment and matched
  the CLI including all 29 spatial misses and ten displayed examples.
  At the same tolerances the original 594 shear, 234 transfer, 3,186
  wave, 12 text and 1,782 equal-duration statistics had zero differences.
  All 25 objective lines were unchanged.

## Choosing a build from Overview

[Registered checks](../plan.md#choose-earlier-evidence-from-the-saved-study)
at b2df44d5 · [Researcher steps](../../../researcher-quickstart.md#check-a-validation-study)
· [Browser checks](../history_check.py) · [Python](../../../contracts/script-v1.md#saved-study-history)

In 46b54ba0 the saved validation study offers **Browse local
builds**. Dates and current flags describe local records. Only
**Verify selected builds** reads the evidence. The CLI, authenticated
reader and Python support the same selection. The current comparison
still opens separately in Train.

### Same Lab store

The [earlier replay](#rehearsal) left three builds of the validation
step. Use the original, repaired and rollback products in one private
profile. From the checkout with the shared validation reader at
682810435, generate a validation study with tu handoff for
steps/equal-duration-validation. Keep the study on a disposable
branch as notes/validation-case.md. The private fixture at bcc8b706c
replaces the bank study only on that branch. No new final evaluation.

| CLI JSON in the same store | Entries | Lines | Bytes |
| --- | ---: | ---: | ---: |
| Full run history | 16 runs | 722 | 27,368 |
| Saved study history | 3 plans with 1 run each | 48 | 1,304 |

These counts describe the information a reader receives. They exclude
the initial summary and verification. They do not measure reading time.
The study list includes no private directories, commands or final runs.

Run history_check.check from a signed-in desktop. Returning to Overview
sent one empty saved_case request. Browsing sent one metadata request.
Keyboard selection alone sent no verification. The first explicit
check rejected 2ace62c4 because shear_transfer.py had changed. The
choice stayed visible. Selecting 0b9accd1 cleared the refusal.
The earlier run 1143e515 and receipt producer adb1cf12 had identical
validation bytes. Neither the branch nor the product selection changed
during inspection. Closing and reopening the list retained the selection
without another request. The desktop responses matched the CLI. The
1280 × 720 and 1680 × 1050 checks found no horizontal overflow.

[Choosing a build](screens/history-plans.png) ·
[Earlier producer and receipt](screens/history-selected.png)

### Predictions and an empty store

Run history_check.check_predictions against the paired Digits study
with controls and again without local products. The populated store
showed both targets together, 18 improvements and two regressions.
Cases 1279 and 1409 are both eights predicted as ones. Both control
checks used all 360 paired examples before filtering. The response
matched Python. Refresh cleared the old result and selection. In the
empty store the researcher saw guidance to review a validation build
with no selectable records. Both ordinary Train checks also passed,
including the rebuild preview. Run lists were unchanged.

[Two regressions and control checks](screens/history-paired.png)

### Verification and limits

The first 80-test run failed the one-sentence operation summary rule.
After that fix a change to the CLI guidance suggested --view even on a
study without a table. The second run caught that. The final guidance
refers to the saved view only when one exists.

The same 80 checks passed in two private profiles (30 saved case
and study checks, 50 replay, service, contract and history checks).
Another 17 passed for workspace reuse, catalog compatibility, export,
dependency changes, recovery and other reads. Tests required no
status inspection or product verification during listing. A displaced
pair required one file check per producer. Separate checks covered
split builds, stale notes, a later page of controls and inspection
permissions.

On the integrated revision 16 focused checks passed again. The Lab
and both Digits history exercises passed. Both earlier Lab comparisons
matched all seven files and retained their original publication states.
All 16 run and eight product records stayed byte-identical. The
current desktop agreed with the CLI. The original 594 shear, 234
transfer, 3,186 wave and 12 text comparisons plus 1,782 equal-duration
statistics matched with no differences. All 25 objective lines held.

The candidate list is local to a saved validation study. Standalone
receipts still need manual plan lookup. Two local builds can have the
same revision and identical files, as in this exercise. The reader
has to compare full run IDs under Sources and runs to tell which one
produced the receipt. A different run ID by itself cannot establish
independent reproduction. Human preference and productivity have
not been retested here.
