# A44 · Trace a model to the correct benchmark subject

At 5cc5fc99 the active Map drawer groups summary rows by benchmark
and hides subject names. A single recipe may enter the same benchmark
under different arguments. The track selects its best subject. The
drawer neither names that subject nor opens its benchmark. Withheld
measurements and missing measurements both look absent.

Before the change, extend the minimal fixture with a second subject
for the same recipe. Check labels, selection, unavailable results,
changed producer evidence and the path back to the recipe. Preserve
the default recipe_results response, query count and track numbers.
Use the existing title-bearing read for display metadata. Never send
withheld scores to the model drawer. Navigation must preserve the
selected subject even for duplicate recipes and clear stale inspection
state. Do not trigger training or change a benchmark definition.

Check the retained Small research experiments project in a separate
checkout with an isolated database. Test both directions for all ten
recipes in the five benchmarks. Test a second subject, a planned
subject and invalidated evidence separately. Use headless Chromium
with CUDA hidden. Keep the branch independent of the library changes.

## Evidence on 29 December 2026

At 1db90e01 the default read remains unchanged. With include_titles
the response also lists subjects and any observation problems from
the same reads. If several subjects can supply a recipe's track
value, the selected one appears in the drawer and on the score point.
The fixture distinguishes eight cases at median 0.5 from three at 0.25
for the same recipe and returns from both selections. The full browser
check also uncovered a missing horizontal origin in the score grid.
The fix checks point alignment and grid bounds in both themes.

* 168 workspace, result row and service tests passed. The full workspace
  and generation browser checks passed with headless Chromium.
* A clean copy of Small research experiments at 3ac9d28 had ten declared
  subjects with unverified measurements. All ten showed a reason and
  withheld their numbers. In a private PostgreSQL 16 database with CUDA
  hidden, a reviewed CPU build completed ten fits and ten evaluations.
  All five benchmark targets then planned zero steps.
* The verified export contained 2,592 measurements. Recomputing 24
  ungrouped counts and medians exactly reproduced the retained CSVs.
  All ten model → subject → model journeys passed. Each displayed label
  and count matched, and the rounded medians agreed within 0.5%.
* Repeated the browser journey on a copy of the updated local launcher
  installation against an isolated database. This older installation also
  needed the repository's current tree digest callbacks to verify exports.
  Seven integrity tests passed. Verification accepted all 20 outputs and
  rejected a changed byte in a copied evaluation. No project or database
  migration is required.

Local evidence is in model-evaluations-2026-12-29 in the research archive.
These automated checks measure navigation and repeatability. They do not
establish human usability, restore missing historical run storage or
evaluate the models on independent data.
