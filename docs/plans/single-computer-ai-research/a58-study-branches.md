# A58 · See how saved research branches across projects

## Before implementation

At d890c694 the library lists all 146 saved entries in file order.
From Small research experiments the earlier [desktop check](a57-saved-studies.md)
used a title search to find JEPA. Require a visible path from the
library overview to the original JEPA action study through Plume world
model with no search. Preserve the separate model tree, Git history
and live project.

Compare the branch view with every recorded study link in the retained
collection. Show a join from each of its sources. Keep comparisons,
shared titles, project IDs, Git revisions and imports out of study
ancestry. Show isolated entries. Refuse to invent a root for a cycle.
Verify duplicate IDs across files, inert markup, keyboard navigation,
clear and return, reload and sign-out. Use a disposable copy, private
PostgreSQL 16, software Chromium at 390 and 1440 pixels, two CPU
threads, 5 GiB without swap and no external network. This checks
navigation and link coverage. Human discoverability remains open.

## Results on 30 December 2026

The original collection opened successfully but had no branch overview.
In the new [library view](../../research-projects.md), ten studies with
follow-ups had no earlier source. Nineteen more entries had no study
links. All 146 distinct entries and 133 directed relationships matched
the original JSON at both widths, including the source title, role and
target identity for each relationship. The 162 rows comprise the 29
entries without parents plus one per incoming link. Ten studies had
multiple sources.

Keyboard expansion of Plume world model exposed the action study as
its first follow-up. Selecting it showed the plume source. Models
showed its nine nodes. Returning restored the ten live models of Small
research experiments. Searching for JEPA still found 91 entries. The
starting teacher study exposed its Git parent and design branches.
Reload restored the collection and sign-out closed it.

A second regression test chose Readout exchange from Magnitude.
Reopening the overview initially highlighted the link from Density.
The corrected view remembers the chosen source across model inspection.
The browser fixture also covers a rootless cycle, a join, comparison
and Git-only histories, clearing files and IDs reused across two maps.
The browser check cannot verify that the recorded links are complete
or establish whether a person can find these paths unassisted.

## Repeat

Use the [A57 browser setup](a57-saved-studies.md) and a disposable
PostgreSQL database. The desktop check used a copy of the W66 library
and its Small research experiments project. The automated fixture
uses synthetic studies and requires no private maps.

```sh
node --check static/project-workspace/library.js
node tests/test_research_library_startup.cjs
node tests/browser_project_workspace_generations.cjs
```
