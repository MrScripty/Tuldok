# How much evidence did the two validation runs share?

[Registered protocol](../plan.md#identify-shared-inputs-behind-two-matching-runs) at 712471cf · [Same reader brief](../identity-reader.md) · [Earlier readers](producer.md) · [Design and rollback](../../../decisions/project-history.md#comparing-recorded-inputs)

**Both fresh readers identified the same training bank and the recorder
that made it.** The receipt cites adb1cf12. Run 1143e515 at the same
revision produced identical bytes. These checks show one additional
matching validation report using the same inputs. They cannot establish
two independent reproductions.

| Input | Run | Distance from each validation report |
| --- | --- | --- |
| datasets/shear-wave-v2-train | 530acc4c2bcc4fef8d9fd4ecfe57ba3b | Direct |
| steps/shear-wave-v2-recorder | 7064cfcd1aae478194933cbccc7946a4 | Two steps |

[Desktop comparison](screens/shared-selected.png) · [Narrow window](screens/shared-compact.png) · [CLI procedure](../../../agent-workflows.md#inspect-an-earlier-local-build) · [Result fields](../../../contracts/script-v1.md#saved-study-history)

## Repeat with new readers

Use the [same private Lab store](history.md#same-lab-store) at
bcc8b706c. Keep all three local validation runs. Give two new GPT-6.2
Sol Low agents separate output folders and the same 180 second brief,
guide and installed CLI. Run concurrently. Keep the project read-only.
Record the cited run before checking any products. Count all tu calls,
including help. The frozen product tree matched a8d19d4b.

| Reader | Citation before checks, s | Finish, s | CLI calls | Shared inputs reported |
| --- | ---: | ---: | ---: | --- |
| E | 18.76 | 31.07 | 5 | Training bank and recorder |
| F | 15.81 | 31.01 | 5 | Training bank and recorder |

Both used help, summary, history and two checks by plan ID. Each
selected the correct producer before either check. Neither needed an
extra run lookup. Both corrected the proposed sentence, expressed high
confidence and separated the author's interpretation from the file
checks. Both reported narrowing for the two registered grid-24 validation
pairs and that neither reached 0.001. No final panel was checked.

Only one of four [earlier readers](producer.md#four-fresh-readers)
mentioned the shared bank. The cohorts are small. Listing and guide
changes also intervened. Setup, model usage and human preference were
unmeasured. These observations cannot establish a productivity gain.

Both new readers encountered truncated help or guide output and the
absence of jq. Both recovered using installed Python without assistance.
All six readers still matched the plan IDs to the reports and compared
separate replies by hand.

## Verification

Initial tests counted a source snapshot as an input and removed a file
needed for historical verification. The corrected tests count each
input directory separately and require refusal before restoring the
original file. All three then failed on the absent input history.
The first 14 focused checks passed after implementation. During
development 44 study, lineage and case checks and 53 replay, history,
service, HTTP and recovery checks passed in separate private profiles.

A same-producer check does no extra history lookup. Rebuilding just the
output requires one query for the displaced producer. Rebuilding the
model retains only the dataset in common. Rebuilding the dataset
removes that overlap. Missing, scratch, adopted or inconsistent records
and truncated chains leave overlap unknown. Inputs with different run
IDs can still contain identical data. No cited product file is opened
to infer the shared history.

On the integrated revision, 17 case and history checks and 17 service,
catalog, workspace, export, dependency and recovery checks passed.
Desktop and CLI results agreed for the Lab and for paired and empty
Digits projects. The selected comparison fit at a 480-pixel viewport.
A changed source correctly blocked inspection of the middle Lab build.

Replayed the [two historical comparisons](history.md#rehearsal) with
zero new jobs. Each retained all seven file results and 1,782 matching
statistics. The repair still lacked a comparable publication. The
original study matched the publication. That separate receipt cited
four runs absent from the store. Its seven files returned four
unavailable input histories, one per distinct producer. A check of
the repair's cited runs returned none. The 16 run records and eight
current products were byte-identical before and after inspection.

The current 594 shear, 234 transfer, 3,186 wave, 12 text and 1,782
equal-duration statistics had zero differences at the existing
tolerances. All 25 objective lines retained their original verdicts,
including the scientific misses.

## Next experiment

Test a compact comparison of the two explicitly selected runs. Keep
the citation, file agreement, shared inputs and unassessed claims
together. Measure whether readers can review both without writing
a parser or cross-referencing separate replies. Preserve the existing
one-plan check and never select a second run implicitly.
