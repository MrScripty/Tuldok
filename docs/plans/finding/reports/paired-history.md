# Compare two local validation builds together

[Protocol 72464aab](../plan.md#compare-two-selected-runs-in-one-report) · [Original brief](../identity-reader.md) · [Implementation and rollback](../../../decisions/project-history.md#two-selections-in-one-study) · [Python and agent contract](../../../contracts/script-v1.md#two-validation-selections)

**Both readers answered from one combined check.** The saved report
cites adb1cf12. Another local run, 1143e515, produced identical
bytes from the same training bank and recorder. Neither reader claimed
independent replication. Neither needed a JSON parser or a manual join of
checked results. Both still used the summary and history to select plans.

[Desktop at 1,280 pixels](screens/pair-1280.png) · [Narrow layout](screens/pair-480.png) · [Researcher walkthrough](../../../researcher-quickstart.md)

## Repeat the check

Use the [same private Lab history](history.md#same-lab-store) at
bcc8b706c. Give fresh GPT-6.2 Sol Low readers separate output folders
and the same 180 second brief, public guide and local CLI. Run the two
readers concurrently. Collect the pre-check answer before any product
inspection. Count help in the CLI calls. The frozen tree matched
466232f3. No coaching or builds.

| Reader | Version | Citation, s | Finish, s | Calls | Product checks | Parser |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| E | a8d19d4b | 18.76 | 31.07 | 5 | 2 | Python |
| F | a8d19d4b | 15.81 | 31.01 | 5 | 2 | Python |
| G | 466232f3 | 14.63 | 26.04 | 4 | 1 | None |
| H | 466232f3 | 12.47 | 28.81 | 7 | 1 | None |

[Previous observations](shared-inputs.md#repeat-with-new-readers)
include two attempts to use unavailable jq. G read top-level help and
saw a truncated guide. H saw a noisy notes listing, inspected two more
help pages and cross-checked the general run listing. Neither reported
a failed command. Both identified the citation before checking products.
Both named the common input runs 530acc4c and 7064cfcd, reported high
confidence in attribution and limited the finding to the grid-24
validation waves. Both distinguished the author's reported narrowing
from the absence of any scientific assessment in the file check.
Neither validation pair reached 0.001. Setup, model usage and human
preference were unmeasured. Two attempts do not establish a timing win.

Use the [guide](../../../agent-workflows.md#inspect-an-earlier-local-build)
with the study checksum and IDs from the readable history. The list took
seven lines here. Each selection can use several plans. Verify only
after choosing both sets. The first and second receipt verdicts are
independent of the digest comparison between selections.

## Verification and failures

The three new tests first failed on the missing Python argument. During
implementation CLI output was still absent and a benchmark test wrongly
assumed elapsed time would match across runs. Fixed the fixture's clock
value and introduced a deliberate error of 1,000 on the second run.
Each assessment then matched its corresponding single check and the two
assessments differed. Two identical changed outputs agreed with each
other while both differed from the receipt. A shared control brought
four selected output occurrences down to three file verifications.
The source proposal and committed definition read each ran once.
A missing product and a code change identified the failing side.

A 64-test run flagged an irrelevant view flag in the summary and a
second sentence in the operation description. Corrected both. A
separate 47-test run logged OK but its shell exited 143 for an unknown
reason. Repeated in smaller groups. The 51 replay, history, operation
and HTTP checks, 31 saved case checks and 16 paired, input and case
checks all exited zero.

On the integrated revision the desktop and CLI returned identical
paired JSON and the CLI and Python agreed in both orders. Changing
a selection removed the previous result. A check against e2e08f37b
correctly refused changed source on the second side. Keyboard checks
covered both selections and the original single check. Digits current,
paired and empty views and the Lab coverage view also passed.

Both [historical replays](history.md#rehearsal) retained all seven
file verdicts, 1,782 equal statistics each and their distinct publication
states. No jobs ran. All 16 run records and eight current products
were unchanged. The current 594 shear, 234 transfer, 3,186 wave, 12 text
and 1,782 equal-duration statistics matched at the original tolerances.
The 25 objective lines retained the scientific misses.

The 29 trial and build checks passed. The integrated rerun passed 25
checks including paired history, stale evidence, permissions, catalog,
workspace refresh, export, dependencies and recovery. Counts overlap.

## Next experiment

Check the actual Git delivery before a recipient needs it. In the
[Digits repeat](frozen-variant.md#failures-and-recovery) one author
shared hashes and run IDs but left the replay receipt outside Git.
Another described exploratory run IDs alongside committed results.
Test whether a researcher can tell which comparison will travel,
where it will be found and which runs it cites. Preserve the option
to deliver ordinary code and a standalone verification command.
