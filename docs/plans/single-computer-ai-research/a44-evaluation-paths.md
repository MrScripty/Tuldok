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
