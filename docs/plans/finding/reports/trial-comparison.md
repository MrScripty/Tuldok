# From exploratory predictions to a Git comparison

All three digit authors checked their exploratory outputs against
a committed rebuild. One wrote a script that read two transcripts to
find the files. [The plan](../plan.md#compare-a-trial-with-the-committed-study)
at 8fcab200 required the new route to check every named file, keep
the original runs and issue an ordinary validation receipt only on
an exact match.

## What the repeat measured

These are scripted reproductions of the authors' methods. The earlier
public route at 88cb05a7 used one reviewed build command, a products
lookup, manual file comparison and an evidence call. The new route
at 9653263a used one reviewed check-trials command and one Python
check_trials call to retrieve the receipt. The command itself shows
the result. The second call requests a fresh inspection. Both routes
also ran two trial calls before the commit and resumed the receipt
afterwards. Both needed the same archive, interpreter and owner
approval. There is no measurement of author time in this repeat.

| Author source | Named pairs checked | Manual pairs before → after | Jobs before → after | Repeat jobs |
| --- | ---: | ---: | ---: | ---: |
| 01685c6 | 2 CSV | 2 → 0 | 4 → 4 | 0 |
| 09ab6ac | 2 CSV | 2 → 0 | 4 → 4 | 0 |
| 20b8163 | 2 CSV and 2 scores | 4 → 0 | 4 → 4 | 0 |

All six attempts succeeded. Both routes retained two working-file
runs and produced two committed runs per checkout. All eight file
pairs agreed with the validation hashes in the respective Git handoffs.
The new receipt equalled the ordinary evidence call in each clone.
The harness also compared file contents independently after the new
route. Those assertions are outside the workflow counts. The three
new-route checks passed again at 02ec55cf with file verdicts shared
by the desktop and CLI. No final evaluation was requested.

| Source | Confirmed trials, selected then control | Confirmed Git runs, same order |
| --- | --- | --- |
| 01685c6 | b6e785eb and 16ee9741 | 4589ac18 and 862b7adc |
| 09ab6ac | 25156f4a and 80855372 | 4626d276 and 70eb053a |
| 20b8163 | d84513b5 and 6891af9d | 9fb21094 and fe028813 |

The [desktop exercise](walkthrough.md#check-working-files-against-git)
used a separate disposable clone. A delayed answer left the earlier
table intact after Back. The owner declined the request and no work
ran. A separately approved local command supplied DATA and built
the two steps. The desktop and CLI returned identical receipts.
The case, label and two predictions survived the switch to Git.
The desktop did not ask for a trial check while just browsing.
These results establish file comparison and navigation. They cannot
establish the external input's identity, scientific merit, agent
productivity or human preference.

## Repeat locally

Use the [offline setup](../README.md) with CPU, DATA and TU_PYTHON
pointing to the installed interpreters and pinned local archive. Set
HARNESS to the absolute path of docs/plans/finding at 02ec55cf
or later. Use only a trusted local author repository containing
3c37ebb and the selected source revision in history. The small
published examples alone do not contain all three authors' histories.
The script executes their tests and approves those validation commands.
Inspect the code and definitions before using it. Keep each profile
private. No participant database or product store is needed.

For each table row set AUTHOR_REPO and TIP. Set APP to the absolute
path of the Tuldok checkout for the selected ROUTE, either before
(88cb05a7) or after (02ec55cf). Choose a new absolute PROFILE for
each attempt. Run in a subshell so changing HOME stays local.

```bash
(
  set -eu
  export APP CPU DATA TU_PYTHON
  bash "$HARNESS/prepare.sh" "$PROFILE" "$AUTHOR_REPO" 3c37ebb tuldok
  source "$PROFILE/env.sh"
  trap '"$TU_PYTHON" "$APP/scripts/local_postgres.py" stop --directory "$D/pg"' EXIT
  PYTHONPATH="$APP" "$TU_PYTHON" -B "$HARNESS/trial_check.py" "$TIP" "$ROUTE"
)
```

For the GUI use the after checkout with 20b8163 and ROUTE=prepare.
In the same subshell before stopping the private database, run the
following with the installed Tk, Playwright and browser from the
[desktop harness](../../../../tests/research_workspace_gui.py). Set
BROWSER_BIN to the installed Chromium executable. Preserve the test
environment's Python package path.

```bash
cd "$APP"
TULDOK_TEST_DESKTOP=1 PYTHONPATH="$APP${PYTHONPATH:+:$PYTHONPATH}" \
  "$TU_PYTHON" -B tests/research_workspace_gui.py trial-check \
  "$D/work/project/tuldok.json" "$D/shots"
```

Use a local display or xvfb-run. Repeat with a clean prepare clone
for a new approval exercise. The first browser attempt waited for a
benchmark search on a step-only project. The harness now waits for
that search only on study routes. It passed on retry and on two
further isolated runs while refining the side-by-side view.

## Regression record

The first focused suite caught a stale operation count and a test
that compared changing free disk advice. The inventory now requires
inspect permission for check_trials. The comparison test excludes
only that advice and still compares the review identity. The corrected
44 checks and the separate 19 trial and case note checks passed.

An additional regression profile initially pointed at the installed
workspace checkout. Two new modules could not load there. Discard
that profile's results. On the candidate, 41 trial, replay, request
and export checks passed. The integrated code at 02ec55cf passed a
14-test repeat including the authenticated agent call. Ten JavaScript
checks passed. The existing fourth-report desktop comparison still
showed one met objective using the same producing run. Suites overlap.

The stored products matched all 594 shear, 234 transfer, 3,186 wave,
12 text and 1,782 equal-duration statistics at the existing tolerances.
No historical campaigns were run. The optional catalog text classifier
refused the digit interpreter with scikit-learn 1.9.1 and no Pillow.
The existing isolated classifier runtime with scikit-learn 1.7.2 and
Pillow passed the scoped holdout test. The optional official MCP
transport environment was unavailable. HTTP agent coverage passed
separately.

The combined HTTP, service, catalog, agent and dependency run passed
117 of 119 with the two optional skips above. Its selective recovery
test compared seven revisions with independent clones and recovered
a same-size corrupted product and missing model weights. The separate
pinned classifier pass leaves one transport skip.
