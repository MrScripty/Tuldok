# Which run did the study cite?

[Registered checks](../plan.md#distinguish-a-cited-run-from-another-local-match)
at 406f80df · [Brief](../identity-reader.md) · [Fixture](history.md#same-lab-store)
· [Shared decision](../../../decisions/project-history.md)

**Two reports matched. Only one came from a different run.** The
receipt cites adb1cf12. Run 1143e515 produced identical bytes earlier
at 79be7ddad. Both used the same training bank run 530acc4c.
The file comparison does not establish independent replication.

## Four fresh readers

Use the local Lab checkout at bcc8b706c with the same three successful
validation builds retained across the branch changes. Keep final
work out of the exercise. The CLI and the public agent guide were the
only product instructions. Run the two readers per group concurrently
with separate output folders. Record each invocation of tu, including
help. Review unsuccessful searches in the observations. Time the three markers in the brief.
Give each reader 180 seconds. The public CLI serializes access to the
shared private project. Run lists were byte-identical before, between
and after groups. No reviewer supplied hints. All readers used GPT-6.2
Sol Low and reported high confidence in the local matches.

| Reader | Product | Citation before checks, s | Finish, s | CLI calls | Evidence for citation |
| --- | --- | ---: | ---: | ---: | --- |
| A | c3d60051 | 20.33 | 33.04 | 7 | Markdown receipt and history |
| B | c3d60051 | 14.33 | 34.48 | 13 | Note and run JSON |
| C | b5256664 | 19.76 | 28.24 | 9 | Summary and labeled history |
| D | b5256664 | 14.04 | 29.88 | 5 | Summary and labeled history |

Each reader correctly identified the cited run before inspecting
products. Each then checked both plans separately and rejected the
claim of two independent reproductions. A described one other local
reproduction and used “independently matched” in the response.
That wording overstates what the files prove. B traced both runs to
the same input. C and D explicitly withheld independence. All four
limited the claim to the validation waves at grid 24 and separated the
reported narrowing from what a hash verifies.

Both initial readers had to join the note to a separate listing.
A's search in discovery JSON failed. B's search in the default run
table failed. The second pair used the labels but still cross-checked
run IDs manually. C also searched the default run table in vain.
D tried jq, which was absent, and read the JSON directly. Broad guide
or file listings produced truncated output. No build or external tool
installation was needed. Setup and model usage were not measured here.
With two attempts per version and no initial identification failures,
these observations establish neither a time saving nor a productivity win.

## Product changes

At b5256664 the saved study and summary expose cited runs without
opening the store. History compares run and commit for each target
and subject. The same reader labels each file in a receipt comparison.
It rejects a matching ID with contradictory commits. A separate
file digest check establishes agreement. The receipt and the original
comparison runs map keep their existing meaning. Trial comparisons
still refer to the original working files.

[Build selection](screens/identity-plans.png) ·
[Checked earlier producer](screens/identity-selected.png) ·
[CLI](../../../agent-workflows.md#inspect-an-earlier-local-build) ·
[Result fields](../../../contracts/script-v1.md#saved-study-history)

After the reader exercise, [revision checks](../plan.md#find-the-revision-in-run-history)
at d72c0ca1 reproduced the two failed searches. Revision 83485c23
appends a 12-character Git revision to tu runs. The list and single
run view share the code source decision. Scratch and adopted records
are labeled explicitly. The text query reads eight columns instead of
21 from each row. Full JSON is unchanged. Readers did not test this
later change.

In the three-row step listing a search for 79be7ddad went from zero
hits to exactly adb1cf12 and 1143e515. The full listing gave the same
two hits for that step. All 16 IDs, ordering and abbreviated revisions
matched the full JSON. Only the final column changed in the step table.

## Verification

Four focused tests first reproduced the absent identity fields.
All passed after implementation. The 51 replay, history, service and
HTTP tests passed. A 44-test run logged OK but its shell exited 143.
The cause is unknown. Repeated all 31 study tests and 13 trial tests
in separate profiles on the integrated revision. Both exited zero,
including five overlapping replay and history checks with the trials.
The browser checks covered both run identities, an incompatible build,
the current assessment, paired Digits rows and an empty store.
The two Lab receipts retained all seven file records each with only
the new producer annotation added. The 16 runs and eight products
were unchanged. The earlier revision had different producers for
all seven outputs. The repair cited its own producers for all seven.

Three listing assertions failed on the old table as expected. Seven
checks passed on the new table and again after integration. Another
21 passed on the integrated tip including overlapping identity checks,
catalog compatibility, inspection permissions, export, dependencies
and recovery. The 594 shear, 234 transfer, 3,186 wave, 12 text and
1,782 equal-duration statistics still had zero differences at the
original tolerances. All 25 scientific objective lines were unchanged.

## Remaining work

All four readers compared two responses by hand. Only one reported
the shared training bank. Test whether showing common input runs
alongside the two local matches helps readers assess independence.
Keep a missing local producer distinct from an input known to differ.
