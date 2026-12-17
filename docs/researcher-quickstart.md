# From a question to a shared finding

See the [worked examples](plans/finding/reports/walkthrough.md) for a reproducible miss,
a difficult message and a validation-only follow-up.

Start with a trusted Git checkout, a compatible installed interpreter
and [Tuldok’s local desktop setup](research-projects.md). Approving a
build runs project code on your machine. Check the commands, data rights
and dependencies before you proceed.

1. **Open and understand.** In the desktop picker choose Open project,
   select tuldok.json and open the workspace. Use Get sign-in code and
   enter it in Session. In Overview, search for a question or ID.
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
   lets an owner approve or decline later in Train. Inspect a running job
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
   Without a saved trace, record predictions in project
   code and rebuild. A repeat plan should show zero steps to build.
6. **Publish and share.** Write summary for Git after a committed build
   and confirm. Use Edit study → Document findings, keep the original
   prediction and add observations, counterexamples, scope and next action.
   Update description, Keep, Save, review and commit. Reopen after a Git
   change if a view is stale. In the desktop picker preview the full list
   of tracked paths, check warnings and save the bundle outside the repository.
   A snapshot gives one new commit. History preserves reachable citations
   and can include previously deleted files. Supply any separately cited
   sources, authorized external data and installation instructions. Private
   runtimes and generated products stay local. The recipient uses Git to
   clone the bundle, opens the manifest, reads the finding and rebuilds.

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
