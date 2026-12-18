# Has anyone tried this change?

[Protocol 5464414a](../plan.md#find-earlier-experiment-notes-before-choosing-the-next-test) · [Decision](../../../decisions/project-experiment-names.md#discover-earlier-work) · [Signed-in check](../experiment_notes_check.py) · [Reader brief](../prior-experiment-brief.md)

Two [earlier readers](receipt-predictions.md#choose-the-changed-model-and-the-baseline)
suggested testing distance weighting after seeing the same two eights
regress. The project already contained a negative result. At c4d618e1,
open **Experiment notes** on Train or Overview in the third Digits
recipient checkout at 40e0a8f. From the Git root, the corresponding
local command is `tu experiment-notes project`.

![The earlier voting experiment and its unchecked author report](screens/experiment-notes.png)

The author reports that weighting the five neighbors by inverse Euclidean
distance kept both errors and lost another correct prediction at 1242.
The receipt in study.json covers the original comparison. Its validation
match does not verify the weighted run. The [later three
replications](digits-full.md) used inverse **squared** distance. Keep
those results distinct even though their correct counts agree.

## Scope and regression checks

| Checkout | Committed reports found |
| --- | --- |
| Digits 40e0a8f | One inverse-distance step |
| Digits d2f17e8 | None. The author used a separate WEIGHTED.md |
| Digits 6526517d and 4f09fa58 | One weighted step each |
| Lab db5ff74e | Two quarter-step benchmarks with the same title and distinct targets |

All five returned texts matched Git byte for byte at the reported
revision. A separate file needs handoff directions. An empty list
cannot establish that an idea has never been tried.

The original desktop lacked the action. The first narrow Lab check
exposed the Definitions table stretching the whole Overview to 703
pixels. Its own scroll container now fits the available grid column.
Both signed-in checks passed again after integration. Keyboard
navigation preserved open notes at 480 pixels. The Digits receipt
kept its check time and omitted final status. Both views used one
request on first opening and one for explicit refresh. Ending the
session cleared the panel. All responses matched the CLI. Reading
the notes requested no additional receipt or prediction check.

The five earlier signed-in exercises also passed, covering the
original predictions, linked reports, matched and pending studies
and Lab return. The first operation-table check caught an existing
two-sentence summary for resume. After the wording fix the integrated
revision passed 87 Python checks across experiment creation, reports,
export, permissions, HTTP and Git snapshots, and 18 workspace read tests.

## Independent review

Two fresh GPT-6.2 Sol Low readers, S and T, started in separate
signed-in Train sessions on the same checkout. Their browser allowed
read-only inspection of the three validation runs. Each opened the
notes once, then checked study.json once with final omitted. Both
verified the two original regressions, returned to the receipt,
opened the weighted run separately and compared its saved predictions
to the checked uniform producer. Neither requested a build, final
files or outside help. The four run records were unchanged.

S looked for the later experiment among the two files on the original
receipt before opening its run. T tried the second occurrence of
the experiment name. That action timed out in the browser driver.
The first exact match opened the run. Both reported high confidence
in the stored rows. They distinguished these checks from verifying
the algorithm, repeating training or verifying the external data.

Repeat the comparison in that profile with the public Python interface.

```python
from tuldok_project import v1

with v1.Project("project") as project:
    compare = dict(run="fe47c80b", output="cases", key="case",
                   truth="truth", prediction="weighted", baseline="neighbors")
    for outcome in ("regressed", "both_wrong"):
        page = project.table("347fe932", "cases", compare=compare, outcome=outcome)
        print(page["counts"], page["rows"])
```

Both readers and the Python check found 360 pairs, no missing rows,
348 both correct, 11 both wrong, zero gains and one loss. The two
lost eights were still called ones. Both recommended retaining the
uniform vote and closing this proposal.

| Case | Truth | Uniform | Weighted |
| --- | --- | --- | --- |
| 1279 | 8 | 1 | 1 |
| 1409 | 8 | 1 | 1 |
| 1242 | 1 | 1 | 2 |
| 1202 | 3 | 5 | 8 |

The new brief explicitly asked readers to look for earlier work.
The earlier brief focused on the original receipt. This establishes
that a directed review is possible on this checkout. It leaves
spontaneous discovery, standalone advantage and human preference open.

## Check the same experiment after a rebuild

[Protocol bf28aeb6](../plan.md#check-a-later-experiment-in-a-fresh-checkout) · [Decision](../../../decisions/project-experiment-names.md#carry-the-evidence-for-a-later-experiment) · [Desktop check](../experiment_study_check.py) · [Reader brief](../experiment-study-brief.md)

The two producers above exist only in the original profile. From
40e0a8f I reviewed that same selection with the existing CLI.

```bash
name=exp_inverse_distance_1f327247873dfdbe
tu table project 347fe932 cases --compare fe47c80b cases case truth weighted neighbors --save-review ../choice.json
```

After reviewing the rows use `tu handoff project --review ../choice.json
--note "$name.md"` with the [five study fields](../../../agent-workflows.md#pass-the-comparison-to-another-researcher).
I saved the generated output at `project/notes/$name.md` in the
separate Digits clone on feat/voting-study. Commit cac97f5 added
only that file. The preview identified both producer revisions and
the independent study.json. The 13,762-byte local study80.bundle
contains full history. A clone matched the delivery commit. DATA,
the Python 3.12 environment with NumPy 2.5.4 and all products stay
outside the bundle.

At 7953493a the named study could already replay with an explicit
path but experiment discovery returned only README.md. With Tuldok
fed4fa2f read `tu experiment-notes project` or open **Experiment notes**
in Train or Overview. Expand the weighting question. Read the author's
interpretation and choose **Check validation study and show rows**.

[Empty profile](screens/experiment-pending.png) · [Rebuilt comparison](screens/experiment-study.png)

### Reproduction

I used a fresh Git checkout, profile, database and store. Another
empty profile came from the bundle clone. Both showed two missing
validation producers. Declining the build on closed input created
zero runs. For the authorized check I reviewed the commands, CPU
limits and DATA digest, then repeated with confirmation. The
equivalent interactive sequence from the Git root is

```bash
name=exp_inverse_distance_1f327247873dfdbe
note="project/notes/$name.md"
tu resume project "$note" --view
tu resume project "$note" --view --build --connect cpu="$CPU" --env DATA="$DATA"
tu resume project study.json
tu resume project study.json --build --connect cpu="$CPU" --env DATA="$DATA"
tu resume project "$note" --report
```

| Method | Cited run in the new study | Rebuilt run | CSV SHA-256 prefix |
| --- | --- | --- | --- |
| Inverse distance | 347fe932 | c73d5087 | 6ccf547b31be |
| Uniform | fe47c80b | 2a5ccad9 | 75a2798b243b |

Both full digests matched. The original receipt then required only
the centroid, produced by 23886c7f. It reused 2a5ccad9. Both validation
checks matched with zero jobs remaining. The original final panel
was omitted and the new study declares no final panel. The three
local runs are distinct from the cited runs. The author's private
input history is unavailable here.

The desktop and Python agreed on the saved comparison and both file
records. The public table calls using the rebuilt IDs confirmed the
four cases above. On both the pending and matched screens the earlier
receipt retained its check time and scope. One explicit study read
and one comparison sufficed. Returning to the receipt made no new
comparison. Keyboard checks included a 480-pixel screen. The original
README-only Digits and Lab deliveries still opened, as did linked
evidence and matched and pending validation studies.

### Independent review of the rebuilt study

Fresh GPT-6.2 Sol Low reader U used only the signed-in Train session.
U opened Experiment notes, corrected two exact-label timeouts in
the driver and read the README and study. U checked the two local
and cited producer pairs above, rejected the recovery claim, found
all four cases and retained uniform voting. U correctly distinguished
an expected DATA digest from reading the archive, and expressed high
confidence in the stored rows alone. No assistance, final selection,
new run or change to the three run records occurred.

Finding the cases took 17 **Next rows** actions after the initial
check. Each action requested another receipt comparison. This is one
reader on a rebuilt delivery, with no preference or productivity result.

### Verification notes

The first study tests and the browser failed on missing discovery.
I corrected two test mistakes. A benchmark citation lacked its subject,
and the CLI test compared unique names from two separate invocations.
The combined Python process ended with status 143 after 55 passes.
The interrupted case and remaining cases passed in smaller groups,
as did the replay checks. All 99 distinct tests across these runs
passed. The integrated candidate passed 32 focused Python checks
and 18 workspace read tests. Browser checks included a clean bundle
profile and a separate rebuilt profile. No broader scientific panel
was run for this change.

## Go directly to the rows behind the result

[Protocol 0fba9669](../plan.md#inspect-errors-directly-from-a-saved-prediction-comparison) · [Decision](../../../decisions/project-replay-coverage.md#inspect-outcomes-from-a-saved-prediction-comparison) · [Keyboard check](../experiment_study_check.py)

At f0e0efd7 open the same checked study. Under **Classification
errors**, choose **Regressed** to inspect 1242 and **Both wrong**
to find 1279 and 1409. Use **Back to study** after each inspection.
For one row enter its ID in **Exact case ID**.

![The saved view with direct outcome and case choices](screens/study-filters.png)

The original browser test could not find the action. On the first
implementation the test expected the raw outcome token `both_wrong`
in a cell. The table displays “both wrong”. I corrected the display
assertion and compared every displayed row with the table response.

Each of the three selections requested one paired table using the
checked local producers and their four mapped columns. No product
list or new receipt check was needed to return. Case 1409 was opened
from the second page at 480 pixels. Returning restored rows 21–40.
A simulated baseline hash mismatch removed the shortcuts. The
unbuilt study also had none. The original receipt still returned
with its earlier check time and scope.

Seven signed-in exercises passed after integration, including the
pending study, aggregate Lab, earlier Digits prediction comparison,
linked reports and validation controls. All 18 workspace read checks
and 11 output table and study checks passed.

### Independent use of outcome filters

Fresh GPT-6.2 Sol Low reader V received U's brief and the same
rebuilt checkout in a new browser session. V read the README and
study, selected **Both wrong**, then **Regressed**, returned to the
study and checked the sources and expected inputs. V identified the
four rows and all local and cited producers, rejected the recovery
claim and recommended keeping the uniform vote.

| Reader | Receipt inspections | Next rows actions | Paired table requests | Driver timeouts |
| --- | ---: | ---: | ---: | ---: |
| U before | 18 | 17 | 0 | 2 |
| V after | 1 | 0 | 2 | 1 |

V's shortened title timed out. The full label worked without help.
V expressed high confidence in the receipt matches and rows, and
left actual input lineage unverified. The browser log starts on
Train, though V described the path as Overview. Both screens offer
the same controls. No final files, builds or edits were requested.
The three run records remained unchanged.

This compares two individual navigation paths. It establishes
neither a time advantage over standalone development nor human
preference.

## Share the displayed predictions

[Protocol 26e44fe7](../plan.md#carry-a-reviewed-prediction-comparison-from-train-into-a-portable-validation-study) · [Decision](../../../decisions/project-study-handoff.md#carry-a-displayed-comparison-into-a-study) · [Signed-in test](../study_handoff_check.py) · [Walkthrough](../../../researcher-quickstart.md#share-a-prediction-comparison-from-train)

Before 007843d8, Train could draft one case. To share the whole
comparison at 40e0a8f I supplied two producers, the output on each
and four column roles again in the [CLI](#check-the-same-experiment-after-a-rebuild).
At a4499c44 the browser carried all eight choices. The author still
writes the interpretation, checks the filename and decides what to
commit. The optional filename suggestion comes from the experiment
layout. It cannot detect an existing file at the download destination.

![Reviewing the weighting experiment and draft in Train](screens/train-study-draft.png)

### Results on the local candidate

- Starting on page two I left an unapplied edit to the selected predictor.
  The review used the displayed weighted votes against uniform, across all
  360 pairs. Opening and paging issued zero review or handoff requests.
  Prepare made one review request. Each explicit preview used that review.
  With the same five author fields, Python, a fresh CLI handoff, the
  download and the study committed at cac97f5 agreed byte for byte
  (4,781 bytes, SHA-256 prefix c136fe9cba45).
- Two recipients at cac97f5 opened the actual download. The empty store
  showed two missing builds. The rebuilt store matched different local
  producers with zero jobs needed. Regressed opened case 1242, truth one,
  uniform one, weighted two. Both checks left final undeclared. Neither
  started a run.
- On the earlier [five-neighbor comparison](screens/train-study-controls.png)
  at 166ca6b a separate check-controls.md retained both agreement controls,
  the DATA input name and both regressions. Controls covered all 360
  pairs. Changing the predictor showed a new comparison without the prior
  controls or draft. The author must supply additional controls or input
  hints for a different comparison through the documented agent tools.
- An invalid path produced no download. Editing invalidated the preview
  even when a real response arrived late. A session change removed the
  editor immediately with a preview outstanding. Checks included keyboard
  navigation and overflow at 480 pixels. Author note directories and run
  listings stayed unchanged.

### Verification and limits

The initial test raced the first page. Waiting for the paired table
exposed the missing Prepare action on the earlier revision. The control
exercise initially observed an ordinary table response. Matching the
explicit review request resolved the ambiguity. A separate regression
caught a suggested baseline.md for an ordinary step. The shared rule
now omits that suggestion and ones that exceed the filename limit.

After integrating 007843d8 and a4499c44 locally, 27 Python checks
and 18 workspace read checks passed. Twelve signed-in exercises passed,
including the two authors, two download recipients, single-case author,
two experiment readers, prediction inspection, linked reports and three
receipt checks across Digits and Lab. The Python checks include refusal
of a replacement producer. This was a scripted transfer using an existing
interpretation. It provides no independent author or preference result.

## Independent study author

[Protocol 64156e64](../plan.md#observe-an-unfamiliar-author-sharing-a-validation-decision-from-train) · [Author brief](../train-author-brief.md) · [Public instructions](../../../researcher-quickstart.md#share-a-prediction-comparison-from-train)

Fresh GPT-6.2 Sol Low author W began on Train at 40e0a8f with the
existing validation runs. W read the public guide, opened the
inverse-distance step and selected uniform voting as the baseline.
One click on a static heading had no effect. W selected the four
column roles, found 1279 and 1409 separately, checked the one
regression and returned to All before preparing a study. W read
the Markdown preview, retained the suggested experiment filename
and downloaded it. Eight table reads included one explicit review.
There was one preview and one download. W requested no help and
reported no material waits. The driver recorded no action errors,
denied requests or final inspection. The same four run records remained.

W recommended keeping uniform. Both rules called the two eights
ones. Weighting lost case 1242, a one classified as two. Counts
agreed with both CSVs, including 348 jointly correct and 11 jointly
wrong, zero gains and one loss. W expressed high confidence in the
observations and identified the single split as a limitation.
W proposed inspecting neighbor labels, distances and vote margins
before a separate development-split comparison.

I reviewed the 5,583-byte download for sensitive content and confirmed
byte equality with the preview. In a private branch of the Digits
delivery, d0484fd added only the named study under project/notes.
The existing receipt and earlier decision were unchanged. A local
14,157-byte full-history bundle cloned successfully. On that clone,
`v1.read_experiment_notes` found the unchecked study before any
product inspection. The printed selection included both validation
steps, the full pair and a pinned DATA prerequisite. Passing the
download to `Project.resume` with `report=True` in separate profiles gave

| Profile | Validation | Jobs needed | Weighted / uniform runs |
| --- | --- | ---: | --- |
| Empty | Unchecked | 2 | None |
| Original | Matched | 0 | 347fe932 / fe47c80b |
| Earlier independent rebuild | Matched | 0 | c73d5087 / 2a5ccad9 |

I checked the two product digests in each populated store, keyed
both CSVs by case, verified all 360 truth labels and recomputed both
error sets and the three predictions. The original receipt still
matched on validation. No final comparisons or new jobs ran.

This was one independent agent using the signed-in local desktop
through a restricted Chromium driver on Linux, Xvfb, 1366 × 768,
GPU disabled. The driver provided visible text, form controls and
file download. I handled Git after the download. Human preference,
visual appeal and unaided Git authoring remain unmeasured.
