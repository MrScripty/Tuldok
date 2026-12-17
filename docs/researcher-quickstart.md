# From a question to a shared finding

See the [worked examples](plans/finding/reports/walkthrough.md) for a reproducible miss,
a difficult message and a validation-only follow-up.

Start with a trusted Git checkout, a compatible installed interpreter
and [Tuldok’s local desktop setup](research-projects.md). Approving a
build runs project code on your machine. Check the commands, data rights
and dependencies before you proceed.

1. **Open and understand.** In the desktop picker choose Open project,
   select tuldok.json and open the workspace. Use Get sign-in code and
   enter it in Session. Look for a saved decision on Overview. If
   the author supplied a Git handoff instead, use **Read full handoff**
   to see the comparison and its limits. For a separate JSON or Markdown
   receipt, use **Check local files**. If HANDOFF.md already has a receipt,
   use **Check another receipt** to select the additional file.
   **Read selected file** opens a local copy. Look for limitations
   and proposed experiments. Choose the file again after edits.
   Selecting a check sends that same copy to the workspace. Each
   result shows its filename. Compare its targets with the report.
   You can visit Benchmarks and return to Overview. With the same
   session and Git handoff, **Last file check** shows the earlier
   comparison. Check again for current results. Select the file again
   to pick up edits to the file itself.

   Before proposing another run, choose **Experiment notes** in Overview
   or **Open report** in Train as the owner. Read the experiments recorded in Git and
   look for the same cases or hypothesis. **Refresh notes** reads the
   latest commit. These are author reports. A validation match for
   the selected receipt does not verify a later experiment. Check
   the handoff for reports saved outside the experiment directories.

   When an experiment has its own validation study, select its question
   and choose **Check validation study** or **Check validation study and
   show rows**. Train checks that Git copy against local products.
   Different run IDs are normal after a rebuild. Compare file matches
   and errors before accepting the interpretation. If an earlier
   receipt was open in Train, **Previous check** restores its result.
   Use **Check validation** for development or **Check validation and final** to
   inspect a frozen comparison. Neither starts a build. Look for
   **Final matched** before claiming a final file match. If the results
   share input runs, expand that list. A direct input can be the fitted
   model. Look further upstream for training data. Reusing the same fit
   means two evaluations tell you nothing about variation across fits.
   Expand misses and producing runs to challenge the result. When every case
   passes a fixed limit, use **Maximum** for a ceiling or **Minimum**
   for a floor to inspect the case closest to the limit. In Overview
   or Benchmarks, press Enter on a measured example to check the exact
   local run and see its saved prediction beside the reference. Expand
   **Code, settings and inputs** for the source revision. For a relative
   limit, inspect the control too. Press the example again to close it.
   Reopening shows the same snapshot. Run the file check again for
   fresh evidence. A newer run cannot silently replace the checked one.
   **Needs you** lists unsaved benchmark summaries separately from
   changes to result files on disk. A pending summary can coexist
   with a matching receipt. **Git summary comparison unavailable** means
   Tuldok could not compare registered statistics with a published
   summary. Read the reason. An author can share the checked outputs
   by receipt without publishing the summary. Search for a question or ID.
   You can type while **Reading summary…** is visible. Tab
   to a match and press Enter. Read the description, case count and
   evidence status. For a blank project use New project in an empty Git
   destination, then New definition to import data or define a runtime.
2. **Check the evidence.** On Benchmarks, read the shared finding first.
   When opened from Overview, the saved description appears while local
   measurements load. You can use the table and charts during **Checking
   local evidence**. Wait for the assessment before reporting a match.
   **Reproduction pending** means local verification is still needed.
   Historical measurements
   can explain an older chart when its producer cannot be verified. Check
   the cited revision and use Review study plan to get local measurements.
   Read the metric count and tolerances. The summary file can differ because
   of timing, metadata or other values outside the statistical comparison.
   A numerical match can coexist with missed scientific targets.
   Read the statistic named beside the Git revision and check the measured
   value against the limit. Changing Statistic changes the table and subject
   drawer. The registered comparison stays fixed. After you return to
   Overview, the current assessment also flags missed or incomplete objectives.
3. **Try a change.** Choose Branch study. Give it a new ID and a prediction.
   Review inherited inputs, case count, runtime, argument lines and sources.
   If a subject argument is blank, check **When the argument is blank**.
   **Use the subject ID** leaves the argument unspecified. **Pass an empty
   string** passes a zero-length argument. A multiline subject argument
   stays one argument. If a command token already contains a line break,
   the command editor shows a JSON array with one string per argument.
   Check the inherited settings, especially the seed. If Tuldok asks for
   exact JSON number support, reopen the study in a current browser.
   Update any literal benchmark ID the evaluator writes. Set the subjects,
   units, direction and targets. Set both replay tolerances on deterministic
   metrics. Leave both blank for descriptive timing. Keep new study validates
   the copy. Check the unsaved counts and any other pending definitions.
   Save writes all kept edits, removals and annotations. Edit study changes
   the selected study. Its Branch study button starts a separate experiment.
   Expand Definition source for JSON. For new model settings first use
   Branch from here on the recipe, edit its form, keep and save. Add a chart
   with Overview → New definition → Chart. Existing charts stay with the parent.
4. **Review and run.** Edit any new evaluator in a source editor. Review
   and commit code and saved definitions in Git. Desktop Commit saved changes
   handles small project edits. Use Review study plan and check precisely
   which jobs would run, what is reused, and which estimates are missing.
   Activate the trusted environment and run
   `python -c "import sys; print(sys.executable)"` in its terminal. Paste
   that path into Connect runtime. Check the package versions and choose
   Review updated plan. Leave scratch off. Request build queues work now. Save for approval
   lets an owner approve or decline later in Train. Open the pending
   request and choose **Review commands and limits**. Inspect the input
   references, requested threads and launcher limits. Expand **Reused
   runs** to check the IDs of frozen products. If the request would
   rebuild a fit you meant to keep, decline and explain why.

   For a single committed experiment using its standard Python module,
   the owner can expand **Experiment note**, **Evaluator code** and
   **Definition**. Compare the question and stopping rule with the code
   at the displayed revision. Check imports and data rights separately.
   Without this view, review the revision in Git. A changed plan
   needs a fresh request. Inspect a running job
   for progress and logs. The strip and the open run update from the
   same progress reading. **Read at** gives the last project inspection
   time. Progress can advance between inspections. A first training run
   keeps its hollow map marker until it produces a model. A rerun keeps
   the previous model history. Check the current state before reuse.
   Output sizes show activity. Only a reported
   fraction supports a completion bar. Compilers often write routine
   messages to Standard error. Cancel from the request to stop the build.
   If a request fails, open it in Train. **Inspect run** takes you to
   the interrupted step when one exists. If the revision changed before
   launch, compare the two commits. **Review a fresh plan** shows what
   can be reused and what needs approval. It starts no work.
5. **Compare.** Inspect results. Select a point or row. Small tradeoff plots
   also let you Tab to a subject by name and press Enter. The drawer shows
   medians for this study. Use On the map for model details. Select a case
   metric and a baseline in Inspect cases. Change means selected minus
   baseline in the displayed units. The counts cover the full group
   selection. Bars cover the current page. Unpaired includes missing or
   unavailable values. Check Compare inputs and settings, then select a
   case. Compare its reference and prediction with the baseline in
   the table below it. Each table shows its own checkpoints. Confirm
   the references and steps agree before interpreting differences.
   A missing baseline prediction leaves the paired scores visible.
   Open Code, settings and inputs. Follow a run and use Back to
   case to return to its source list. Baseline source works the same way.
   **Inspect cases** lists the local run and each individual measurement
   at the precision returned by the inspector. Summary statistics are
   rounded. If you came from a matched study in Train, compare the local
   run with the one checked there. A different run needs a new study
   check. Use **Train** to return to the report and **Sources and runs**
   for the author's cited IDs.
   Measurements remain available without a saved trace. If you need
   predictions, record them in a new experiment and review its build.
   An unchanged repeat plan should show zero steps to build.
6. **Publish and share.** Write summary for Git after a committed build
   and confirm. Use Edit study → Document findings, keep the original
   prediction and add observations, counterexamples, scope and next action.
   Update description, Keep, Save, review and commit. Reopen after a Git
   change if a view is stale. In the desktop picker choose **Export Git
   history** or **Export snapshot**. Check **Replay receipts in Git**
   for the file, producing runs and final scope you intend to share.
   If the prose cites earlier trials, label them separately. A report
   containing hashes can travel even when the replay receipt is missing.
   Review warnings and all tracked paths before choosing a destination
   outside the repository. Cancel to fix the delivery and review again.
   A snapshot gives one new commit. History preserves reachable citations
   and can include previously deleted files. Supply any separately cited
   sources, authorized external data and installation instructions. Private
   runtimes and generated products stay local. The recipient uses Git to
   clone the bundle, opens the manifest, reads the finding and rebuilds.

## Compare predictions before publishing

In **Train**, select a completed step in **Runs**. Choose **Inspect CSV**
for its named output. Check the headers and preview. You can compare
two prediction columns from the same file or choose a different baseline
output. Use a validation split and check that the two runs used the
same cases and label definitions.

Choose the shared case ID, reference label and each prediction column.
Press **Compare predictions**. Error rates use only matched IDs. Select
**Regressed** to see new misses or **Both wrong** to investigate persistent
ones. Use **Exact case ID** and Enter to find one example across all
outcomes. Open a source run and return with browser Back. Changing a
column takes effect when you compare again.

The files are checked against the recorded runs. This leaves the study
and Git history unchanged. Keep the [digit walkthrough](plans/finding/reports/walkthrough.md#compare-two-ordinary-csv-files)
handy for a worked example. Use a declared evaluator for numerical
tolerances, objectives, uncertainty and publication.

## Share a prediction comparison from Train

For current products built from Git, clear **Exact case ID** by choosing
**All** or an outcome. Press **Prepare validation study**. Check the two
runs and column names against the rows you inspected. The study uses the
last applied comparison across all pages. The outcome filter decides which
rows readers see first. An exact ID opens the separate case note workflow.

When you start from a checked study, the same pair and columns keep its
validation targets, control checks and author input names. Changing the
pair or columns starts a new comparison. Check the required inputs and
controls again. Use the CLI to declare additional targets or controls.

Describe the question, outcome, evidence, limitation and next experiment.
Choose a new lowercase Markdown filename. When Train suggests a filename, use it
to link the study in **Experiment notes**. Open other studies by file.
Choose **Preview validation study** to recheck the evidence. Read the instructions,
input requirements and run references. Remove sensitive information before
sharing. Editing any field clears the preview.

**Download study** gives you a local file. Keep the chosen name under
the project's `notes/` directory and review the Git diff before committing.
Avoid replacing earlier work.

## Open a report in Train

- **Open report** shows the project’s studies and experiment notes.
  Select a question to open one study. **Back to reports** returns
  to that question in the list. Expand ordinary notes below the studies.
- **Open report ·** followed by a question takes you straight to
  that report. Look above **Compare validation predictions** for
  other loaded studies of the same steps. The cited runs may differ.
  **Close report** returns to the earlier evidence.
- An expanded experiment note can also have **Open report ·** followed
  by a question above its text. This appears when the author links
  to a study already in the list. **Back to reports** returns to
  that link with the note still open.
- **Choose file** opens a separate report from this computer. If you
  lack access to project notes, **Open report** opens the file picker.

Reading a report leaves its evidence unchecked. Choose **Check
validation study** for a project study. If the author saved a CSV
view, the button also says **and show rows**. For a local file,
choose **Check validation**. A match checks the files. The interpretation
still needs scientific review.

## Record a decision from a benchmark

After checking a validation study, look below **Proposed next
experiment** for **Record a decision**. Owners can use it when all
targets are benchmarks, the current files and counts match and the
study covers validation alone. A failed scientific objective can
still be part of the evidence.

Describe what to do next and why. Cite the case IDs, measurements
and controls you inspected. Include your prediction, a limitation,
when to stop and who should review the proposal before execution.
**Preview validation study** checks those local runs again. If they
changed, check the report again and review the new evidence first.

Read the Markdown for sensitive details. **Download study** gives you a
file to review and commit under `notes/`. Keep the suggested
`validation-case.md` to show the decision on Overview when that
filename is free. Once committed, it also appears in **Open report**
when it covers a named experiment. Otherwise use a new lowercase
Markdown filename and **Choose file**. Preserve the original report. Nothing runs
or gets approved when you record a decision.

## Check a validation study

When a validation study matches, **Show figure** opens a drawing
from the named run. Check the run ID and file digest beside the
picture. **Actual size** lets you scroll across small labels.
Use **Inspect CSV** to check the underlying values, then **Back to
study**. Hiding and reopening a picture reuses that view. Choose
**Check figure again** to verify the files again. You can also open
a drawing from a run’s details. A match there checks the run alone.

Only simple static SVGs can be shown. If a drawing cannot be
displayed, use the checked rows or inspect the original locally
with a trusted viewer.

For a matched classification study use **Regressed** to inspect lost
cases or **Both wrong** to check persistent errors. Enter an **Exact
case ID** to inspect one example. These controls open the checked
files with the study’s column choices. Counts cover the whole pair,
even if the author saved a narrower view. **Back to study** returns
to the same page with the original controls. Check the study again
if you want a fresh comparison of the receipt.

On Overview, read the question, reported outcome, earlier work,
limitation and proposed experiment. Open **Check validation study**
to compare local evidence in Train. This never approves a job.
If work is missing, use **Review validation rebuild** and check
the targets and required local inputs before deciding. Use the
saved note's local commands for a private data path.

To revisit a result after switching revisions, expand **Browse local
builds** under the study on Overview. The list shows dates, Git
revisions and which products are current. Choose the build for each
target and subject, then **Verify selected builds**. You can use
Enter to open the list and Space to select a checkbox. Read **Sources
and runs** to compare the receipt with the selected producers. A match
confirms the files. It leaves the author's interpretation open for
review. If the code changed, return to the original revision before
checking. **Refresh build list** clears your selection. This view
never starts a build or replaces the current results.

For a side-by-side check choose **Compare two selections**. Pick one
build per target and subject on each side, then **Compare selections**.
The heading tells you whether the two selections agree. Read **Matches
receipt** or **Differs from receipt** on each side to see how it compares
to the study. An unchanged control can be the very same run on both
sides. Expand **Plan IDs and SHA-256 digests** for the exact evidence.
Choose **Return to one selection** to inspect saved prediction rows.

**Cited run** means the study names that run and commit. A match there
rechecks the report the author used. **Different run** can have identical
code and identical output. Check whether the two runs share training
data, fitted models or other inputs before drawing conclusions about
independence. **Current** just tells you which product the workspace
uses by default.

Under **Shared input runs**, read the first row to see what the
two builds reused most directly. For example, both may have used
one training set made by the same recorder two steps earlier. A
second report then tells you how repeatable the calculation was on
that data. Testing another sample takes a separate experiment.
If local history is incomplete, the check leaves overlap open.

**Cited run unavailable in this workspace** means the original
producer record could not be verified here. This is common after
receiving a Git project with a fresh database. Check that run in
the original workspace if available. For an issue with the local
run, check this workspace first. If the message names upstream
producers, follow those inputs from the indicated run. A file match
can still stand while shared inputs remain unknown.

Expand **Expected local inputs** to see which step definition supplies
each file or directory digest. A name supplied by the author alone
requires checking the project code. You can inspect this information
without supplying a data path. The preview does not verify your copy
of the data. A rebuild checks the supplied input against its definition.

**Sources and runs** identifies the earlier work and the checked
producers. A file match covers only the named outputs. Read the
earlier study separately before relying on its interpretation.
When a view is saved, **Check validation study and show rows**
shows the author’s selection on a match. Check which errors are
filtered out. Percentages can be rounded. Expand **Raw CSV values**
for the unrounded measurements on the same page. For a separate
study, case note or receipt in Markdown or JSON, choose
**Train → Choose file**. **Read selected file** shows
the local copy without sending it to the workspace. Choose **Check
validation** to check files and see any saved CSV rows on a match.
For an authorized check of a frozen finding, choose **Check validation
and final** directly. It includes validation in the same check.
A case note opens the recorded prediction, its control and any
follow-ups. Each linked follow-up needs its own check.
For a matching study use **Inspect CSV**, then **Back to study**.

### Find rows in a single CSV

Open **Inspect CSV** from a checked report or run. Under **Filter
rows**, choose a column. Use **Equals text** for an exact value
or **Differs from column** to find disagreements between two
columns in each row. Press **Add filter**. The count covers the
entire file. Add another filter to narrow those matches. Remove
one filter with its × or use **Clear filters** to start over.

For repeated examples, search the ID on its own to see every
appearance. Check the split and reference label on each row.
The filters compare text, so 01 and 1 differ. Empty text matches
empty cells. **Back to follow-up** returns to the report without
checking it again. Filtering leaves the saved evidence unchanged.

### Compare classification predictions

A receipt without a saved view can still lead to individual cases.
Under **Compare validation predictions**, choose the changed model’s
output and the baseline output. Choose the same file twice if it has
both predictions. Select **Choose columns**. The changed model is
called **Selected** in the table. Pick the case ID, shared reference
label and both prediction columns. Each ID must appear only once
per file. Select **Compare predictions**,
then **Regressed** to inspect cases that only the baseline got right.
For a single CSV, first use **Inspect CSV** and **Compare
classification predictions**. **Back to
receipt** restores the checked report. Only validation files from
that comparison are offered as controls. Use **Runs** to explore
other products separately.

When comparing two studies or receipts in Train, **Previous check**
returns to the earlier result. Look for the question or filename
on the button. Use it again to switch back. A study keeps the checked
page and any drawing you opened. An inline receipt keeps its expanded
details. The time refers to the original check. To verify current
products, check again. To see edits to a file, reopen it.

Train remembers one completed check in this session. A failed or
unfinished check cannot become the return destination. Case histories
and follow-ups have their own navigation.

Read **Controls before filtering** when present. Check the denominator
and any unmatched cases. If an exception is shown, compare its case ID
and the observed values with the protocol. It may be outside the
visible rows. An alternative bound only covers the same case.
Use **Next rows** and **Previous rows** to move through the saved
selection. Keyboard focus moves to the range. **Inspect CSV** opens
the full table separately. **Back to study** restores the saved page.
[See both projects and a failed control](plans/finding/reports/walkthrough.md#check-controls-behind-the-visible-rows).

## Check a trial against Git

For working-file predictions, **Check comparison against Git**
keeps the current case and columns. Commit the reviewed scripts and
definitions first. Choose a validation run and, when available, a
separate control. Read the input names and review the proposed jobs
before requesting a rebuild. If the worker lacks a local input, use
the [owner command](agent-quickstart.md#get-a-validation-result)
and choose **Check trials again**.

Open **File evidence** to compare each working run with its Git
run, including scores. **Same SHA-256** here means identical bytes.
A difference shows both hashes. Check the split and metrics yourself. Use **Inspect
committed predictions** to see the same example on the Git runs,
or **Back to trial predictions** to return to the originals. Only
a current committed comparison can support a validation note.

## Keep a decision with the comparison

In **Train**, use **Open report** to find the relevant studies.
Check a paired comparison and enter an **Exact case ID**. Under the
row, write the decision and reasoning, one limitation and the next
experiment. Under **Supporting studies**, tick **Cite study** for each
report you want the recipient to check. This list uses the project
reports already loaded for either step. A shared step can have
different producers in different reports. The note records each
selected filename and study checksum without copying prediction rows. Use **Preview
validation note** only for validation outputs from current committed
runs. Review the case ID, column names and your text for sensitive
information. **Download case note** saves a Markdown file. Review it
before adding it to Git. To feature one decision, save the file at
`notes/validation-case.md` inside the folder containing `tuldok.json`.
Keep datasets and predictions local. Review any existing note before
replacing it. Commit the note with the project.

A recipient can read the recorded comparison on **Overview** before
rebuilding. **Check local evidence** opens the case in **Train**. It
checks the same decision against local products without starting a
build. For a different file use **Train → Choose file**, choose the
note and select **Check validation**.

If evidence is missing, choose **Review validation rebuild**. Check the
selected step, control, inputs, commands and limits. Supply the local
data described by the project. If needed, **Connect runtime** and
**Review updated plan**. Choose **Save for approval** to hold the
request. An owner can approve or decline. **Request build** as owner
queues work immediately. Once the request ends, choose **Return to
case and check evidence**. After a reload, reopen the note instead.

On a match, **Explore comparison** restores the row and column choices.
The decision stays exploratory. See the [worked example](plans/finding/reports/walkthrough.md#review-a-validation-rebuild).

For a decision with citations, **Check study** opens one cited
study with its original column choices. Review **Sources and runs**
there. **Back to decision** returns to a case opened in Train.
Checking the case alone leaves the supporting studies unchecked.
If a citation has changed, check the Git revision before relying
on a replacement. Keep the cited notes with the decision when sharing.

## Read and record a follow-up

On Overview, compare **Original proposal** with **Latest follow-up**.
Open **Evidence and run references** and check that study before acting
on **Next question**. Checking the original case only verifies the
paired predictions. Earlier reports remain available in the same card.

A single follow-up can cover multiple studies. Open **Sources and
runs** to see the receipt and local producers for each output.
Normalized observations omit the producing commit and time from
the benchmark JSON comparison. Compare the measured
values with each objective even if the files match. When a matched
report includes a step CSV, choose **Inspect CSV** to read the rows
from that exact run. **Back to follow-up** returns to the report.
[Review a percentage and its counts](plans/finding/reports/walkthrough.md#check-the-counts-behind-a-percentage).

On Train open **Record a follow-up** under the case. As the owner,
select **Choose a completed study** and choose its question. Check
the filename, outcome, evidence, limitation and next experiment.
The preview links that committed study and includes those four fields.
If it changed, refresh the project notes and review it again.

For your own interpretation, use the text fields. **Write my own
report** restores them after selecting a study. Cite the revision,
evidence and runs and explain what remains uncertain. To link a
committed validation receipt, enter its path from the code root.
**Preview follow-up** shows the updated note and any linked targets.
**Download case note** saves a copy. Review the
diff against the current Git note before replacing it. Commit the update
and revisit Overview. [Worked example](plans/finding/reports/walkthrough.md#follow-a-decision-through-a-later-result).

## Redirect the next validation run

Open a matched case note on **Train** and choose **Propose a variant**.
Give the new step a distinct ID and describe the question and prediction.
Change the arguments in their individual fields. The first field names
the program. Keep secrets and private paths out of the proposal.

Press **Review variant**. Check the control and selected run IDs and
the changed arguments. Expand **Exact definition and inherited inputs**
to inspect sources, inputs, declared limits and outputs. **Discard
proposal** leaves the original decision open. **Keep new step** requires
edit access and stages a separate definition. Review pending edits,
save, then commit the protocol and changes. Use **Overview → Review
plan** for the new step. Decline if it would rebuild an unexpected input
or touch a reserved split. See the [diagnostic example](plans/finding/reports/walkthrough.md#branch-from-the-recovered-case).

## Repeat the GUI checks

Use Python 3.12 with Tk, Pillow, Playwright and Tuldok dependencies,
PostgreSQL, Git, Xvfb and a compatible local Chromium. Use offline caches.
Set up a fresh disposable database, home and product directory for each
independent installation using the setup guide. The Lab also needs the
locked CPU dependencies and Rust toolchain with the locked recorder
dependencies cached. Use only trusted copies. Set CPU to the absolute
interpreter path and BROWSER_BIN to the Chromium executable. Start from
the Tuldok checkout with its installed Python environment. Each output
directory must be new and outside the project.

```sh
export TULDOK_TEST_DESKTOP=1 CARGO_NET_OFFLINE=true PIP_NO_INDEX=1
xvfb-run -a python tests/research_workspace_gui.py export "$MANIFEST" "$OUT"
git clone "$OUT/export.bundle" "$PEER"
# Switch to the independent installation and its private profile before replay.
xvfb-run -a python tests/research_workspace_gui.py replay \
  "$PEER/projects/surrogate-lab/tuldok.json" "$LAB_LOG" \
  wave-direction wave-reserved wave-half shear-resolution-v2 shear-transfer
# Use the separate text bundle clone and a fresh profile for this command.
xvfb-run -a python tests/research_workspace_gui.py replay \
  "$TEXT_PEER/project/tuldok.json" "$TEXT_LOG" strong-routing
# In a new private digit profile, stage the registered archive for the local worker.
install -D -m 600 "$DATA" "$HOME/.local/share/digits.csv.gz"
xvfb-run -a python tests/research_workspace_gui.py replay \
  "$DIGIT_PEER/project/tuldok.json" "$DIGIT_LOG" validation-errors
# In the same reproduced digit profile, hold individual responses in Chromium.
xvfb-run -a python tests/research_workspace_gui.py background \
  "$DIGIT_PEER/project/tuldok.json" "$BACKGROUND_LOG"
```

For the [diagnostic review](plans/finding/reports/walkthrough.md#verify-a-diagnostic-without-its-logs),
use a separate clean clone of digits-pair.bundle and a new private
profile. Review the trusted project and both validation commands
first. The approval exercise deliberately declines one request,
then approves the archive and evaluator. The repeat expects those
two jobs alone. Set PAIR to the clone and LOG to an output parent.

```sh
install -D -m 600 "$DATA" "$HOME/.local/share/digits.csv.gz"
xvfb-run -a python tests/research_workspace_gui.py pair-preview \
  "$PAIR/project/tuldok.json" "$LOG/preview"
xvfb-run -a python tests/research_workspace_gui.py pair-approve \
  "$PAIR/project/tuldok.json" "$LOG/approval"
xvfb-run -a python tests/research_workspace_gui.py pair-matched \
  "$PAIR/project/tuldok.json" "$LOG/repeat"
```

To repeat the author preview, use a separate disposable clone at
671906f and a new private profile. Set AUTHOR to that clone and
DRAFT_LOG to a new directory outside it. The expected draft comes
from the reviewed note in the later revision of the bundle.

```sh
mkdir -m 700 "$DRAFT_LOG"
git -C "$AUTHOR" show 6c7f931:project/notes/validation-case.md > "$DRAFT_LOG/combined.md"
xvfb-run -a python tests/research_workspace_gui.py pair-draft \
  "$AUTHOR/project/tuldok.json" "$DRAFT_LOG/preview"
```

Export writes both a history bundle and snapshot.bundle. The Lab snapshot
supports the three wave studies. Use the history bundle for the two older
shear studies so Tuldok can check their cited producer commits. For a Lab checkout containing equal-duration, append that study ID to
the replay command. Add --cancel-first to cancel a running cold build
through the Python client and re-plan in the browser. Use a fresh clone
with a long recorder build. The CLI and GUI filter the process environment.
For offline compilation put a local cargo launcher first on PATH, use
the installed compiler directly and set CARGO_HOME and CARGO_NET_OFFLINE
inside the launcher. Test under a filtered environment before approval.
See [the trial harness](plans/finding/README.md).

The replay checks
sign-in, the pending finding before any work, plans, approval by request,
registered counts, case comparisons on the new studies, navigation and
zero repeat work. For the timed route use a disposable Lab clone at
8d22ea4a and its own profile. This saves a new study named copy-check.

```sh
xvfb-run -a python tests/research_workspace_gui.py measure \
  "$ORIGINAL/projects/surrogate-lab/tuldok.json" "$TIMINGS"
```

For the feedback check, repeat with another fresh clone at 8d22ea4a and a
new private profile. This also writes copy-check. The recorder must compile
from the cached Rust sources. The test times three views during compilation,
then checks agreement, keyboard navigation, source return and Save scope.
Both routes compare the saved controls with the unchanged parent.
Elapsed times include browser actions. Compare request counts and record
machine load before drawing conclusions about speed.

```sh
xvfb-run -a python tests/research_workspace_gui.py feedback \
  "$FRESH/projects/surrogate-lab/tuldok.json" "$FEEDBACK"
```

To isolate study copying, use another fresh profile and a new output path.
Run with Tuldok’s own Python 3.12 environment including jsonschema 4.26.0.
The test creates a disposable Git fixture, copies a study twice, reopens
it, builds the original and a copy, and records a finding. Inspect
`comparison.json` for the actual arguments, settings and all twelve
paired errors. The `changed` list should be empty.

```sh
node --test tests/test_project_author.cjs
xvfb-run -a python tests/study_copy_gui.py "$COPY"
```
