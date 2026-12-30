# W73 · Keep an invalid analysis visible without endorsing it

## Decision before implementation

The [width and mass study](https://github.com/MrScripty/Tuldok/pull/619)
finished successfully even on the revision that swapped two controls.
At 971699c9 the library preserves a curated title and the Git fork.
The corrected revision shares the same project and analysis digest.
A title, project ID, definition digest or branch alone cannot identify
which result to exclude.

Add an explicit exclusion and reason for one exact project ID and
Git revision to the local research Map. Keep the reason through
refresh and handoff. When checking a study before using its findings,
require a nonzero exit for an exclusion or a recorded inventory path
to one. Show the difference in Map. Inventory inclusion cannot prove
actual use. Never infer a warning from Git ancestry, project membership,
a comparison or a shared title. Preserve ordinary negative findings.
An absence of recorded exclusions cannot establish scientific validity.

Test aliases, unavailable identities, cycles, changed identities,
malformed notes, conflicting decisions and independent collections.
Do not edit a run, checkout, product, backup, comparison or archived
observation. Use an isolated library copy first. The command must be
usable offline. Check the native viewer in narrow and wide layouts.

On CPU, verify the private W72 inventory and recompute the mass check
on its rejected, corrected and replay copies. Require 0 of 320 correct
pairings on each rejected control and 320 of 320 on each corrected
and replay control. Preserve the original results. Exclude only the
rejected project revision. Check that all earlier library fields
survive unchanged and the correction still leads to its Git parent.

## Results on 30 December 2026

All three saved exports passed product verification. For every family
we compared the mass under ordinary-low with the half-width mass and
the mass under sharp-high with the ordinary mass. Require absolute
difference below 1e-9. Each export had 2,880 rows.

| Revision | Ordinary-low correct | Sharp-high correct | Library check |
| --- | ---: | ---: | --- |
| 248a72ca | 0/320 | 0/320 | Excluded |
| 5c9bc4be | 320/320 | 320/320 | No exclusion |
| 583bf3d5 | 320/320 | 320/320 | No exclusion |

Record the reason against the project and revision from the rejected
products.json. Use the [review commands](../../research-projects.md#exclude-an-invalid-analysis-from-conclusions).
On an isolated copy the read initially returned no exclusion. The
first write updated the library. The second was a no-op. The next
read exited 3 and the Python result matched. Reads for the corrected
project, its fresh build and the replay exited 0.

Refreshing the copy from 119 repositories preserved all 319 entries.
Removing just the added record from the parsed tree gave the original
library. The retained desktop viewer on a private database found one
direct exclusion by search. Both 390 and 1440 pixel layouts showed
the reason. The corrected analysis still linked to the rejected Git
parent. Checks included reload and sign-out. After the update we
repeated the checks with the installed viewer. This verifies the
native Map. The older standalone HTML viewer can omit the warning.

### Repeat the checks

Use the checkout on PYTHONPATH alongside tests, the CPU training
interpreter, fresh PostgreSQL 16 databases, one math thread and hidden
CUDA. Run the desktop picker tests on an isolated display. Set
BROWSER to the Chromium headless shell for the browser suite.

```sh
python -m unittest test_tuldok_study_review test_tuldok_refresh_map \
  test_tuldok_map_results test_tuldok_project_backup
TULDOK_TEST_DESKTOP=1 xvfb-run --auto-servernum python -m unittest test_tuldok_project_desktop
node tests/test_research_library_startup.cjs
node tests/browser_project_workspace_generations.cjs
```

The initial 71 Python tests included three desktop checks that ran
separately under Xvfb. All passed. The final 48 tests in the first
command include a backup with an exclusion. The temporary combined
tree with eleven concurrent branches passed 53 Python checks, the
startup check and all 21 browser checks. The private
study-review-2026-12-30 archive holds exact revisions, libraries,
the CLI reader at 38b78b2e, logs and screenshots. The original W72
archive retains the products and mass-check program.
