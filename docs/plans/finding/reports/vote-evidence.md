# Why did distance weighting lose a correct vote?

[Registered extension](../plan.md#follow-the-researchers-question-from-three-predictions-to-their-training-examples) · [Independent author](experiment-notes.md#independent-study-author) · [Browser check](../vote_evidence_check.py)

Keep the uniform rule on this validation evidence. Both rules called
the two eights ones. Weighting gave two a narrow lead over one on
the third case. A single validation split and three cases chosen after
inspection cannot establish how frequently that happens for new writers.

| Case | Truth | Nearest labels in order | Uniform winner and lead | Weighted winner and lead |
| --- | --- | --- | --- | --- |
| 1279 | 8 | 8, 8, 1, 1, 1 | 1 by 20 points | 1 by 12.46 points |
| 1409 | 8 | 1, 8, 8, 1, 1 | 1 by 20 points | 1 by 18.47 points |
| 1242 | 1 | 2, 4, 1, 2, 1 | 1 on a tie | 2 by 1.95 points |

Lead is the difference between the two largest vote shares in
percentage points. On 1279 the two closest training examples were
both eights. Weighting increased their share to 43.77%, still short
of the three ones. Training rows 739 and 823 voted for one on both
eights. On 1242 two ones and two twos tied under equal weights.
The original smaller-digit rule selected one. The nearest example
was a two, and the combined weights of the twos exceeded the ones.

## Inspect the evidence

Use the separate Digits delivery at dfc2f95. Under **Train** open
**Open report** and choose the question about two mistakes and
a third. Read the report, then **Check validation study and show rows**.
The checked vote table below came from the fresh recipient. Input
history on the author's machine remains unavailable. Five file matches
establish reproduction of these outputs. Scientific interpretation
remains with the reader.

![Checked margins from both votes](screens/vote-margins.png)

Choose **Inspect CSV** for the diagnostic's **neighbors** file. Each
row gives the case, rank, training row, label, squared distance and
normalized weight. **Back to study** returns to the three decisions.
Choose **Show figure · examples** for a visual check. Look across
each row from the validation digit to the five training examples.
Compare the class labels, training IDs, distances and individual
shares with the table. Use **Actual size** to read the small labels.
The drawing stays local. On earlier versions, find examples.svg
in the diagnostic directory with `tu products project`.

## Replay from Git

The local votes84.bundle is 24,599 bytes and includes full Git
history. Use branch feat/vote-evidence. The integrated copy is
rc/vote-evidence in the separate Digits author checkout. This
delivery extends 40e0a8f with W's downloaded study d0484fd, protocol
87c9628, implementation 8abbde0, independent check and findings
2df2f07, and named diagnostic study dfc2f95. The original steps,
protocol and receipt remain unchanged.

Supply the registered digit archive and installed Python 3.12 with
NumPy 2.5.4. Use a private profile and a trusted local working copy.
Review the commands, inputs, digests and limits before authorizing
the validation build. No final work is needed.

```bash
name=exp_vote_evidence_6593317ebae3a659
note=project/notes/$name.md
tu experiment-notes project
tu resume project "$note" --view
tu resume project "$note" --view --build --connect cpu="$CPU" --env DATA="$DATA"
tu resume project "$note" --report
tu products project
```

Set OUT to the diagnostic directory shown by products and run
`"$CPU" -B -m "$name.check" "$DATA" "$OUT"`. The experiment README
also gives the ordinary Python command using the two input CSVs.
No model weights, images, generated tables, environment values or
database state are needed in Git.

## Verification

Tuldok aed84562 registered the extension. The author used
`tu experiment`, `tu sources` and `tu script` with two named CSV
inputs. The original two validation products matched W's report.
The reviewed build reused both and ran only the diagnostic.
A separate invocation with ordinary Python and no Tuldok imports
gave identical output bytes. The recipient cloned the bundle into
a clean profile with a fresh database and store, read the two
studies, reviewed the proposed three steps and rebuilt all three.

| Producer | Author | Recipient |
| --- | --- | --- |
| Uniform | a665d3b4 | 7b878c46 |
| Inverse distance | 3a367a0a | f3abfece |
| Vote details | 07dd446f | 0d4ff14f |

Both managed runs and the ordinary invocation agreed on votes.csv
(163 bytes), neighbors.csv (548 bytes) and examples.svg (50,314
bytes). The diagnostic checked each vote against the two input
tables across 360 validation rows. The separate integer-distance
audit reproduced all three decisions, 15 ranks, identities and
shares, six margins within 1e-9, and every pixel of the 18 displayed
images. I also inspected the rendered image locally. The initial
test failed on the absent module. All 11 project tests passed on
the implemented version and again in the clean checkout.

The signed-in Linux desktop check used Chromium with GPU disabled
under Xvfb. Both profiles exposed the same two studies and five
checked files for the diagnostic. The test compares the browser
with public Python results, follows all 15 neighbor rows and
returns at 480 pixels without another receipt inspection. Both
studies matched with zero jobs remaining in both stores. Final
was undeclared in both studies. The diagnostic and its table used
the existing framework.

## Inspect the figure in Train

[Registered check](../plan.md#inspect-a-project-generated-illustration-alongside-the-checked-evidence) · [Decision](../../../decisions/project-step-figures.md) · [Reader brief](../figure-reader-brief.md)

After protocol b9489fa7, Tuldok 7cbd8076 added an explicit figure
read. The author and rebuilt recipient now expose the same drawing
under the checked rows. The server captures the selected bytes
during one product verification pass. Opening the study alone
issues no figure request. Showing, hiding, reopening and returning
from the neighbors table used one figure request in total. A new
check reads the product again. Inspect permission still applies.

Both signed-in browsers matched every pixel of the 1140 × 792
drawing against the pinned local original in Chromium. The SHA-256
of examples.svg was
`86ddc2b917205d5504c89f829d7ad3c06bdde5cd97a1a003bdba79bf0285f74c`.
The drawing stays outside Git with the source data. The tests used
the keyboard, checked fit and full size at 480 pixels, rejected a
wrong file digest, recovered on retry and discarded a delayed run
drawer response across a session change.

The initial tests lacked the operation and the browser lacked the
control. Both early narrow views overflowed before the sizing rules
were in place. Comparing screenshots depended on fractional layout
positions, so the test compares intrinsic image pixels. Tuldok’s own
ranking chart also exposed an unsupported alignment style. The preview
drops that one hint and preserves the label text in both themes.
Arbitrary styles remain unsupported.

At 7cbd8076, the 24 Python figure, service, HTTP and chart checks,
13 table and case checks and nine replay and saved-view checks passed.
The 18 JavaScript workspace read tests passed. Seven signed-in checks
covered both drawing profiles, empty and rebuilt recipients, the
earlier Digits and Lab reports and a case note.

### Reading the evidence independently

X, a fresh Sol Low reader, chose **Open report** first. The test
bridge continued reporting a picker even after Escape. X consulted
the guide and used screenshots to reach the validation study. A
shortened title failed the bridge’s exact-text click. I supplied a
fresh browser with the Escape handling repaired. Count this attempt
as assisted. X issued 16 commands in the first session and 18 in
the second, including page reads. X checked the drawing, all 15
neighbor rows, all three pairs of local and cited run IDs, then
the earlier study’s one regression across 360 paired cases.

X correctly explained why training row 96, an eight with 22.45%
of the vote, could lose to the three ones. X identified 823 and
739, explained the tie on 1242 and recommended uniform voting
with high confidence in the checked values. X distinguished the
unavailable input history from the file matches and reported no
material wait for validation.

[Repeat protocol](../plan.md#distinguish-project-studies-from-files-in-train)
7287cd3e preceded the change at 9524e1c9. Train now distinguishes
studies already in Git from a file the reader brings separately.

![Project studies and separate files on Train](screens/study-sources.png)

Y, a fresh Sol Low reader, chose **Experiment notes** first and
completed the same task without help. In 25 browser commands Y read
the protocol and the study, opened the picture, checked 15 neighbors
and identified all six run IDs. Y reconstructed the paired comparison
from the two input tables and found 1242 under **Regressed**. Both
readers got the three cases and the 11 versus 12 errors right. Y
also recommended keeping uniform voting for now and expressed high
confidence in the checked results. Y reported no deliberate waits.
A shortened title timed out on exact matching, the first screenshot
required scrolling to see the picture, and Y initially tried the
comparison from the neighbor table.

The initial order assertion failed before the change. I mistakenly
ran the single-note test in the original control project without that
experiment. The correct 40e0a8f fixture passed. At 9524e1c9 the
single-note, original report, empty and rebuilt study routes, Lab
notes and report, author drawing and 18 workspace read tests passed.
The three recipient run records were unchanged after each reader.
No final check, build, download or project edit occurred in the reader
sessions. These are individual agent observations. Human preference
and the effect of the label change in isolation remain unmeasured.

## Keep two studies open for comparison

X went back to Experiment notes to open the earlier paired
comparison. A completed file check already supported a return trip,
but opening a second project study displaced the first. After
[registration](../plan.md#return-to-a-checked-study-after-inspecting-another)
at f948cd47, 1a5718a9 extended **Previous check** to both sources.
The original browser test failed waiting for a study timestamp.

To repeat, check the diagnostic and show the examples. Use the
named **Open report** link to the inverse-distance study, check its validation
rows and advance to rows 21–40. Press **Previous check** to see
the original drawing and time. Press it again to see the second
page. **Check study again** requests a current read. Leaving
during that read cannot turn the pending result into a saved check.

At the integrated revision, the [drawing check](../vote_evidence_check.py)
passed on both author and recipient. The keyboard round trip at
480 pixels added zero requests for the notes, comparison, figure or
table. Each navigation kept the correct study. The test held a
recheck in flight, switched back and released it without replacing
the displayed rows. A session change cleared the selection.
The [file and study check](../experiment_study_check.py) passed in
empty and rebuilt profiles, including a rejected recheck. The
original Digits and Lab file checks and case-note route passed,
as did all 18 JavaScript workspace read tests. The recipient's
three run records were unchanged. This return trip has browser
coverage only. Neither reader tested the later navigation change.

## Open a specific report directly

[Protocol b6c98fd2](../plan.md#open-a-report-with-or-without-a-selection) · [Decision](../../../decisions/project-replay-coverage.md#open-a-known-report-or-let-the-reader-choose) · [Guide](../../../researcher-quickstart.md#open-a-report-in-train)

At b95e6419, **Open report** in the owner’s Train view offers the
project studies and notes. **Choose file** still works immediately
for a separate file. Open the diagnostic and check validation.
Under **Other studies of these steps**, use the named link for
the inverse-distance study. It opens the author’s report directly
and focuses its question. Close it to return to the diagnostic or
check validation to see its own saved comparison. This uses the
same report card and check as choosing from the project list.

![The named voting study opened without a file picker or an evidence check](screens/direct-report.png)

The link means the reports concern the same step. It makes no claim
about the producing run. In this example the earlier comparison
cites uniform fe47c80b and weighted 347fe932. The diagnostic cites
a665d3b4 and 3a367a0a. Check **Sources and runs** on each report
before relying on a link.

The initial test timed out waiting for project notes because the
button still invoked the system file picker. The first direct view
left the other study's results visible underneath, so opening a
named report now hides those results until the reader returns or
checks the new report. The test exercises keyboard focus in both
directions, 480-pixel layout, closing and reopening, an empty
refresh and a detached link. Neither opening nor closing the named
report added a request for notes, tables, images or validation.
The earlier file route remains available when no reports are listed.

On the integrated revision, 11 signed-in exercises passed across
the two vote projects, empty and rebuilt study recipients, Digits
controls and handoffs, earlier notes and the Lab report. All 18
workspace read tests passed. The other historical scripts whose
file button changed were syntax checked. The entire historical
browser suite was not repeated.

Z, a fresh Sol Low reader, used **Open report** without help. Z read
the diagnostic protocol, opened the drawing and two CSVs from the
run, then checked the project study. Z identified all six run IDs,
the three diagnoses, both shared training rows and the limits of the
evidence. In 31 browser commands Z also reconstructed the paired
comparison, filtered the regression and the persistent errors, and
recommended keeping uniform voting. Z reported high confidence in
the local numbers and no deliberate waits. Run history was unchanged.

Z used the manual comparison and did not follow the named report
link. This confirms the chooser worked for one unfamiliar agent.
The direct route has scripted evidence only. There is no observation
of human preference.

After 1d87f261 the first keyboard order test failed because Tab
from the named link skipped the earlier comparison fields. At
7436400f related studies precede the manual comparison. Tab from
the link reached the changed output selector and Shift+Tab
returned to the link in both vote profiles. The same 11 browser
exercises and 18 workspace tests passed again at the committed
revision. Independent discovery of the new placement is open.
