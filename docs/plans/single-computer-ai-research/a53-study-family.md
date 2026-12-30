# A53 · Can an analysis show its place in the study family?

At 2f9afde4 the signed library renders a model tree for a saved
study but leaves the middle panel empty when the study has no models.
The local map has 36 such entries out of 129. The steering exchange
and the earlier pattern study have links to calibration and forecast
sources. The two decoder evaluator revisions compare the same fit.
The reader ignores study comparisons and only shows immediate links
after the model details.

Expose study history in the native research library. Keep model
inheritance, Git history, study sources and comparison peers distinct.
Show every direct source with its recorded role. Trace single paths to
their earliest recorded study and expose forks without guessing a parent.
Follow links in both directions even outside search results. Check
comparison-only pairs, duplicate names, cycles in manual files, multiple
sources and an empty result. Verify keyboard, narrow and desktop use
in Chromium. Use the real collection in a separate signed-in workspace.
Check the JEPA paths and both decoder thread settings. Keep the source
projects, collection, reports, application profile and measurements intact.

## Verification on 29 December 2026

The first browser regression at 2f9afde4 reported an empty list where
the two sources Density and Magnitude should appear. At 9e709f07,
an analysis opens on its study family. Both sources can be visited.
The earlier chain, branch back to the exchange, paired alternatives,
same-name controls and keyboard switch to models all passed. A manual
cycle terminates with a warning. A broken comparison leaves the
previous selection available. The test also passed with the Git
branch reader at c010a9b5 in the same tree.

The live desktop was exercised in isolation with a clone of Small
research experiments and a copy of the real collection. In an early
version the mobile view scrolled back to the oldest study after picking
a source. The final check requires the selected row below the sticky
buttons and inside the viewport at 390 and 1440 pixels. Switching to
a new database while retaining the first fixture's catalog correctly
refused an incomplete store. The signed checks used matching storage.

With the updated local launcher, both widths showed each of the 36
model-free entries with its recorded sources and follow-ups and no
model nodes. The steering study led through the twelve-pair replication
to six earlier studies ending at the original plume model. We followed
the replication's 17 branches in the list and navigated back through
the steering and pattern entries. The decoder evaluator comparison
worked in both directions. The workspace retained ten live recipes.
The map JSON was unchanged. A follow-up describes research history
only. It cannot prove a model was fine-tuned from another.

All 48 desktop, scanner and library tests passed, including the two
picker cases under Xvfb. Use a disposable PostgreSQL database and a
fresh project home. Put the application Python on PATH. Set BROWSER
to the Chromium executable. For the signed collection check keep the
library private and use the matching desktop snapshot. Logs, screenshots
and the two original launcher files are retained in the private
study-family-2026-12-29 archive.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
TULDOK_TEST_DESKTOP=1 xvfb-run -a python -m unittest -v \
  test_tuldok_project_desktop test_tuldok_refresh_map test_research_map
node --check static/project-workspace/library.js
node tests/browser_project_workspace_generations.cjs
```
