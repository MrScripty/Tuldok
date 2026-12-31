# A64 · Follow a study comparison from model details

Two independent CPU decoder projects compare a stop during a scheduled
save. The Map opens each at its one recipe. At 912a69b2 the details
show study sources and follow-ups, but omit the comparison. Both
model diagrams correctly have no parent. Finding the other experiment
required opening Study family first.

Keep the two kinds of comparison separate. In model details, select
**Compared studies** for another project and **Compared with** for
a model. The study button shows the title and a short revision or
study ID. It opens the other project’s entry in the same library.
It cannot establish a weight transfer or tell which recipes were
evaluated. In the family view the existing study links appear once.

## Verification on 30 December 2026

In the browser fixture, two projects use the same recipe ID. One also
contains a separate model comparison. The new check failed before the
change at the first attempt to select the other study. After the change,
navigation worked in both directions and the model comparison remained
local. The suite also covered invalid links, keyboard selection and
studies with no models.

In the private desktop collection of 315 entries, both decoder searches
returned a single entry. At 1440 and 390 pixels each detail had one
study comparison, one saved results record, one backup and no model
comparison or model ancestry. The browser followed the comparison
both ways from details and again from Study family. It checked for
overflow, duplicate links, script errors and unexpected HTTP failures,
then reloaded the library and signed out. This collection uses a
combined desktop build with pending Map changes. The repository fixture
runs independently. These checks do not measure human discovery time.

Run from the checkout with a disposable PostgreSQL database configured
in TULDOK_DATABASE_URL, application Python on PATH and Chromium in BROWSER.

```sh
node --check static/project-workspace/library.js
node tests/test_research_library_startup.cjs
node tests/browser_project_workspace_generations.cjs
```
