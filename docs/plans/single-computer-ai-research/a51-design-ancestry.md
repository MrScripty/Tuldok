# A51 · Follow a recipe back to its first recorded design

A five-recipe JEPA branch required four jumps to find its first
design. Show the entire recorded path in the model drawer, with a
compact summary for long paths. Keep arrows in design order and use
recipe IDs to distinguish repeated display names. Mark an input from
the design parent only when declared. Continue to show unrelated
inputs, evaluations and comparisons separately.

## Verification on December 29, 2026

At c1a223ea the signed-in browser test stopped because the full design
path was missing. The updated test follows two siblings derived from
K1, itself derived from F42. The second adapter consumes the first.
Only F42 and K1 appear as its ancestors. The first adapter also names
K1 as an input. Selecting F42 opens it directly and shows no fabricated
parent. The keyboard test uses Enter with its carriage return. The
first synthetic key event omitted the text and did not activate the
native summary in Chromium.

Run with a disposable PostgreSQL database, the application Python on
PATH and BROWSER set to headless Chromium. The generation, branch,
benchmark, export and library checks passed at desktop and narrow
widths. The expanded path fit the 390-pixel viewport in dark mode.

```sh
node --check static/project-workspace/screens.js
node tests/browser_project_workspace_generations.cjs --shots "$OUT"
```

Separately opened a private copy of the editable JEPA first-update
project at 4a4887ce. Followed b233-s227-w227-m227-h227 back to
b233-s233-w233-m233-h233 through all five designs. At 1440 and 390
pixels the actual recipe IDs matched the project files in order.
Jumping to the first recipe worked. The private desktop harness
expects the initial unauthenticated session check to return 401 and
checks for no subsequent errors. Both a staged copy and the installed
research viewer passed. The local design-path-2026-12-29 collection
contains screenshots, project copy, checks and original viewer files.

This project carries design history. Its original database is absent.
The Map reports unbuilt recipes in the fresh profile. No ancestry
was inferred from file names, results, seeds or numerical similarity.
